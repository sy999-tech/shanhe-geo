"""山河集 · local-first geography library."""
import books
import members, continuity, proofs, messages, points
import os, sys, hashlib, sqlite3, json, re, time, secrets, shutil, zipfile, warnings
from pathlib import Path
from urllib.parse import urlsplit
from collections import defaultdict, deque
from threading import Lock
from flask import Flask, g, request, jsonify, send_file, abort
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.exceptions import HTTPException
from PIL import Image, ImageOps

BASE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("ATLAS_DATA", Path.home()/"Documents"/"Codex"/"山河集私有数据")).resolve()
CLOUD=bool(os.getenv('RAILWAY_PROJECT_ID'))
OWNER_HASH='a8f0d329e2f5be16e99ed6b6b0e2df034b915350adc83cb849ad591249d2a35d'
if CLOUD:
    DATA=Path(os.environ.get('RAILWAY_VOLUME_MOUNT_PATH','/data'))
BLOBS = DATA/"files"

os.umask(0o077)
BLOBS.mkdir(parents=True,exist_ok=True)
app = Flask(__name__)
app.config.update(MAX_CONTENT_LENGTH=110*1024**2,MAX_FORM_PARTS=30,MAX_FORM_MEMORY_SIZE=256*1024)
SECURE=CLOUD or os.getenv('ATLAS_HTTPS')=='1'
def db():
    if 'db' not in g:
        g.db=sqlite3.connect(DATA/'atlas.db',timeout=15)
        g.db.row_factory=sqlite3.Row
        g.db.execute('pragma foreign_keys=on')
    return g.db
def sql(q,*p): return db().execute(q,p)
def one(q,*p): return sql(q,*p).fetchone()
def rows(q,*p): return [dict(x) for x in sql(q,*p)]
@app.teardown_appcontext
def close(err):
    c=g.pop('db',None)
    if c: c.close()

# Every update to shared content commits its change counter in the same transaction.
# This also works across WSGI processes and after a service restart.
def revision():
    if not g.user:
        return one('select public_id from revisions')[0]
    return one('select id from revisions')[0]

BACKEND=hashlib.sha256(Path(__file__).read_bytes()+(BASE/'members.py').read_bytes()).hexdigest()
def release():
    version=hashlib.sha256(BACKEND.encode())
    for name in ('books.py','static/books.js','push.py','static/device.js','static/sw.js','static/app.webmanifest','static/install.html','static/format.js','points.py','static/points.js','messages.py','static/messages.js','proofs.py','static/checkout.js','preview_pdf.py','index.html','static/site.css','static/site.js','static/members.js','static/pay-reminder.js','static/support.js','static/recovery-ui.js','static/mark.svg','static/atlas.png'):
        stat=(BASE/name).stat()
        version.update(f'{stat.st_size}-{stat.st_mtime_ns}'.encode())
    return version.hexdigest()[:20]
SCHOOL_FOLDERS=('教学资源/教材与教参','教学资源/PPT 课件/教学 PPT')
SCHOOL={
    '初中':dict(schoolYear=['六年级','七年级','八年级','九年级'],
               edition=['人教版','湘教版','中图版','商务星球版','粤教版','仁爱版','中图中华地图版','其他版本'],
               volume=['上册','下册','全一册','复习与综合']),
    '高中':dict(schoolYear=['高一','高二','高三'],
               edition=['人教版','鲁教版','中图版','湘教版','中图中华地图版','其他版本'],
               volume=['必修第一册','必修第二册','选择性必修1','选择性必修2','选择性必修3','复习与综合'])
}
SCHOOL_KEYS=('stage','schoolYear','edition','volume')

def infer_school(title):
    title=re.sub(r'\s+','',title).translate(str.maketrans('一二三','123'))
    junior=re.search('[六七八九]年级',title)
    senior=re.search('高[123]',title)
    book=re.search('(选择性(?:必修)?|必修)第?([123])',title)
    if junior or '初中' in title:
        stage='初中'
        year=junior[0] if junior else ''
        volume='上册' if re.search('上册|上学期',title) else '下册' if re.search('下册|下学期',title) else ''
    elif book or senior or '高中' in title:
        stage='高中'
        year='高'+'一二三'[int(senior[0][1])-1] if senior else ''
        volume=''
        if book:
            if book[1].startswith('选择性'):volume='选择性必修'+book[2]
            elif book[2] in '12':volume=SCHOOL[stage]['volume'][int(book[2])-1]
    else:return ('','','','')
    edition=next((e for e in SCHOOL[stage]['edition'] if e in title),'')
    return stage,year,edition,volume

def init_school():
    columns={c[1] for c in sql('pragma table_info(items)')}
    if 'materialYear' not in columns:sql("alter table items add column materialYear integer")
    if 'audience' not in columns:sql("alter table items add column audience text not null default ''")
    for k in SCHOOL_KEYS:
        if k not in columns:sql(f"alter table items add column {k} text not null default ''")
    if not one("select 1 from metadata where k='school-v1'"):
        for x in rows("select id,title from items where folder in (?,?) and status!='deleted'",*SCHOOL_FOLDERS):
            sql('update items set stage=?,schoolYear=?,edition=?,volume=? where id=?',*infer_school(x['title']),x['id'])
        sql("insert into metadata values('school-v1','1')")

def school_values(folder,title,old=None):
    if folder not in SCHOOL_FOLDERS:return ('','','','')
    if not any(k in request.form for k in SCHOOL_KEYS):
        if old and old['folder'] in SCHOOL_FOLDERS:return tuple(old[k] for k in SCHOOL_KEYS)
        return infer_school(title)
    values=tuple(field(k,24,False) for k in SCHOOL_KEYS)
    stage=values[0]
    check(stage in SCHOOL or (not any(values) and old and not old['stage']),'请选择初中或高中',400)
    for key,value in zip(SCHOOL_KEYS[1:],values[1:]):
        check(not value or value in SCHOOL[stage][key],'请核对地理教材的学段、年级、版本和册次',400)
    return values

AUDIENCES={
    '学科课程':['本科通用','大一','大二','大三','大四','研究生'],
    '教学资源':['学段通用','初中','高中','本科','研究生'],
    '教务资料':['学段通用','本科','研究生']
}

def year_limit():
    return time.gmtime(time.time()+28800).tm_year+1

def naming_fields(folder,original=None):
    if original and 'materialYear' not in request.form:
        year=original['materialYear']
    else:
        raw=field('materialYear',4,False)
        year=int(raw) if re.fullmatch('[0-9]{4}',raw) else None
        check((year and 1900<=year<=year_limit()) or
              (not raw and original and original['materialYear'] is None),
              f'请填写 1900 至 {year_limit()} 之间的四位年份',400)
    audience=''
    if folder not in SCHOOL_FOLDERS:
        options=AUDIENCES[folder.split('/')[0]]
        if folder.startswith('教务资料/培养方案/'):
            audience='本科'
        else:
            fallback=original['audience'] if original and original['audience'] in options else options[0]
            audience=request.form.get('audience',fallback).strip()
            check(audience in options,'请重新选择适用学段',400)
    return year,audience

def display_title(item):
    title=item['title']
    year=item['materialYear']
    if not year:return title
    parts=item['folder'].split('/')
    if parts[0]=='学科课程' and len(parts)>=4 and parts[-2] not in title:
        title=parts[-2]+' '+title
    if parts[0]=='教学资源' and item['folder'] in SCHOOL_FOLDERS:
        labels=[item[k] for k in ('edition','schoolYear','volume') if item[k] and item[k] not in title]
        if labels:title=' '.join(labels)+' '+title
    teacher=item['teacher']
    return ' · '.join(v for v in (str(year)+'年',title,teacher) if v)

