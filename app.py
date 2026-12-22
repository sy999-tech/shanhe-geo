"""山河集 · local-first geography library."""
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

BACKEND=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
def release():
    version=hashlib.sha256(BACKEND.encode())
    for name in ('index.html','static/site.css','static/site.js','static/support.js','static/recovery-ui.js','static/mark.svg','static/atlas.png'):
        stat=(BASE/name).stat()
        version.update(f'{stat.st_size}-{stat.st_mtime_ns}'.encode())
    return version.hexdigest()[:20]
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
    db().commit()
def prune_folders():
    sql("""delete from folders where (path in ('教学资源/教学设计','教学资源/PPT 课件') or path like '学科课程/拓展与补充/日语/%')
        and not exists(select 1 from items where folder=folders.path and status!='deleted')""")
with app.app_context(): init()

def check(ok,msg='没有权限',code=403):
    if not ok: abort(code,description=msg)
def field(k,n=160,required=True):
    s=request.form.get(k,'').strip()
    check((s or not required) and len(s)<=n and '\x00' not in s,'请检查必填项和输入长度',400)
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
    if request.path.startswith('/static/') or request.path in ('/','/health'): return
    check(request.host.split(':')[0] in os.getenv('ATLAS_HOSTS','127.0.0.1,localhost').split(',')+[os.getenv('RAILWAY_PUBLIC_DOMAIN','')],'站点地址无效')
    if CLOUD and not os.getenv('RAILWAY_VOLUME_MOUNT_PATH'):
        abort(503,description='正在配置持久存储，暂不接受注册和上传。')
    if request.method=='POST' and request.path!='/api/seed':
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
    g.user=one('select id,alias,admin from users join sessions on users.id=sessions.uid where token=? and expires>unixepoch()',g.token)
    g.guest=not g.user and request.cookies.get('atlas_guest')=='1'
    if g.guest:
        readable=request.method=='GET' and (request.path in ['/api/state','/api/sync'] or re.fullmatch(r'/api/(item|post)/[0-9]+',request.path))
        entry=request.method=='POST' and request.path in ['/api/guest','/api/login','/api/register','/api/logout','/api/recovery-request','/api/recovery-reset','/api/manual-recovery-request']
        check(readable or entry,'游客只能浏览，请先登录',403)
        g.user={'id':None,'alias':'游客','admin':0,'guest':True}
    if request.path not in ['/api/sync','/api/state','/api/register','/api/login','/api/guest','/api/seed','/api/recovery-request','/api/recovery-reset','/api/manual-recovery-request']:
        check(g.user,'请先登录',401)
    if g.user: g.uid,g.admin=g.user['id'],g.user['admin']

@app.after_request
def headers(r):
    r.headers['Cache-Control']='private, no-store' if not request.path.startswith('/static/') else 'no-cache, must-revalidate'
    r.headers['X-Content-Type-Options']='nosniff'
    r.headers['Referrer-Policy']='no-referrer'
    r.headers['Content-Security-Policy']="default-src 'self'; img-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
    return r
@app.get('/health')
def health():
    return jsonify(ok=True,storage=bool(not CLOUD or os.getenv('RAILWAY_VOLUME_MOUNT_PATH')),bucket=bool(os.getenv('BUCKET')))
@app.get('/')
def home():
    version=release()
    return (BASE/'index.html').read_text().replace('__RELEASE__',version)