def init():
    db().executescript("""
    pragma journal_mode=wal;
    create table if not exists users(id integer primary key,student text unique,name text,alias text,password text,admin integer default 0);
    create table if not exists sessions(token text primary key,uid integer,expires integer);
    create table if not exists folders(path text primary key);
    create table if not exists settings(id integer primary key,brand text,subtitle text,theme text,notice text);
    insert or ignore into settings(id,brand,subtitle,theme,notice) values(1,'山河集','地理教学与学习资料库','松柏','');
    create table if not exists items(id integer primary key,owner integer default 0,title text,folder text,bio text default '',author text default '',description text default '',price integer default 0,ext text,size integer default 0,blob text,source text unique,link text,code text,qr text,status text default 'public',created integer default (unixepoch()),updated integer default (unixepoch()));
    create table if not exists orders(id integer primary key,ref text unique,item integer,buyer integer,amount integer,status text default 'open',created integer default (unixepoch()),unique(item,buyer));
    create table if not exists posts(id integer primary key,owner integer,title text,body text,solved integer default 0,created integer default (unixepoch()));
    create table if not exists comments(id integer primary key,owner integer,target text,tid integer,kind text,body text,created integer default (unixepoch()));
    create table if not exists moderation(item integer primary key);
    create table if not exists marks(uid integer,item integer,primary key(uid,item));
    """)
    sql("create table if not exists item_downloads(item integer primary key,total integer not null)")
    sql("create table if not exists ops_daily(day text,event text,n integer,bytes integer,primary key(day,event))")
    if 'linkExpiry' not in [row[1] for row in sql('pragma table_info(items)')]:
        sql("alter table items add column linkExpiry text not null default ''")
    members.init(db())
    if 'popup_notice' not in [row[1] for row in sql('pragma table_info(settings)')]:
        sql("alter table settings add column popup_notice text not null default ''")
    if 'teacher' not in [row[1] for row in sql('pragma table_info(items)')]:
        sql("alter table items add column teacher text default ''")
    if 'grade' not in [row[1] for row in sql('pragma table_info(items)')]:
        sql("alter table items add column grade text default ''")
    sql("update items set grade='' where grade!='' and folder not like '%/期末资料'")
    sql('create table if not exists revisions(id integer, public_id integer)')
    sql('insert into revisions select 1,1 where not exists(select 1 from revisions)')
    for table in ['items','settings','orders','posts','comments','marks','folders','users']:
        extra=',public_id=public_id+1' if table=='settings' else ''
        for action in ['insert','update','delete']:
            sql(f'create trigger if not exists revision_{table}_{action} after {action} on {table} begin update revisions set id=id+1{extra}; end')
    folders=json.loads((BASE/'folders.json').read_text()) if (BASE/'folders.json').exists() else ['教学资源/课程标准','教务资料/联系方式','教务资料/综测']
    seeds=[
    ('学科课程/专业必修课/专业核心课/地理信息系统原理/其他资料','QGIS 培训手册 · 中文版','QGIS 项目组','https://docs.qgis.org/latest/zh-Hans/docs/training_manual/index.html','课程包含制图、矢量分析、栅格地形分析与综合练习。'),
    ('学科课程/专业必修课/专业核心课/中国地理/其他资料','中国统计年鉴 2024','国家统计局','https://www.stats.gov.cn/sj/ndsj/2024/indexch.htm','可按章节查阅人口、资源与环境等统计数据。'),
    ('教学资源/地理图片','水循环 · 教学图与过程说明','美国地质调查局','https://www.usgs.gov/water-science-school/water-cycle','英文水循环专题，可用于水文学和中学地理备课。'),
    ('教学资源/课程标准','义务教育地理课程标准（2022 年版）','教育部','https://www.moe.gov.cn/srcsite/A26/s8001/202204/t20220420_619921.html','打开教育部通知，在附件列表中选择地理课程标准。'),
    ('教学资源/课程标准','普通高中地理课程标准（2017 年版 2020 年修订）','教育部','https://www.moe.gov.cn/srcsite/A26/s8001/202006/t20200603_462199.html','打开通知中的课程标准附件，查阅地理学科部分。'),
    ('教务资料/培养方案','地理科学 · 卓越教师人才培养方案','北师大珠海校区地理系','https://geo.bnuzh.edu.cn/jyjx/bksjy/zyjsrcpy/index.htm','2023 年公布，含培养目标、核心课程和主要实践环节。请按入学年级核对。'),
    ('教务资料/联系方式','文理学院教务常见问题与联系方式','北京师范大学文理学院','https://fas.bnu.edu.cn/docs/2025-06/18aabe05d6a24f1eb1408fcd7b3ed1fa.pdf','教务老师联系方式见文末，人员变动请以学院最新通知为准。')]
    for f in dict.fromkeys(folders+[s[0] for s in seeds]): sql('insert or ignore into folders values(?)',f)
    for f,t,a,l,d in seeds:
        sql("insert or ignore into items(title,folder,author,link,description,ext,source) values(?,?,?,?,?,'官网',?)",t,f,a,l,d,l)
    sql("create table if not exists metadata(k text primary key,v text)")
    if 'cohort' not in [r[1] for r in sql('pragma table_info(items)')]:
        sql("alter table items add column cohort text default ''")
    categories=json.loads((BASE/'course_types.json').read_text())
    if not one("select k from metadata where k='shared-catalog'"):
        for r in rows("select path from folders where path like '学科课程/%'"):
            old=r['path']
            parts=old.split('/')
            if old.endswith('/待补充培养方案'):
                sql("update items set folder=? where folder=?",'教务资料/培养方案/'+parts[1]+'/'+parts[2],old)
            elif len(parts)==6 and parts[1].endswith('级'):
                typ=categories.get(old.rsplit('/',1)[0],parts[3])
                major={'专业核心课':'专业必修课','专业基础课':'专业必修课','专业方向课':'专业选修课Ⅰ'}.get(parts[3],parts[3])
                new='/'.join([parts[0],major,typ,parts[4],parts[5]])
                sql("insert or ignore into folders values(?)",new)
                sql("update items set folder=?, cohort=? where folder=?",new,parts[1],old)
            else:continue
            sql("delete from folders where path=?",old)
        sql("insert into metadata values('shared-catalog','1')")
    sql("""update items set folder='教务资料/培养方案/2023级/地理科学（优师计划）',cohort='2023级'
           where folder='教务资料/培养方案' and title like '2023%优师计划%'""")
    sql("update items set folder='教务资料/培养方案/通用与说明' where folder='教务资料/培养方案'")
    sql("delete from folders where path='教务资料/培养方案'")
    if not one("select k from metadata where k='catalog-1.2'"):
        # Only migrate the initial catalog. Keep user uploads and future edits.
        sql("""update items set folder=case when title like '%北师PPT%' or title like '%模板%' or title like '%模版%'
               then '教学资源/PPT 课件/PPT 模板' else '教学资源/PPT 课件/教学 PPT' end
               where folder='教学资源/PPT 课件' and status!='deleted'""")
        sql("""update items set cohort='',folder='学科课程/专业必修课/专业核心课/地理科学导论/教材'
               where title like '地理学与生活%' and (source like 'import:%' or source like '/%') and status!='deleted'""")
        sql("insert into metadata values('catalog-1.2','1')")
        sql("update settings set notice=? where notice=''",'v1.2 · 课程目录更新，课件按课程打包。\n正在更新部分模块分类、教材售卖和实习岗位。\n忘记密码？用已保存的恢复码重置，或提交申请，由开发者核验身份。')
    prune_folders()
    init_school()
    # Freeze the public credit separately from private account/contact fields.
    if not one("select 1 from metadata where k='library-credit'"):
        profile=one("select v from metadata where k='contact'")
        first=profile[0].strip().split(chr(10))[0].strip() if profile else ''
        if re.fullmatch('[一-龥]{2,4}',first):
            sql("insert or ignore into metadata values('library-credit',?)",first)
    sql("""create table if not exists announcements(
        id integer primary key autoincrement, title text not null, body text not null,
        created integer not null default (unixepoch()), version integer not null default 1)""")
    if not one("select 1 from metadata where k='notice-archive'"):
        initial=one("select notice from settings")[0].strip()
        if initial:
            title,_,body=initial.partition(chr(10))
            sql('insert into announcements(title,body) values(?,?)',title[:100],body if len(title)<=100 else initial)
        sql("insert into metadata values('notice-archive','1')")
    # Amend the original site bulletin once. Later developer edits take precedence.
    if not one("select 1 from metadata where k='receipt-notice-v1'"):
        first=one("select id,title,body from announcements where id=1")
        if first and first['title']=='v1.2 · 版本已更新！欢迎使用！':
            reminder=('上传者请注意：发布收费资料后，买家标记付款时，请先核对微信账单，再到「我的空间 → 收款核实」点击「确认到账」，手动开放资料。'
                      '\n登录后可在账号设置中开启系统通知，需设备和网络支持。'
                      '\n微信网页扫码支付问题正在解决中。')
            body=reminder+'\n\n'+first['body'].strip()
            sql("update announcements set body=?,version=version+1 where id=1",body)
            if one('select max(id) from announcements')[0]==1:
                caption=first['title']+'\n'+body
                sql("update settings set notice=?",caption if len(caption)<=200 else caption[:199]+'…')
            sql("update revisions set id=id+1")
        sql("insert into metadata values('receipt-notice-v1','1')")
    if not one("select 1 from metadata where k='bulletin-app-release'"):
        title='山河集 App 上线，积分可兑换资料'
        body='⟦SH1⟧[[1,"安装 App"],[0,"\u3000https://shanhe-geo-production.up.railway.app/install\\n支持安卓、iPhone、Windows 和 Mac。建议安装后在「账号设置」开启系统通知。\\n\\n"],[3,"收款"],[0,"\u3000截图通过不代表已到账。请定期在「我的空间 → 收款核实」对照微信账单。未到账可私聊买家或发起补缴，已扣款请补交凭证，勿重复付款。\\n\\n"],[3,"积分"],[0,"\u3000每日签到、回答他人的互助问题各得 0.5 分，每题限一次。上传新资料得 2 分。"],[3,"每 100 积分可兑换 1 元资料"],[0,"，上传者每笔获 1 分。\\n\\n"],[1,"私聊"],[0,"\u3000点击昵称发私信，在「信息」查看回复，普通私信不弹窗。\\n\\n"],[1,"忘记密码"],[0,"\u3000登录页点「忘记密码」，用恢复码重置，或提交申请并联系开发者核验身份。\\n\\n"],[1,"正在更新"],[0,"\u3000资料分类、教材售卖、实习岗位。"]]'
        changed=sql("update announcements set title=?,body=?,version=version+1,created=unixepoch() where id=1 and version=3 and title=?",
                    title,body,'v1.2 · 版本已更新！欢迎使用！')
        if changed.rowcount:
            if one('select max(id) from announcements')[0]==1:
                sql('update settings set notice=?',title)
            sql('update revisions set id=id+1')
        sql("insert into metadata values('bulletin-app-release','1')")
    # Only amend the wanted section of the verified bulletin. Keep original runs byte-for-byte.
    if not one("select 1 from metadata where k='bulletin-book-contacts'"):
        bulletin=one("select body,version from announcements where id=1 and version in (4,5) and title=?",
                     '山河集 App 上线，积分可兑换资料')
        if bulletin and bulletin['body'].startswith('⟦SH1⟧[') and bulletin['body'].endswith(']'):
            marker=',[0,"\\n\\n"],[3,"求购二手书"],'
            prefix,sep,_=bulletin['body'].partition(marker)
            if sep or bulletin['version']==4:
                text='　到「二手书 → 发布求购」填写书名和期望价格。求购与出售均须留下联系方式，微信、QQ 或电话任选一种。有书的同学可在「求购」中点击「我有这本书」查看联系方式，也可以私信。求到后请点击「已求到」下架。请双方核实身份和书况，按所留方式在站外交易，本站不提供交易服务。'
                body=(prefix if sep else prefix[:-1])+marker+json.dumps([0,text],ensure_ascii=False)+']'
                sql('update announcements set body=?,version=version+1 where id=1 and version=?',body,bulletin['version'])
                sql('update revisions set id=id+1')
        sql("insert into metadata values('bulletin-book-contacts','1')")
    sql("""create table if not exists receipts(id integer primary key autoincrement,uid integer not null,
            label text not null,digest text not null,png blob not null,listed integer default 1,unique(uid,digest))""")
    for x in rows("select id,owner,qr from items where owner>0 and length(qr)=48 and status!='deleted'"):
        if not re.fullmatch('[a-f0-9]{48}',x['qr']):continue
        path=BLOBS/x['qr']
        if not path.is_file():continue
        png=path.read_bytes()
        digest=hashlib.sha256(png).hexdigest()
        sql("insert or ignore into receipts(uid,label,digest,png) values(?,?,?,?)",x['owner'],'微信收款码 '+str(x['id']),digest,png)
        rid=one('select id from receipts where uid=? and digest=?',x['owner'],digest)[0]
        sql('update items set qr=? where id=?', 'saved:'+str(rid), x['id'])
    proofs.init(db())
    books.init(db())
    messages.init(db())
    points.init(db())
    db().commit()
    proofs.release_pending(db())