@app.get('/api/sync')
def sync():
    return jsonify(revision=revision(),release=release(),account=g.uid if g.user and not g.guest else 0)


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
    if not g.user: return jsonify(settings=conf,user=None,revision=rev)
    items=rows("""select i.id,i.title,i.folder,i.cohort,i.teacher,i.ext,i.size,i.price,i.status,i.created,i.updated,i.owner,
    coalesce(nullif(i.author,''),u.alias,'资料库') author,i.owner=? mine,m.item is not null marked,
    (select count(*) from comments where target='item' and tid=i.id) comments,
    (select count(*) from comments where target='item' and tid=i.id and kind in ('报错','链接失效')) errors
    from items i left join users u on u.id=i.owner left join marks m on m.item=i.id and m.uid=?
    where i.status!='deleted' and (i.status='public' or ? or i.owner=? or exists(select 1 from orders where item=i.id and buyer=? and status in ('paid','confirmed')))
    order by i.created desc,i.id desc""",g.uid,g.uid,g.admin,g.uid,g.uid)
    posts=rows("""select p.*,u.alias author,p.owner=? mine,(select count(*) from comments where target='post' and tid=p.id) comments from posts p join users u on u.id=p.owner order by p.id desc""",g.uid)
    orders=rows("""select o.*,i.title,i.status='deleted' deleted,u.alias buyerName,i.owner=? seller
        from orders o join items i on i.id=o.item join users u on u.id=o.buyer
        where (o.buyer=? and (i.status in ('public','deleted') or o.status!='open'))
           or (i.owner=? and o.status!='open') order by o.id desc""",g.uid,g.uid,g.uid)
    for x in items:
        if x['status']=='hidden' and (x['mine'] or g.admin):
            reason=one('select reason from returns where item=?',x['id'])
            if reason:x['reason']=reason[0]
    unread=one("select count(*) from support where reply=''")[0] if g.admin else 0
    key=DATA/'绑定码'
    bindKey=key.read_text() if g.admin and not CLOUD and key.is_file() else None
    claimable=bool(not g.guest and CLOUD and not one('select 1 from users where admin=1'))
    muted=bool(one('select k from metadata where k=?','notice-v2:'+str(g.uid)))
    return jsonify(muted=muted,unread=unread,claimable=claimable,bindKey=bindKey,revision=rev,user=dict(g.user),settings=conf,folders=[r[0] for r in sql('select path from folders order by rowid')],items=items,posts=posts,orders=orders)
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
    return rows('select c.id,kind,body,created,u.alias author,c.owner=? mine from comments c join users u on c.owner=u.id where target=? and tid=? order by c.id desc',g.uid,t,i)
def etag(x):
    return hashlib.sha256(json.dumps([x[k] for k in ('title','folder','teacher','cohort','grade','bio','description','link','code','status')]).encode()).hexdigest()
@app.get('/api/item/<int:i>')
def detail(i):
    x=item(i)
    a=access(x)
    o=order_for(i)
    return jsonify(id=i,grade=x['grade'] if not g.guest and x['folder'].endswith('/期末资料') else '',canDelete=can_delete_item(x),original=etag(x) if x['owner']==g.uid or g.admin else None,description=x['description'],bio=x['bio'],link=x['link'] if a else None,code=x['code'] if a else None,access=a,order=dict(o) if o else None,comments=comments('item',i))
from flask import redirect
from urllib.parse import quote
def bucket():
    import boto3
    from botocore.config import Config
    return boto3.client('s3',endpoint_url=os.environ['ENDPOINT'],region_name=os.getenv('REGION','auto'),
       aws_access_key_id=os.environ['ACCESS_KEY_ID'],aws_secret_access_key=os.environ['SECRET_ACCESS_KEY'],
       config=Config(signature_version='s3v4',s3={'addressing_style':'virtual'}))
def offload(key):
    if not os.getenv('BUCKET'):return key
    bucket().upload_file(str(BLOBS/key),os.environ['BUCKET'],key)
    (BLOBS/key).unlink()
    return 's3:'+key
def serve_blob(x,mime,name,download):
    if (x['blob'] or '').startswith('s3:'):
        disposition=('attachment' if download else 'inline')+"; filename*=UTF-8''"+quote(name,safe='')
        params={'Bucket':os.environ['BUCKET'],'Key':x['blob'][3:],'ResponseContentType':mime,'ResponseContentDisposition':disposition}
        return redirect(bucket().generate_presigned_url('get_object',Params=params,ExpiresIn=180))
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
    name=re.sub(r'[/\\:\x00-\x1f]','_',x['title'])
    return serve_blob(x,'application/octet-stream',name+'.'+x['ext'].lower(),True)
@app.get('/preview/<int:i>')
def preview(i):
    x=item(i)
    ext=x['ext'].lower()
    check(access(x) and not x['link'] and ext in set(images)|{'pdf'})
    mime='application/pdf' if ext=='pdf' else 'image/'+images[ext].lower()
    return serve_blob(x,mime,'preview.'+ext,False)