def prune_folders():
    sql("""delete from folders where (path in ('教学资源/教学设计','教学资源/PPT 课件') or path like '学科课程/拓展与补充/日语/%')
        and not exists(select 1 from items where folder=folders.path and status!='deleted')""")
backups=continuity.Backups(DATA)
persistent=bool(CLOUD and os.getenv('RAILWAY_VOLUME_MOUNT_PATH'))
if persistent and not backups.source.exists() and backups.copies():
    raise RuntimeError('Database is missing. Restore from a verified private snapshot before starting.')
if persistent and backups.source.is_file() and not backups.copies():
    backups.refresh()
with app.app_context(): init()

def check(ok,msg='没有权限',code=403):
    if not ok: abort(code,description=msg)
def plain_text(s):
    prefix='⟦SH1⟧'
    if not s.startswith(prefix):
        return s
    try:
        runs=json.loads(s[len(prefix):])
    except (ValueError,RecursionError):
        abort(400,description='文字格式无效')
    check(isinstance(runs,list) and len(runs)<=3000 and all(
        isinstance(run,list) and len(run)==2 and type(run[0]) is int and 0<=run[0]<=3
        and isinstance(run[1],str) and not re.search(r'[\ud800-\udfff]',run[1])
        for run in runs),'文字格式无效',400)
    return ''.join(run[1] for run in runs)

def field(k,n=160,required=True):
    s=request.form.get(k,'').strip()
    text=plain_text(s) if k in ('body','description','bio','popup_notice','reply','contact','reason') else s
    check((text.strip() or not required) and len(text)<=n and len(s)<=50000 and '\x00' not in text,'请检查必填项和输入长度',400)
    return s
def number():
    i=request.form.get('id','')
    check(re.fullmatch('[0-9]{1,15}',i),'编号无效',400)
    return int(i)
def done(**kw):
    db().commit()
    return jsonify(ok=True,**kw)
@app.errorhandler(HTTPException)
def error(e):
    msg={413:'文件过大，单个资料不能超过 100 MB',404:'内容不存在或已下架',405:'请求方式错误'}.get(e.code,e.description)
    return jsonify(error=msg),e.code

limits=defaultdict(deque)
lock=Lock()
@app.before_request
def protect():
    if request.path.startswith('/static/') or request.path in ('/','/health','/sw.js','/install'): return
    check(request.host.split(':')[0] in os.getenv('ATLAS_HOSTS','127.0.0.1,localhost').split(',')+[os.getenv('RAILWAY_PUBLIC_DOMAIN','')],'站点地址无效')
    if CLOUD and not os.getenv('RAILWAY_VOLUME_MOUNT_PATH'):
        abort(503,description='正在配置持久存储，暂不接受注册和上传。')
    if request.method=='POST':
        check(request.headers.get('X-Atlas')=='1')
        origin=request.headers.get('Origin')
        if origin: check(urlsplit(origin).netloc==request.host and urlsplit(origin).scheme in ['http','https'])
        addr=request.headers.get('X-Real-IP',request.remote_addr) if os.getenv('ATLAS_PROXY')=='1' else request.remote_addr
        key=(addr, request.path if request.path in ('/api/login','/api/register') else 'action')
        with lock:
            now=time.monotonic()
            times=limits[key]
            while times and times[0]<now-60: times.popleft()
            check(len(times)<(20 if key[1]!='action' else 120),'操作太频繁，请稍后重试',429)
            times.append(now)
    g.token=request.cookies.get('atlas','')
    g.user=one('select id,alias,admin from users join sessions on users.id=sessions.uid join member_info m on m.uid=users.id where m.suspended=0 and token=? and expires>unixepoch()',g.token)
    g.guest=not g.user and request.cookies.get('atlas_guest')=='1'
    if g.guest:
        readable=request.method=='GET' and (request.path in ['/api/state','/api/sync'] or re.fullmatch(r'/api/(item|post)/[0-9]+',request.path))
        entry=request.method=='POST' and request.path in ['/api/guest','/api/login','/api/register','/api/logout','/api/recovery-request','/api/recovery-reset','/api/manual-recovery-request']
        check(readable or entry,'游客只能浏览，请先登录',403)
        g.user={'id':None,'alias':'游客','admin':0,'guest':True}
    if request.path not in ['/api/sync','/api/state','/api/register','/api/login','/api/guest','/api/recovery-request','/api/recovery-reset','/api/manual-recovery-request']:
        check(g.user,'请先登录',401)
    if g.user: g.uid,g.admin=g.user['id'],g.user['admin']
    if persistent:backups.check_later()

@app.after_request
def headers(r):
    r.headers['Cache-Control']='private, no-store' if not request.path.startswith('/static/') else 'no-cache, must-revalidate'
    r.headers['X-Content-Type-Options']='nosniff'
    r.headers['Referrer-Policy']='no-referrer'
    r.headers['Content-Security-Policy']="default-src 'self'; img-src 'self' data: blob: https://*.storageapi.dev; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
    return r
@app.get('/health')
def health():
    return jsonify(ok=True,push=bool(app.config.get('PUSH_PUBLIC')),ocr=bool(shutil.which("tesseract")),dbCopy=bool(backups.copies()) if persistent else False,storage=bool(not CLOUD or os.getenv('RAILWAY_VOLUME_MOUNT_PATH')),bucket=bool(os.getenv('BUCKET')))
@app.get('/sw.js')
def app_worker():
    return send_file(BASE/'static'/'sw.js',mimetype='application/javascript',max_age=0)
@app.get('/install')
def install_app():
    return (BASE/'static'/'install.html').read_text().replace('__RELEASE__',release())
@app.get('/')
def home():
    version=release()
    return (BASE/'index.html').read_text().replace('__RELEASE__',version)
@app.get('/api/sync')
def sync():
    return jsonify(pointDay=points.today(one),mail=messages.summary(one),revision=revision(),release=release(),account=g.uid if g.user and not g.guest else 0)


def storage_totals():
    return {x['pool']:dict(count=x['n'],size=x['bytes']) for x in sql("""
        select case when blob like 's3:extra/%' then 'extra'
                    when blob like 's3:%' then 'primary' else 'local' end pool,
               count(*) n, coalesce(sum(size),0) bytes
        from items where status not in ('private','deleted') and blob is not null and blob!=''
        group by 1""")}

def volume_breakdown():
    # Count only local files, without sending names, paths or receipt contents.
    bins={k:0 for k in ('database','copies','proofs','books','local','other')}
    local={r[0] for r in sql("select blob from items where blob is not null and blob not like 's3:%'")}
    for folder,dirs,files in os.walk(DATA,followlinks=False):
        parent=Path(folder)
        for name in files:
            path=parent/name
            try:
                if path.is_symlink():continue
                size=path.stat().st_size
            except OSError:
                continue
            if parent==DATA and name.startswith('atlas.db'):kind='database'
            elif backups.folder in path.parents:kind='copies'
            elif parent==DATA/'payment-images':kind='proofs'
            elif parent==BLOBS and name.startswith('book-'):kind='books'
            elif parent==BLOBS and name in local:kind='local'
            else:kind='other'
            bins[kind]+=size
    return bins


def pool_limit(name):
    # Conservative planning thresholds for catalog files, not a provider quota.
    raw=os.getenv(name,'')
    return int(raw)*10**9 if re.fullmatch('[1-9][0-9]{0,5}',raw) else 10**10

def extra_ready():
    return all(os.getenv('EXTRA_'+k) for k in ('ENDPOINT','BUCKET','ACCESS_KEY_ID','SECRET_ACCESS_KEY')) and os.environ['EXTRA_ENDPOINT'].startswith('https://')

def traffic(event,size):
    # Aggregate requests only, without account identifiers or link contents.
    try:
        sql("""insert into ops_daily values(date('now','+8 hours'),?,1,?)
               on conflict(day,event) do update set n=n+1,bytes=bytes+excluded.bytes""",event,size or 0)
    except sqlite3.Error:
        app.logger.warning('Usage counter unavailable')