@app.get('/qr/<int:i>')
def qr(i):
    x=item(i)
    check(x['qr'] and (order_for(i) or x['owner']==g.uid))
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
    if dest.startswith('教务资料/培养方案/'):
        yr=dest.split('/')[2]
        return yr if yr.endswith('级') else ''
    value=request.form.get('cohort',default).strip()
    check(value in ('','2023级','2024级','2025级','2026级'),'请选择适用年级',400)
    return value
def price_cents():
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
    cohort=cohort_value(f)
    file=request.files.get('file')
    link=field('link',1500,False)
    check(bool(link)!=bool(file),'请提供一份文件或一个网盘链接',400)
    blob=code=q=None
    size=0
    ext='网盘'
    if link: link,code=link_fields()
    try:
        if cents:q=save(request.files.get('qr'),True)[0]
        if file:
            blob,ext,size=save(file,folder_name=f)
            blob=offload(blob)
        sql('insert or ignore into folders values(?)',f)
        i=sql('insert into items(owner,title,folder,bio,description,price,ext,size,blob,link,code,qr) values(?,?,?,?,?,?,?,?,?,?,?,?)',g.uid,title,f,bio,desc,cents,ext,size,blob,link,code,q).lastrowid
        sql('update items set cohort=?,teacher=?,grade=? where id=?',cohort,field('teacher',70,False),field('grade',50,False) if f.endswith('/期末资料') else '',i)
        return done(id=i)
    except Exception:
        for k in [q,blob]:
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
    sql('update items set cohort=? where id=?',cohort_value(dest,x['cohort']),x['id'])
    check(not zip_only(dest) or x['ext'] in ('ZIP','网盘') or dest==x['folder'],'请先将课件或数据打包为 ZIP 后上传',400)
    if not dest.endswith('/期末资料'):sql("update items set grade='' where id=?",x['id'])
    elif 'grade' in request.form:sql('update items set grade=? where id=?',field('grade',50,False),x['id'])
    sql('insert or ignore into folders values(?)',dest)
    sql('update items set title=?,folder=?,bio=?,description=? where id=?',t,dest,field('bio',500,False),field('description',1200,False),x['id'])
    if x['owner']==g.uid and one('select 1 from returns where item=?',x['id']):
        amount=price_cents() if 'price' in request.form else x['price']
        check(amount==0 or x['qr'],'免费资料暂不能转为收费',400)
        if amount!=x['price']:
            check(not one("select 1 from orders where item=? and status='paid'",x['id']),'请先核实已有付款',409)
            sql("delete from orders where item=? and status='open'",x['id'])
        sql("update items set status='public',price=?,updated=unixepoch() where id=?",amount,x['id'])
        sql('delete from returns where item=?',x['id'])
    if x['ext']=='网盘' and x['owner']==g.uid:
        sql('update items set link=?,code=?,updated=unixepoch() where id=?',*link_fields(),x['id'])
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
        q=save(request.files.get('qr'),True)[0] if cents else None
        key=secrets.token_hex(24)
        try:
            shutil.copyfile(path,BLOBS/key)
            sql("update items set blob=?,created=unixepoch(),owner=?,price=?,qr=? where id=?",key,g.uid,cents,q,x['id'])
        except Exception:
            (BLOBS/key).unlink(missing_ok=True)
            if q:(BLOBS/q).unlink(missing_ok=True)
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
    sql('insert or ignore into orders(item,buyer,amount,ref) values(?,?,?,?)',x['id'],g.uid,x['price'],secrets.token_hex(5).upper())
    return done(**dict(order_for(x['id'])))
@app.post('/api/paid')
def paid():
    check(sql("""update orders set status='paid' where id=? and buyer=? and status='open' and item in
    (select id from items where status='public')""",number(),g.uid).rowcount)
    return done()
@app.post('/api/confirm')
@app.post('/api/reject')
def confirm():
    s='confirmed' if request.path.endswith('confirm') else 'open'
    check(sql("update orders set status=? where id=? and status='paid' and item in (select id from items where owner=? and status!='deleted')",s,number(),g.uid).rowcount)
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
    return done(id=sql('insert into comments(owner,target,tid,kind,body) values(?,?,?,?,?)',g.uid,t,i,k,field('body',1200)).lastrowid)
def delete_item(i):
    sql('begin immediate')
    x=item(i)
    check(can_delete_item(x))
    check(request.form.get('confirm')=='yes','请先确认删除资料',400)
    if request.form.get('original'):
        check(request.form['original']==etag(x),'资料刚被修改，请重新打开详情核对后再删除。',409)
    # Preserve the unique source and row id to prevent re-import and id reuse.
    # Orders keep their references and amounts for reconciliation, never access.
    sql("""update items set status='deleted',title='',folder='',teacher='',grade='',author='',bio='',description='',
           ext='',size=0,price=0,blob=null,link=null,code=null,qr=null,updated=unixepoch()
           where id=?""",i)
    sql("delete from comments where target='item' and tid=?",i)
    sql('delete from marks where item=?',i)
    sql('delete from moderation where item=?',i)
    sql('delete from returns where item=?',i)
    db().commit()
    # Only remove randomly named service copies. Never follow or unlink source.
    for key in (x['blob'],x['qr']):
        if key and re.fullmatch('s3:(?:[0-9a-f]{48}|library/[0-9a-f]{64})',key):
            try:bucket().delete_object(Bucket=os.environ['BUCKET'],Key=key[3:])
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
@app.post('/api/settings')
def settings():
    check(g.admin)
    theme=field('theme')
    check(theme in ['松柏','海蓝','赭石'])
    popup=field('popup_notice',500,False) if 'popup_notice' in request.form else one('select popup_notice from settings')['popup_notice']
    sql('update settings set brand=?,subtitle=?,theme=?,notice=?,popup_notice=?',field('brand',8),field('subtitle',30),theme,field('notice',200,False),popup)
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
    sql('insert or ignore into folders values(?)',f)
    return done()