@app.post('/api/operations')
def budget_note():
    check(g.admin)
    limit=field('budget',9)
    spent=field('spent',9)
    check(all(re.fullmatch(r'[0-9]{1,6}(?:[.][0-9]{1,2})?',v) for v in (limit,spent)) and float(limit)>0,
          '请填写美元金额，预算需大于 0。',400)
    sql("insert or replace into metadata values('ops-budget',?)",
        json.dumps(dict(budget=float(limit),spent=float(spent),updated=int(time.time()))))
    return done()

@app.get('/api/operations')
def operations():
    check(g.admin)
    links=one("""select count(*),count(case when lower(link) like 'https://pan.bnu.edu.cn/%' then 1 end),
        count(case when updated<=unixepoch()-2592000 or (linkExpiry!='' and linkExpiry<=date('now','+8 hours','+7 days')) then 1 end)
        from items where status!='deleted' and ext='网盘'""")
    usage=shutil.disk_usage(BLOBS)
    project=os.getenv('RAILWAY_PROJECT_ID','')
    note=one("select v from metadata where k='ops-budget'")
    released=one("select v from metadata where k='proof-immediate-v1'")
    return jsonify(released=int(released[0]) if released else 0,note=json.loads(note[0]) if note else None,pools=storage_totals(),primary=bool(os.getenv('BUCKET')),extra=extra_ready(),
        limits=[pool_limit('PRIMARY_TARGET_GB'),pool_limit('EXTRA_TARGET_GB')],
        volume=dict(total=usage.total,free=usage.free,parts=volume_breakdown()),backupCount=len(backups.copies()),backupError=backups.error,backup=backups.status()['latest'],
        project=project if re.fullmatch('[a-f0-9-]{36}',project) else '',
        links=links[0],campus=links[1],review=links[2],
        users=one('select count(*) from users')[0],
        today=one("select date('now','+8 hours')")[0],
        daily=rows("select * from ops_daily where day>=date('now','+8 hours','-6 days') order by day desc"),
        largest=rows("""select id,title,size from items where status='public' and price=0 and
            blob like 's3:%' order by size desc limit 5"""))

def link_expiry():
    value=field('linkExpiry',10,False)
    if value:
        from datetime import date
        try: valid=date.fromisoformat(value).isoformat()==value
        except ValueError: valid=False
        check(valid and value>=one("select date('now','+8 hours')")[0],'请填写有效的网盘到期日期',400)
    return value

@app.get('/api/continuity')
@app.post('/api/continuity')
def continuity_status():
    check(g.admin)
    if request.method=='POST':
        check(field('action',10)=='snapshot','无效操作',400)
        check(not CLOUD or persistent,'没有持久存储',503)
        check(not backups.last or time.monotonic()-backups.last>60,'刚刚已完成备份，请稍后再试。',429)
        check(backups.refresh(manual=True),backups.error or '已有备份在进行中，请稍后重试。',503)
    return jsonify(**backups.status(),automatic=persistent,bucket=bool(os.getenv('BUCKET')))

@app.get('/api/payment-alerts')
def payment_alerts():
    # Report only the signed-in seller's pending order ids.
    result=sql("""select o.id from orders o join items i on i.id=o.item
        left join followups f on f.oid=o.id and f.state in ('due','submitted')
        left join payment_proofs p on p.oid=o.id
        where i.owner=? and i.status!='deleted' and (f.state='submitted' or
        (f.id is null and (o.status='paid' or (o.status='confirmed' and p.mode='auto')))) order by o.id""",g.uid)
    return jsonify(uid=g.uid,pending=[r[0] for r in result])

@app.post('/api/guest')
def guest_login():
    check(not g.user or g.guest,'请先退出当前账号',403)
    r=done()
    r.set_cookie('atlas_guest','1',httponly=True,samesite='Lax',secure=SECURE)
    return r

@app.post('/api/login')
@app.post('/api/register')
def login():
    student=field('student',32).upper()
    password=request.form.get('password','')
    check(re.fullmatch(r'[A-Z0-9-]{4,32}',student),'学号需为 4 至 32 位字母或数字，可带短横线',400)
    check(8<=len(password)<=128 and password.strip(),'密码长度需为 8 至 128 位',400)
    if request.path.endswith('register'):
        check(request.form.get('internal')=='yes','请先确认北师大学生身份及资料不外传承诺。如未看到选项，请刷新页面。',400)
        name=field('name',40)
        check(len(name)>=2 and any(c.isalpha() for c in name),'请填写完整姓名',400)
        alias=field('alias',24,False) or '山友'+secrets.token_hex(3)
        check(student not in alias.upper(),'请勿在昵称中公开学号',400)
        try:
            uid=sql('insert into users(student,name,alias,password) values(?,?,?,?)',student,name,alias,generate_password_hash(password)).lastrowid
        except sqlite3.IntegrityError: abort(409,description='该学号已注册，请直接登录')
    else:
        u=one('select * from users where student=?',student)
        check(u and check_password_hash(u['password'],password),'学号或密码有误',401)
        uid=u['id']
        sql('begin immediate')
        check(one('select 1 from users where id=? and password=?',uid,u['password']),'登录信息已变更，请重新登录',401)
    check(sql('update member_info set last_login=unixepoch() where uid=? and suspended=0',uid).rowcount,
          '账号已停用。如有疑问，请联系开发者。',403)
    token=secrets.token_urlsafe(36)
    sql('delete from sessions where expires<=unixepoch() or token=?',g.token)
    ttl=86400*(14 if request.form.get('remember') else 1)
    sql('insert into sessions values(?,?,unixepoch()+?)',token,uid,ttl)
    r=done()
    r.set_cookie('atlas',token,httponly=True,samesite='Lax',secure=SECURE,max_age=ttl if request.form.get('remember') else None)
    r.delete_cookie('atlas_guest')
    return r
@app.post('/api/logout')
def logout():
    sql('delete from sessions where token=?',g.token)
    r=done()
    r.delete_cookie('atlas')
    r.delete_cookie('atlas_guest')
    return r
@app.post('/api/password')
def password():
    p=request.form.get('password','')
    check(check_password_hash(one('select password from users where id=?',g.uid)[0],request.form.get('old','')),'原密码不正确',400)
    check(8<=len(p)<=128 and p.strip(),'新密码至少 8 位',400)
    sql('update users set password=? where id=?',generate_password_hash(p),g.uid)
    sql('delete from sessions where uid=? and token!=?',g.uid,g.token)
    sql('delete from recovery_codes where uid=?',g.uid)
    return done()
@app.get('/api/state')
def state():
    sql('begin')
    rev=revision()
    conf=dict(one('select * from settings'))
    credit=one("select v from metadata where k='library-credit'")
    conf['credit']=credit[0] if credit else ''
    if not g.user: return jsonify(settings=conf,user=None,revision=rev)
    items=rows("""select i.id,i.title,coalesce((select total from item_downloads where item=i.id),0) downloads,i.materialYear,i.audience,i.folder,i.stage,i.schoolYear,i.edition,i.volume,i.cohort,i.teacher,i.ext,i.size,i.price,i.status,i.created,i.updated,i.linkExpiry,i.owner,
    coalesce(nullif(i.author,''),u.alias,'资料库') author,
    (i.source is not null or coalesce(u.admin,0)=1) libraryCredit,i.owner=? mine,m.item is not null marked,
    (select count(*) from comments where target='item' and tid=i.id) comments,
    (select count(*) from comments where target='item' and tid=i.id and kind in ('报错','链接失效')) errors
    from items i left join users u on u.id=i.owner left join marks m on m.item=i.id and m.uid=?
    where i.status!='deleted' and (i.status='public' or ? or i.owner=? or exists(select 1 from orders where item=i.id and buyer=? and status in ('paid','confirmed')))
    order by i.created desc,i.id desc""",g.uid,g.uid,g.admin,g.uid,g.uid)
    posts=rows("""select p.*,u.alias author,p.owner=? mine,(select count(*) from comments where target='post' and tid=p.id) comments from posts p join users u on u.id=p.owner order by p.id desc""",g.uid)
    orders=rows("""select o.*,i.title,i.status='deleted' deleted,u.alias buyerName,s.uid=? seller,p.mode proofMode,
        (p.mode='auto' and (p.reason like '%单号与其他订单重复%' or p.reason like '%金额不符%' or
        p.reason like '%交易状态需确认%' or p.reason like '%收款人不符%')) proofWarning,po.created pointPaid,po.refunded pointRefunded,
        s.uid sellerId,v.alias sellerName,f.id followId,f.state followState,f.note followNote,
        (i.status='public' and i.price=o.amount and i.qr=cr.receipt and i.owner=s.uid and m.suspended=0) payable
        from orders o join items i on i.id=o.item join users u on u.id=o.buyer
        join order_sellers s on s.oid=o.id left join payment_proofs p on p.oid=o.id
        left join point_orders po on po.oid=o.id
        left join checkout_receipts cr on cr.oid=o.id
        left join users v on v.id=s.uid left join member_info m on m.uid=s.uid
        left join followups f on f.oid=o.id and f.state in ('due','submitted')
        where (o.buyer=? and (i.status in ('public','deleted') or o.status!='open'))
           or (s.uid=? and o.status!='open') order by o.id desc""",g.uid,g.uid,g.uid)
    for x in items:
        if x['status']=='hidden' and (x['mine'] or g.admin):
            reason=one('select reason from returns where item=?',x['id'])
            if reason:x['reason']=reason[0]
    unread=one("select count(*) from support where reply=''")[0] if g.admin else 0
    key=DATA/'绑定码'
    bindKey=key.read_text() if g.admin and not CLOUD and key.is_file() else None
    claimable=bool(not g.guest and CLOUD and not one('select 1 from users where admin=1'))
    muted=bool(one('select k from metadata where k=?','notice-v2:'+str(g.uid)))
    for entry in items:
        entry['displayTitle']=display_title(entry)
        if entry.pop('libraryCredit') and conf['credit']:
            entry['curator']=conf['credit']
            if entry['author'] in ('资料库整理','资料库'):
                entry['author']=conf['credit']
    titles={e['id']:e['displayTitle'] for e in items}
    for order in orders:
        if order['item'] in titles:order['title']=titles[order['item']]
    notices=rows('select id,title,body,created,version from announcements order by id desc')
    return jsonify(bookPending=books.pending(one),points=points.summary(one),mail=messages.summary(one),audiences=AUDIENCES,yearLimit=year_limit(),school=SCHOOL,schoolFolders=SCHOOL_FOLDERS,receipts=pay_options(),announcements=notices,muted=muted,unread=unread,claimable=claimable,bindKey=bindKey,revision=rev,user=dict(g.user),settings=conf,folders=[r[0] for r in sql('select path from folders order by rowid')],items=items,posts=posts,orders=orders)