# Limited first import for the owner's existing library. Never expose local
# paths, original identifiers, credentials, or attachments through Git.
@app.post('/api/seed')
def seed():
    auth=request.headers.get('X-Import-Key','')
    check(CLOUD and secrets.compare_digest(hashlib.sha256(auth.encode()).hexdigest(),'fc61b0ca01f195488318e3bcab28cb39632e6d7a51e92c136d64a9b007dfbb3a'))
    sql("insert or ignore into metadata values('window',unixepoch()+172800)")
    check(int(one("select v from metadata where k='window'")[0])>time.time(),'导入期已结束')
    db().commit()
    mode=field('mode',12)
    if mode=='marks':
        count=0
        for d in json.loads(field('cohorts',5000,False) or '[]'):
            check(re.fullmatch('[a-f0-9]{64}',d))
            sql("update items set cohort='2023级' where source=? and cohort='' and status='public' and folder like '学科课程/%'",'import:'+d)
        for d,v in json.loads(field('grades',16000)).items():
            check(re.fullmatch('[a-f0-9]{64}',d) and re.fullmatch(r'综合成绩\s+[0-9.优秀良好中等及格通过合不]{1,8}',v))
            count+=sql("update items set grade=? where grade='' and source=? and status='public' and folder like '%/期末资料'",v,'import:'+d).rowcount
        return done(count=count)
    if mode=='bundle':
        removed=json.loads(field('originals',15000))
        check(0<len(removed)<=100 and len(set(removed))==len(removed))
        check(all(re.fullmatch('[a-f0-9]{64}',d) for d in removed))
        new=field('replacement',64,False)
        if new:
            check(re.fullmatch('[a-f0-9]{64}',new))
            key='library/'+new
            size=int(field('size',10))
            check(bucket().head_object(Bucket=os.environ['BUCKET'],Key=key)['ContentLength']==size)
        sql('begin immediate')
        group=[one('select * from items where source=?','import:'+d) for d in removed]
        check(all(x and x['status']=='public' and not x['price'] and not x['owner'] and not one('select 1 from orders where item=?',x['id']) for x in group),'记录已变动',409)
        if new:
            dest=group[0]['folder']
            check(dest.startswith('学科课程/') and dest.endswith('/PPT') and all(x['folder']==dest for x in group))
            actual={r[0] for r in sql("select source from items where source like 'import:%' and folder=? and status='public'",dest)}
            check(actual=={'import:'+d for d in removed},'请核对完整课程',409)
            first=group[0]['id']
            teacher=next((x['teacher'] for x in group if x['teacher']),'')
            sql("""update items set title=?,source=?,ext='ZIP',blob=?,size=?,teacher=?,updated=unixepoch() where id=?""",dest.split('/')[-2]+' · 课程PPT','import:'+new,'s3:'+key,size,teacher,first)
        else:
            check(all(x['folder'] in ('教学资源/地理图片','教学资源/教学设计') or x['folder'].startswith('学科课程/拓展与补充/日语/') for x in group))
        for x in group[1 if new else 0:]:
            i=x['id']
            if new:
                sql("insert or ignore into marks(uid,item) select uid,? from marks where item=?",first,i)
                sql("update comments set tid=? where target='item' and tid=?",first,i)
            sql("delete from marks where item=?",i)
            sql("delete from comments where target='item' and tid=?",i)
            sql("delete from moderation where item=?",i)
            sql("delete from returns where item=?",i)
            sql("""update items set status='deleted',title='',teacher='',folder='',description='',author='',bio='',grade='',size=0,ext='',blob=null,updated=unixepoch() where id=?""",i)
        for x in group:
            if x['blob'] and re.fullmatch('s3:library/[a-f0-9]{64}',x['blob']):
                sql("insert or ignore into metadata values(?,?)",'retired:'+x['source'],x['blob'][3:])
        prune_folders()
        return done(changed=len(group))
    if mode=='cleanup':
        store=bucket()
        retired=rows("select k,v from metadata where k like 'retired:%' limit 24")
        for x in retired:
            check(re.fullmatch('library/[a-f0-9]{64}',x['v']) and not one('select 1 from items where blob=?','s3:'+x['v']))
            store.delete_object(Bucket=os.environ['BUCKET'],Key=x['v'])
            sql('delete from metadata where k=?',x['k'])
            db().commit()
        return done(cleaned=len(retired))
    if mode=='profile':
        contact=field('contact',350)
        sql("insert or replace into metadata values('contact',?)",contact)
        values=json.loads(field('grades',200000))
        count=0
        for digest,value in values.items():
            check(re.fullmatch('[a-f0-9]{64}',digest) and isinstance(value,str) and len(value)<=50)
            count+=sql("update items set grade=? where source=? and status!='deleted' and grade='' and folder like '%/期末资料'",value,'import:'+digest).rowcount
        sql('update revisions set id=id+1')
        return done(count=count)
    if mode=='audit':
        return done(items=rows("select source,status,size,grade!='' graded,folder from items where source like 'import:%'"))
    if mode=='close':
        sql("update metadata set v='0' where k='window'")
        return done()
    digest=field('digest',64)
    check(re.fullmatch('[a-f0-9]{64}',digest))
    source='import:'+digest
    if one('select 1 from items where source=?',source):return done(skip=True)
    check(one("select count(*) from items where source like 'import:%'")[0]<1600)
    t=field('title',255)
    f=field('folder',250)
    ext=field('ext',10)
    check(ext.lower() in allowed and one('select path from folders where path=?',f))
    size=int(field('size',10))
    check(0<size<=600*1024**2)
    key='library/'+digest
    if mode=='begin' and os.getenv('BUCKET'):
        url=bucket().generate_presigned_url('put_object',Params={'Bucket':os.environ['BUCKET'],'Key':key,'ContentLength':size},ExpiresIn=1800)
        return done(url=url)
    if mode=='finish' and os.getenv('BUCKET'):
        info=bucket().head_object(Bucket=os.environ['BUCKET'],Key=key)
        check(info['ContentLength']==size)
        blob='s3:'+key
    else:
        check(mode=='local' and size<25*1024**2 and shutil.disk_usage(BLOBS).free>size+180*1024**2,'请配置对象存储',507)
        file=request.files.get('file')
        check(file and hashlib.sha256(file.read()).hexdigest()==digest)
        file.seek(0)
        blob=secrets.token_hex(24)
        file.save(BLOBS/blob)
    i=sql("insert into items(title,folder,author,source,ext,size,blob,teacher) values(?,?,?,?,?,?,?,?)",t,f,field('author',80),source,ext,size,blob,field('teacher',70,False)).lastrowid
    return done(id=i)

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
from support import install
install(app,globals())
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