def order_for(i):
    if g.guest:return None
    return one('select id,ref,status from orders where item=? and buyer=?',i,g.uid)
def item(i):
    x=one("select * from items where id=? and status!='deleted'",i)
    check(x,code=404)
    if g.guest:check(x['status']=='public',code=404)
    if x['status']!='public' and not (g.admin or x['owner']==g.uid):
        o=order_for(i)
        check(x['status']=='hidden' and o and o['status'] in ['paid','confirmed'],code=404)
    return x
def access(x):
    if g.guest:return False
    if x['owner']==g.uid or x['price']==0:return True
    o=order_for(x['id'])
    return bool(o and o['status']=='confirmed')
def can_delete_item(x):
    if g.guest:return False
    # Imported files and official links belong to the library, even if a
    # developer previously became their payee by approving a local file.
    return bool(g.admin or (x['owner']==g.uid and x['source'] is None))
def comments(t,i):
    return rows('select c.id,c.owner,kind,body,created,u.alias author,c.owner=? mine from comments c join users u on c.owner=u.id where target=? and tid=? order by c.id desc',g.uid,t,i)
def etag(x):
    return hashlib.sha256(json.dumps([x[k] for k in ('title','folder','teacher','cohort','materialYear','audience','grade','bio','description','link','code','linkExpiry','status','price','qr','owner',*SCHOOL_KEYS)]).encode()).hexdigest()
@app.get('/api/item/<int:i>')
def detail(i):
    x=item(i)
    a=access(x)
    o=order_for(i)
    automatic=bool(o and x['price'] and x['status']=='public' and x['qr'])
    follow=one("select state from followups where oid=? and state in ('due','submitted')",o['id']) if o else None
    return jsonify(id=i,proofEnabled=automatic,followState=follow[0] if follow else None,checkoutPaused=bool(x['price'] and not a and seller_paused(x)),grade=x['grade'] if not g.guest and x['folder'].endswith('/期末资料') else '',canDelete=can_delete_item(x),original=etag(x) if x['owner']==g.uid or g.admin else None,description=x['description'],bio=x['bio'],link=x['link'] if a else None,code=x['code'] if a else None,access=a,order=dict(o) if o else None,comments=comments('item',i))
from flask import redirect
from urllib.parse import quote
def bucket(prefix=''):
    import boto3
    from botocore.config import Config
    return boto3.client('s3',endpoint_url=os.environ[prefix+'ENDPOINT'],region_name=os.getenv(prefix+'REGION','auto'),
       aws_access_key_id=os.environ[prefix+'ACCESS_KEY_ID'],aws_secret_access_key=os.environ[prefix+'SECRET_ACCESS_KEY'],
       config=Config(signature_version='s3v4',s3={'addressing_style':'path' if prefix else 'virtual'}))

def object_store(blob):
    if blob.startswith('s3:extra/'):
        check(extra_ready(),'扩展存储暂不可用，请联系开发者。',503)
        return bucket('EXTRA_'),os.environ['EXTRA_BUCKET'],blob[9:]
    return bucket(),os.environ['BUCKET'],blob[3:]

def offload(key):
    if not os.getenv('BUCKET'):return key
    blob='s3:'+key
    if extra_ready():
        totals=storage_totals()
        size=(BLOBS/key).stat().st_size
        if totals.get('primary',{}).get('size',0)+size>pool_limit('PRIMARY_TARGET_GB'):
            check(totals.get('extra',{}).get('size',0)+size<=pool_limit('EXTRA_TARGET_GB'),
                  '扩展存储达到规划容量，请改用网盘链接。',507)
            blob='s3:extra/'+key
    client,name,remote=object_store(blob)
    client.upload_file(str(BLOBS/key),name,remote)
    (BLOBS/key).unlink()
    return blob
def serve_blob(x,mime,name,download):
    if (x['blob'] or '').startswith('s3:'):
        disposition=('attachment' if download else 'inline')+"; filename*=UTF-8''"+quote(name,safe='')
        client,name,key=object_store(x['blob'])
        params={'Bucket':name,'Key':key,'ResponseContentType':mime,'ResponseContentDisposition':disposition}
        return redirect(client.generate_presigned_url('get_object',Params=params,ExpiresIn=180))
    return send_file(file_path(x),as_attachment=download,download_name=name,mimetype=mime,conditional=True)
def file_path(x):
    if x['blob']: return BLOBS/x['blob']
    check(g.admin and x['status']=='private' and x['source'])
    p=Path(x['source']).resolve()
    check(any(p.is_relative_to(Path.home()/'Desktop'/d) for d in ('大学','大四')) and p.is_file(),'原文件已移动或不可用',404)
    return p
@app.get('/file/<int:i>')
def download(i):
    x=item(i)
    check(access(x) and not x['link'],'请先完成授权')
    name=re.sub(r'[/\\:\x00-\x1f]','_',display_title(x)).encode()[:235].decode('utf-8','ignore')
    result=serve_blob(x,'application/octet-stream',name+'.'+x['ext'].lower(),True)
    if request.method=='GET' and result.status_code<400:
        traffic('download',x['size'])
        if x['status']=='public' and x['owner']!=g.uid and result.status_code in (200,302,307,206) and (
                not request.range or request.range.ranges[0][0]==0):
            sql("insert into item_downloads values(?,1) on conflict(item) do update set total=total+1",i)
        db().commit()
    return result
import base64, subprocess, tempfile
from functools import lru_cache

preview_lock=Lock()

@lru_cache(maxsize=6)
def render_sample(blob,local,ext):
    with tempfile.TemporaryDirectory(prefix='atlas-preview-') as temp:
        folder=Path(temp)
        source=folder/('source.'+ext)
        if blob.startswith('s3:'):
            from boto3.s3.transfer import TransferConfig
            client,name,key=object_store(blob)
            client.download_file(name,key,str(source),Config=TransferConfig(use_threads=False))
        else:shutil.copyfile(local,source)
        options={}
        if sys.platform.startswith('linux') and os.geteuid()==0:
            os.chown(folder,65534,65534)
            os.chown(source,65534,65534)
            options=dict(user=65534,group=65534,extra_groups=[])
        env={k:os.environ[k] for k in ('PATH','LANG','PYTHONPATH','TMPDIR') if k in os.environ}
        env.update(HOME=str(folder),TMPDIR=str(folder),SAL_USE_VCLPLUGIN='svp')
        subprocess.run([sys.executable,'-B',str(BASE/'preview_pdf.py'),str(source),str(folder)],
            timeout=60,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=env,**options)
        return tuple(base64.b64encode(p.read_bytes()).decode('ascii') for p in (folder/'1.jpg',folder/'2.jpg') if p.is_file())

def preview_pages(x):
    check(not request.args,'仅提供前两页预览',400)
    blob=x['blob'] or ''
    local='' if blob.startswith('s3:') else str(file_path(x))
    try:
        if not preview_lock.acquire(timeout=12):abort(503,description='预览生成中，请稍后重试')
        try:pages=render_sample(blob,local,x['ext'].lower())
        finally:preview_lock.release()
    except HTTPException:raise
    except Exception:
        app.logger.warning('Document preview unavailable for item %s',x['id'])
        abort(422,description='暂时无法生成预览，请稍后重试或反馈问题。')
    check(pages,'未能读取预览页面',422)
    return jsonify(pages=pages)

@app.get('/preview/<int:i>')
def preview(i):
    x=item(i)
    ext=x['ext'].lower()
    check(access(x) and not x['link'] and ext in set(images)|{'pdf','doc','docx'})
    return preview_pages(x)
def seller_paused(x):
    return one('select 1 from member_info where uid=? and suspended=1',x['owner'])

@app.get('/qr/<int:i>')
def qr(i):
    x=item(i)
    order=order_for(i)
    check(x['price'] and x['qr'] and ((order and not one('select 1 from point_orders where oid=?',order['id'])) or x['owner']==g.uid))
    check(not seller_paused(x),'暂时无法收款，请勿支付。',409)
    if request.args.get('ref'):check(order and order['ref']==request.args['ref'],'订单已变动，请刷新',409)
    if x['qr'].startswith('saved:'):return app.response_class(saved_png(x['owner'],x['qr']),mimetype='image/png')
    return send_file(BLOBS/x['qr'],mimetype='image/png')

images={'jpg':'JPEG','jpeg':'JPEG','png':'PNG','gif':'GIF','webp':'WEBP','bmp':'BMP','tiff':'TIFF','tif':'TIFF','avif':'AVIF'}
allowed=set(images)|{'doc','docx','pdf','ppt','pptx','csv','xlsx','geojson','zip'}
def zip_only(f):
    return f.endswith('/数据') or (f.startswith('学科课程/') and f.endswith('/PPT'))
def save(f,isqr=False,folder_name=''):
    check(f and f.filename,'请上传微信收款码图片' if isqr else '请选择文件',400)
    ext=Path(f.filename).suffix[1:].lower()
    check(ext in (images if isqr else allowed),'暂不支持该文件格式',400)
    check(not zip_only(folder_name) or ext=='zip','请将同一课程的课件或同组数据整理为一个 ZIP 压缩包',400)
    stream=f.stream
    size=stream.seek(0,2)
    check(0<size<=(5 if isqr else 100)*1024**2,'收款码限 5 MB，资料限 100 MB，文件不能为空',400)
    stream.seek(0)
    key=secrets.token_hex(24)
    path=BLOBS/key
    try:
        if ext in images:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                im=Image.open(stream)
                if im.format!=images[ext] or im.width*im.height>(16000000 if isqr else 60000000): raise ValueError
                if isqr:
                    im=ImageOps.exif_transpose(im).convert('RGB')
                    im.thumbnail((1400,1400))
                    im.save(path,format='PNG',exif=b'')
                else: im.verify()
        elif ext in ('csv','geojson'):
            beginning=stream.read(4096)
            if b'\x00' in beginning or ext=='geojson' and not beginning.lstrip().startswith(b'{'):raise ValueError
        elif ext=='zip':
            with zipfile.ZipFile(stream) as z:
                valid={'shp','shx','dbf','prj','cpg','sbn','sbx','xml','geojson','json','kml','kmz','gpkg','tif','tiff','csv','xlsx','txt','pdf','png','jpg','jpeg','qgs','qgz','qml','lyr','sld','tfw','grd','asc','bil','hdr','nc','img','ovr','aux','sdf','shp','qix'}
                slides=folder_name.endswith('/PPT')
                if slides:valid={'ppt','pptx','pdf','png','jpg','jpeg','txt'}
                useful=False
                if not z.infolist() or len(z.infolist())>5000 or sum(y.file_size for y in z.infolist())>1500*1024**2:raise ValueError
                for y in z.infolist():
                    if y.is_dir() or y.filename.startswith('__MACOSX/') or Path(y.filename).name=='.DS_Store':continue
                    suffix=Path(y.filename).suffix.lower()
                    if not slides or suffix in ('.pdf','.ppt','.pptx'):useful=True
                    if chr(92) in y.filename or ':' in y.filename or (y.external_attr>>16)&0o170000==0o120000:raise ValueError
                    if y.flag_bits&1 or '..' in Path(y.filename).parts or y.filename.startswith(('/','\\')) or y.filename.split('.')[-1].lower() not in valid:raise ValueError
                if not useful:raise ValueError
        elif ext in ('pptx','docx','xlsx'):
            with zipfile.ZipFile(stream) as z:
                names=z.namelist()
                main={'pptx':'ppt/presentation.xml','docx':'word/document.xml','xlsx':'xl/workbook.xml'}[ext]
                if main not in names or '[Content_Types].xml' not in names or any(n.lower().endswith('vbaproject.bin') for n in names): raise ValueError
        elif not stream.read(16).startswith(b'%PDF-' if ext=='pdf' else bytes.fromhex('d0cf11e0a1b11ae1')): raise ValueError
    except Exception:
        path.unlink(missing_ok=True)
        if ext=='zip':abort(400,description='请检查 ZIP，课程课件包须含 PPT、PPTX 或 PDF，数据包请只包含数据和配套说明。请勿嵌套压缩包。')
        abort(400,description='文件内容与扩展名不符、图片过大或文件损坏')
    if not isqr:
        check(shutil.disk_usage(BLOBS).free>size+40*1024**2,'站点存储不足，请改用网盘链接',507)
        stream.seek(0)
        f.save(path)
    return key,ext.upper(),size
def link_fields():
    l=field('link',1500)
    try:
        u=urlsplit(l)
        check(u.scheme=='https' and u.hostname and '.' in u.hostname and not u.username and not re.search(r'[\s\\\x00-\x1f]',l),'请输入有效的 HTTPS 网盘地址',400)
    except ValueError:abort(400,description='网盘地址无效')
    if request.form.get('mode')=='campus' or u.hostname=='pan.bnu.edu.cn':
        check(u.netloc.lower()=='pan.bnu.edu.cn' and u.path not in ('','/','/user/login','/about','/helpCenter')
              and not u.path.startswith('/user/'),'请复制师大云盘的文件外链，不要填写登录页或个人主页。',400)
    return l,field('code',120,False)
def folder():
    f=field('folder',250)
    check(one('select 1 from folders where path=?',f),'请先选择有效目录',400)
    check(not f.endswith('/待补充培养方案') and not one("select 1 from folders where instr(path,?)=1",f+'/'),'请选择具体课程和资料类型',400)
    custom=field('custom',24,False)
    if custom:
        check(f.endswith('/其他资料') and re.fullmatch(r'[a-zA-Z0-9一-龥（）()· _+-]{1,24}',custom),'请选择其他资料，并填写不超过 24 字的类别',400)
        parent=f.rsplit('/',1)[0]
        f=parent+'/'+custom
        check(not one("select 1 from folders where instr(path,?)=1",f+'/'),'该目录已有子分类，请直接选择子分类',400)
        check(one('select count(*) from folders where substr(path,1,?)=?',len(parent)+1,parent+'/')[0]<40 or one('select 1 from folders where path=?',f),'当前课程自定义类别过多，请联系管理员',400)
    return f
def cohort_value(dest,default=''):
    if dest in SCHOOL_FOLDERS:return ''
    if dest.startswith('教务资料/培养方案/'):
        yr=dest.split('/')[2]
        return yr if yr.endswith('级') else ''
    value=request.form.get('cohort',default).strip()
    check(value in ('','2023级','2024级','2025级','2026级'),'请选择适用年级',400)
    return value
def pay_options():
    if g.guest:return []
    result=[dict(value='saved:'+str(c['id']),label=c['label'],url='/receipt/'+str(c['id'])) for c in sql('select id,label from receipts where uid=? and listed=1 order by id desc',g.uid)]
    if g.admin and one('select id from tip'):
        result.append(dict(value='tip',label='开发者打赏码',url='/tip.png'))
    return result

def saved_png(owner,key,listed=False):
    check(re.fullmatch('saved:[0-9]{1,15}',key),'请选择本人的微信收款码',400)
    row=one('select png from receipts where id=? and uid=? and (listed or ?)',key[6:],owner,not listed)
    check(row,'此收款码不可用，请重新选择',403)
    return row['png']

def receipt_key(current=None):
    choice=field('qrChoice',32,False) or ('new' if request.files.get('qr') else 'keep')
    if choice=='keep':
        check(current,'请先选择或上传微信收款码',400)
        return current
    if choice.startswith('saved:'):
        saved_png(g.uid,choice,True)
        return choice
    if choice=='tip':
        check(g.admin)
        tip=one('select png from tip')
        check(tip,'请先设置打赏收款码',400)
        png=tip['png']
        title='开发者打赏码'
    else:
        check(choice=='new','收款码选项无效',400)
        title=field('qrLabel',32,False)
        key=save(request.files.get('qr'),True)[0]
        try:png=(BLOBS/key).read_bytes()
        finally:(BLOBS/key).unlink(missing_ok=True)
    digest=hashlib.sha256(png).hexdigest()
    previous=one('select id,label from receipts where uid=? and digest=?',g.uid,digest)
    if previous:
        i=previous['id']
        if choice=='new':
            sql('update receipts set listed=1,label=? where id=?',title or previous['label'],i)
    else:
        i=sql('insert into receipts(uid,label,digest,png,listed) values(?,?,?,?,?)',g.uid,title,digest,png,choice!='tip').lastrowid
        if not title:sql('update receipts set label=? where id=?','微信收款码 '+str(i),i)
    return 'saved:'+str(i)

def release_receipt(key):
    if key and key.startswith('saved:'):
        sql('delete from receipts where id=? and listed=0 and not exists(select 1 from items where qr=?)',key[6:],key)

@app.get('/receipt/<int:i>')
def my_receipt(i):
    return app.response_class(saved_png(g.uid,'saved:'+str(i),True),mimetype='image/png')

@app.post('/api/receipt')
def manage_receipts():
    sql('begin immediate')
    action=field('action',10)
    if action=='add':
        check(request.files.get('qr') and request.form.get('qrChoice','new')=='new','请选择微信收款码',400)
        receipt_key()
    elif action=='remove':
        i=number()
        check(sql('update receipts set listed=0 where uid=? and id=? and listed=1',g.uid,i).rowcount)
        release_receipt('saved:'+str(i))
    else:abort(400,description='操作无效')
    sql('update revisions set id=id+1')
    return done()

def edit_pricing(x):
    if not any(k in request.form for k in ('price','charge','qrChoice')) and not request.files.get('qr'):return
    check(x['owner']==g.uid or (g.admin and not x['owner'] and x['source']),'只能调整自己发布或整理的资料价格')
    amount=price_cents() if 'price' in request.form or 'charge' in request.form else x['price']
    if amount and not x['price']:
        check(request.form.get('saleRights')=='yes' or request.form.get('rights')=='yes','请确认拥有收费分享权限',400)
    key=receipt_key(x['qr']) if amount else None
    apply_price(x,amount,key)

def apply_price(x,amount,key):
    if amount==x['price'] and (key==x['qr'] or not amount):return False
    check(not one("select 1 from orders where item=? and status='paid'",x['id']),'还有待核实的付款，请先处理后再改价或更换收款码。',409)
    check(not one("select 1 from followups f join orders o on o.id=f.oid where o.item=? and f.state in ('due','submitted')",x['id']),'请先处理该资料的补缴提醒',409)
    sql("delete from orders where item=? and status='open'",x['id'])
    sql('update items set price=?,qr=?,owner=? where id=?',amount,key,g.uid,x['id'])
    release_receipt(x['qr'])
    return True

def bulk_block(x,pending):
    if x['owner']!=g.uid and (x['owner'] or not x['source']):return '其他上传者'
    if x['ext']=='官网':return '官网链接'
    if x['id'] in pending:return '待核实付款'
    return ''

@app.get('/api/bulk-pricing')
def pricing_catalog():
    check(g.admin)
    sql('begin')
    pending={r[0] for r in sql("select item from orders where status='paid'")}
    entries=[]
    for x in sql("select * from items where status='public' order by folder,title,id"):
        reason=bulk_block(x,pending)
        entries.append(dict(id=x['id'],title=display_title(x),folder=x['folder'],price=x['price'],
                            reason=reason,version=None if reason else etag(x)))
    return jsonify(items=entries,receipts=pay_options())

@app.post('/api/bulk-pricing')
def bulk_pricing():
    check(g.admin)
    try:selected=json.loads(field('selection',240000))
    except ValueError:abort(400,description='请选择资料')
    check(isinstance(selected,dict) and 0<len(selected)<=2500,'每次请选择 1 至 2500 份资料',400)
    check(field('charge',10) in ('paid','free'),'请选择分享方式',400)
    amount=price_cents()
    if amount:check(request.form.get('saleRights')=='yes','请确认拥有收费分享权限',400)
    sql('begin immediate')
    pending={r[0] for r in sql("select item from orders where status='paid'")}
    items=[]
    for key,version in selected.items():
        check(re.fullmatch('[1-9][0-9]{0,14}',key),'资料编号无效',400)
        x=one("select * from items where id=? and status='public'",int(key))
        check(x and not bulk_block(x,pending) and version==etag(x),
              '资料或订单已变动，本次没有改价。请重新打开批量定价核对。',409)
        items.append(x)
    receipt=receipt_key() if amount else None
    changed=sum(apply_price(x,amount,receipt) for x in items)
    return done(changed=changed,total=len(items))

def price_cents():
    if request.form.get('charge')=='free':return 0
    price=field('price',10,False) or '0'
    check(re.fullmatch(r'\d{1,3}(?:\.\d{1,2})?',price),'价格最多两位小数',400)
    a,_,b=price.partition('.')
    cents=int(a)*100+int(b.ljust(2,'0'))
    check(cents==0 or 10<=cents<=20000,'收费范围为 0.10 至 200 元',400)
    check(request.form.get('charge')!='paid' or cents>0,'请填写收费金额',400)
    return cents
@app.post('/api/upload')
def upload():
    check(request.form.get('rights')=='yes','请先确认分享权限',400)
    title=field('title',250)
    f=folder()
    bio=field('bio',500,False)
    desc=field('description',1200,False)
    cents=price_cents()
    naming=naming_fields(f)
    cohort=cohort_value(f)
    school=school_values(f,title)
    teacher=field('teacher',70,False)
    grade=field('grade',50,False) if f.endswith('/期末资料') else ''
    file=request.files.get('file')
    link=field('link',1500,False)
    check(bool(link)!=bool(file),'请提供一份文件或一个网盘链接',400)
    blob=code=q=None
    size=0
    ext='网盘'
    if link: link,code=link_fields()
    try:
        if file:
            blob,ext,size=save(file,folder_name=f)
            digest=points.fingerprint(None,BLOBS/blob)
            points.check_unique(globals(),digest,size)
            if cents:q=receipt_key()
            blob=offload(blob)
        else:
            digest=points.fingerprint(link,None)
            points.check_unique(globals(),digest)
            if cents:q=receipt_key()
        sql('insert or ignore into folders values(?)',f)
        i=sql('insert into items(owner,title,folder,bio,description,price,ext,size,blob,link,code,qr) values(?,?,?,?,?,?,?,?,?,?,?,?)',g.uid,title,f,bio,desc,cents,ext,size,blob,link,code,q).lastrowid
        sql('update items set cohort=?,teacher=?,grade=?,stage=?,schoolYear=?,edition=?,volume=?,materialYear=?,audience=? where id=?',cohort,teacher,grade,*school,*naming,i)
        if link:sql('update items set linkExpiry=? where id=?',link_expiry(),i)
        traffic('link' if link else 'upload',size)
        return done(id=i,reward=points.reward_upload(sql,i,digest,title))
    except Exception:
        for k in [blob]:
            if k:(BLOBS/k).unlink(missing_ok=True)
        raise
@app.post('/api/edit')
def edit():
    sql('begin immediate')
    x=item(number())
    if request.form.get('original'):
        check(request.form['original']==etag(x),'该资料刚被修改，请重新打开详情后再编辑。当前输入已保留。',409)
    check(x['owner']==g.uid or g.admin)
    t=field('title',250)
    if 'teacher' in request.form:sql('update items set teacher=? where id=?',field('teacher',70,False),x['id'])
    dest=folder()
    sql('update items set cohort=?,stage=?,schoolYear=?,edition=?,volume=?,materialYear=?,audience=? where id=?',cohort_value(dest,x['cohort']),*school_values(dest,t,x),*naming_fields(dest,x),x['id'])
    check(not zip_only(dest) or x['ext'] in ('ZIP','网盘') or dest==x['folder'],'请先将课件或数据打包为 ZIP 后上传',400)
    if not dest.endswith('/期末资料'):sql("update items set grade='' where id=?",x['id'])
    elif 'grade' in request.form:sql('update items set grade=? where id=?',field('grade',50,False),x['id'])
    sql('insert or ignore into folders values(?)',dest)
    sql('update items set title=?,folder=?,bio=?,description=? where id=?',t,dest,field('bio',500,False),field('description',1200,False),x['id'])
    edit_pricing(x)
    if x['owner']==g.uid and one('select 1 from returns where item=?',x['id']):
        sql("update items set status='public',updated=unixepoch() where id=?",x['id'])
        sql('delete from returns where item=?',x['id'])
    if x['ext']=='网盘' and x['owner']==g.uid and 'link' in request.form:
        link,code=link_fields()
        if 'linkExpiry' in request.form:sql('update items set linkExpiry=? where id=?',link_expiry(),x['id'])
        if link!=x['link']:
            digest=points.fingerprint(link,None)
            points.check_unique(globals(),digest,exclude=x['id'])
            sql('insert or replace into catalog_fingerprints values(?,?)',x['id'],digest)
        sql('update items set link=?,code=?,updated=unixepoch() where id=?',link,code,x['id'])
    return done()
@app.post('/api/visibility')
def visibility():
    db().execute('begin immediate')
    x=item(number())
    check(g.admin or g.uid==x['owner'])
    if x['status']=='hidden' and x['owner']==g.uid and not g.admin:
        check(not one('select 1 from moderation where item=?',x['id']),'开发者已下架该资料')
    if g.admin and x['owner']!=g.uid:
        if x['status']=='public':sql('insert or ignore into moderation values(?)',x['id'])
        else:sql('delete from moderation where item=?',x['id'])
    if one('select 1 from returns where item=?',x['id']):
        check(g.admin,'请先根据退回原因编辑资料')
        sql('delete from returns where item=?',x['id'])
    status='hidden' if x['status']=='public' else 'public'
    if x['status']=='private':
        check(g.admin and request.form.get('rights')=='yes','请逐份核实来源、隐私与授权')
        path=file_path(x)
        check(path.suffix[1:].lower() in allowed and path.stat().st_size==x['size'],'文件已改变，请重新核对',400)
        cents=price_cents()
        q=receipt_key() if cents else None
        key=secrets.token_hex(24)
        digest=points.fingerprint(None,path)
        points.check_unique(globals(),digest,x['size'],x['id'])
        sql('insert or replace into catalog_fingerprints values(?,?)',x['id'],digest)
        try:
            shutil.copyfile(path,BLOBS/key)
            sql("update items set blob=?,created=unixepoch(),owner=?,price=?,qr=? where id=?",key,g.uid,cents,q,x['id'])
        except Exception:
            (BLOBS/key).unlink(missing_ok=True)
            raise
    sql('update items set status=? where id=?',status,x['id'])
    return done()
@app.post('/api/mark')
def mark():
    sql('begin immediate')
    i=item(number())['id']
    if not sql('delete from marks where uid=? and item=?',g.uid,i).rowcount:sql('insert into marks values(?,?)',g.uid,i)
    return done()
@app.post('/api/order')
def order():
    sql('begin immediate')
    x=item(number())
    check(x['price'] and x['owner']!=g.uid and x['status']=='public')
    check(not seller_paused(x),'暂时无法收款，请勿支付。',409)
    check(not one("select 1 from orders where item=? and buyer=? and status='confirmed'",x['id'],g.uid),'资料已经解锁，请刷新查看',409)
    if 'price' in request.form:check(str(x['price'])==request.form['price'],'价格已更新，请重新打开资料',409)
    sql('insert or ignore into orders(id,item,buyer,amount,ref) values(?,?,?,?,?)',secrets.randbelow(9*10**14)+10**14,x['id'],g.uid,x['price'],secrets.token_hex(5).upper())
    return done(**dict(order_for(x['id'])))
@app.post('/api/paid')
def paid():
    sql('begin immediate')
    sql("delete from payment_proofs where oid=? and mode='rejected' and oid in (select id from orders where buyer=?)",number(),g.uid)
    if request.form.get('ref'):
        check(one('select 1 from orders where id=? and ref=? and buyer=?',number(),request.form['ref'],g.uid),'订单已变更。若已经转账，请勿重复付款，请联系上传者。',409)
    check(sql("""update orders set status='paid' where id=? and buyer=? and status='open' and item in
    (select id from items where status='public')""",number(),g.uid).rowcount)
    return done()
@app.post('/api/confirm')
@app.post('/api/reject')
def confirm():
    sql("begin immediate")
    s='confirmed' if request.path.endswith('confirm') else 'open'
    check(sql("update orders set status=? where id=? and status='paid' and item in (select id from items where owner=? and status!='deleted')",s,number(),g.uid).rowcount)
    if s=='confirmed':
        messages.finish(sql,one,number())
    else:
        check(not one("select 1 from followups where oid=? and state in ('due','submitted')",number()),'请先处理补缴提醒',409)
    sql("update payment_proofs set mode=? where oid=? and mode='review'",'verified' if s=='confirmed' else 'rejected',number())
    return done()
@app.post('/api/post')
def post():
    return done(id=sql('insert into posts(owner,title,body) values(?,?,?)',g.uid,field('title',100),field('body',1600)).lastrowid)
@app.get('/api/post/<int:i>')
def replies(i):
    check(one('select id from posts where id=?',i),code=404)
    return jsonify(comments=comments('post',i))
@app.post('/api/solve')
def solve():
    check(sql('update posts set solved=1-solved where id=? and (owner=? or ?)',number(),g.uid,g.admin).rowcount)
    return done()
@app.post('/api/comment')
def comment():
    sql('begin immediate')
    t=request.form.get('target','item')
    i=number()
    k=request.form.get('kind','评论')
    if t=='item':
        item(i)
        check(k in ('评论','报错','链接失效'),'类型错误',400)
    else:
        check(t=='post' and one('select id from posts where id=?',i),code=404)
        k='回复'
    body=field('body',1200)
    cid=sql('insert into comments(owner,target,tid,kind,body) values(?,?,?,?,?)',g.uid,t,i,k,body).lastrowid
    return done(id=cid,reward=points.reward_answer(sql,i,cid,plain_text(body)) if t=='post' else 0)
def delete_item(i):
    sql('begin immediate')
    x=item(i)
    check(can_delete_item(x))
    check(request.form.get('confirm')=='yes','请先确认删除资料',400)
    if request.form.get('original'):
        check(request.form['original']==etag(x),'资料刚被修改，请重新打开详情核对后再删除。',409)
    for follow in rows("select f.oid from followups f join orders o on o.id=f.oid where o.item=? and f.state in ('due','submitted')",i):
        messages.finish(sql,one,follow['oid'],'cancelled')
    # Preserve the unique source and row id to prevent re-import and id reuse.
    # Orders keep their references and amounts for reconciliation, never access.
    sql("""update items set status='deleted',title='',materialYear=null,audience='',folder='',stage='',schoolYear='',edition='',volume='',teacher='',grade='',author='',bio='',description='',
           ext='',size=0,price=0,blob=null,link=null,code=null,qr=null,updated=unixepoch()
           where id=?""",i)
    sql("delete from comments where target='item' and tid=?",i)
    sql('delete from marks where item=?',i)
    sql('delete from moderation where item=?',i)
    sql('delete from returns where item=?',i)
    release_receipt(x['qr'])
    db().commit()
    # Only remove randomly named service copies. Never follow or unlink source.
    for key in (x['blob'],x['qr']):
        if key and re.fullmatch('s3:(?:(?:extra/)?[0-9a-f]{48}|library/[0-9a-f]{64})',key):
            try:
                client,name,remote=object_store(key)
                client.delete_object(Bucket=name,Key=remote)
            except Exception:app.logger.exception('Bucket cleanup failed for %s',i)
        if key and re.fullmatch('[0-9a-f]{48}',key):
            try:
                (BLOBS/key).unlink(missing_ok=True)
            except OSError:
                app.logger.exception('Could not remove stored copy for deleted item %s',i)
    return jsonify(ok=True)
@app.post('/api/delete')
def delete():
    i=number()
    if request.form.get('target')=='item':return delete_item(i)
    table={'post':'posts','comment':'comments'}.get(request.form.get('target'))
    check(table and sql('delete from '+table+' where id=? and (owner=? or ?)',i,g.uid,g.admin).rowcount)
    if table=='posts':sql("delete from comments where target='post' and tid=?",i)
    return done()
def show_latest_notice():
    latest=one('select title,body from announcements order by id desc limit 1')
    caption=(latest['title']+chr(10)+plain_text(latest['body'])).strip() if latest else ''
    sql('update settings set notice=?',(caption[:199]+'…') if len(caption)>200 else caption)

@app.post('/api/announcement')
def manage_notice():
    check(g.admin)
    sql('begin immediate')
    action=field('action',10)
    check(action in ('add','edit','remove'),'无效操作',400)
    if action!='remove':
        title=field('title',100)
        body=field('body',3000,False)
        check(chr(10) not in title and chr(13) not in title,'标题请用一行文字',400)
    if action=='add':
        sql('insert into announcements(title,body) values(?,?)',title,body)
    else:
        i=number()
        version=field('version',12)
        if action=='remove':
            res=sql('delete from announcements where id=? and version=?',i,version)
        else:
            res=sql('update announcements set title=?,body=?,version=version+1 where id=? and version=?',title,body,i,version)
        check(res.rowcount,'公告已有更新，请重新打开后再操作',409)
    show_latest_notice()
    return done()

@app.post('/api/settings')
def settings():
    check(g.admin)
    theme=field('theme')
    check(theme in ['松柏','海蓝','赭石'])
    popup=field('popup_notice',500,False) if 'popup_notice' in request.form else one('select popup_notice from settings')['popup_notice']
    sql('begin immediate')
    notice=one('select notice from settings')[0]
    if 'notice' in request.form:
        new=field('notice',200,False)
        if new!=notice and new:
            title,_,body=new.partition(chr(10))
            sql('insert into announcements(title,body) values(?,?)',title[:100],body if len(title)<=100 else new)
        notice=new
    sql('update settings set brand=?,subtitle=?,theme=?,notice=?,popup_notice=?',field('brand',8),field('subtitle',30),theme,notice,popup)
    return done()
@app.post('/api/course')
def add_course():
    check(g.admin)
    values=[field(k,40) for k in ('group','category','courseName')]
    group,cat,name=values
    check(all('/' not in v and chr(92) not in v and v.isprintable() and v not in ('.','..','待补充培养方案') for v in values),'请检查名称，不要包含斜线',400)
    key='/'.join(['学科课程',group,cat,name])
    sql('begin immediate')
    check(not one('select 1 from folders where instr(path,?)=1',key+'/'),'该课程已存在',409)
    for suffix in ['PPT','期末资料','教材','数据','其他资料']:
        sql('insert or ignore into folders values(?)',key+'/'+suffix)
    prune_folders()
    sql('update revisions set id=id+1')
    return done(course=key)
@app.post('/api/folder')
def addfolder():
    check(g.admin)
    f=field('path',180)
    parts=f.split('/')
    check(parts[0] in ['教学资源','学科课程','教务资料'] and 2<=len(parts)<=6 and all(s.strip()==s and 0<len(s)<=40 and s not in ('.','..') for s in parts),'请检查目录层级',400)
    if parts[0]=='学科课程':
        check(len(parts)==5 and one("select 1 from folders where instr(path,?)=1",f.rsplit('/',1)[0]+'/'),'新增课程请使用「新增课程」',400)
    check(not one('select 1 from items where folder=? and status!=?',f.rsplit('/',1)[0],'deleted'),'请不要在已有资料的末级目录下再建子层级。',400)
    sql('insert or ignore into folders values(?)',f)
    return done()

@app.post('/api/mute-notice')
def mute_notice():
    sql("insert or replace into metadata values(?,'yes')",'notice-v2:'+str(g.uid))
    sql("update revisions set id=id+1")
    return done()
@app.get('/api/contact')
def contact():
    x=one("select v from metadata where k='contact'")
    return jsonify(contact=x[0] if x else '')
@app.post('/api/contact')
def save_contact():
    check(g.admin)
    sql("insert or replace into metadata values('contact',?)",field('contact',350,False))
    sql('update revisions set id=id+1')
    return done()
books.install(app,globals())
proofs.install(app,globals())
messages.install(app,globals())
points.install(app,globals())
members.install(app,db,sql,one,rows,check,done,field,number)
from support import install
install(app,globals())
import push
push.install(app,globals())
import codes
codes.install(app, db, sql, one, done, field, check)

if __name__=='__main__':
    if 'bind' in sys.argv:
        with app.app_context():
            u=one('select * from users where student=?',input('请输入你已注册的学号：').strip().upper())
            if not u:sys.exit('没有这个账号，请先在网页注册。')
            if input('请核对姓名「'+u['name']+'」和昵称「'+u['alias']+'」，确认为本人请键入 YES：')=='YES':
                sql('update users set admin=(id=?)',u['id'])
                sql('delete from sessions where uid=?',u['id'])
                db().commit()
                print('绑定成功。只有该账号具有开发者权限，请重新登录。')
    else:
        app.run(host='127.0.0.1',port=int(os.getenv('PORT','7831')),debug=False,use_reloader=True, reloader_type='stat')
