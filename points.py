"""Point balances are derived from signed integer half-points in the private database."""
import hashlib
from datetime import date, timedelta
import secrets
import os
import re
from contextlib import closing
from urllib.parse import urlsplit, urlunsplit
from flask import g, jsonify, request


UPLOAD_UNITS = 4  # integer half-points

def init(db):
    columns = {row[1] for row in db.execute('pragma table_info(upload_rewards)')}
    if columns and 'award_units' not in columns:
        # Rows already present were awarded five points. Keep their exact reversal amount.
        db.execute('alter table upload_rewards add column award_units integer not null default 10')
        db.execute('drop trigger if exists adjust_upload')
    db.executescript("""
    CREATE TABLE IF NOT EXISTS point_entries(
        id INTEGER PRIMARY KEY, uid INTEGER NOT NULL REFERENCES users(id),
        units INTEGER NOT NULL CHECK(typeof(units)='integer' AND units<>0),
        kind TEXT NOT NULL, detail TEXT NOT NULL, created INTEGER NOT NULL DEFAULT(unixepoch()));
    CREATE INDEX IF NOT EXISTS point_history ON point_entries(uid,id);
    CREATE TRIGGER IF NOT EXISTS point_revision AFTER INSERT ON point_entries BEGIN
        UPDATE revisions SET id=id+1;
    END;
    CREATE TABLE IF NOT EXISTS checkins(
        uid INTEGER NOT NULL REFERENCES users(id), day TEXT NOT NULL, PRIMARY KEY(uid,day));
    CREATE TABLE IF NOT EXISTS answer_rewards(
        uid INTEGER NOT NULL REFERENCES users(id),
        post INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
        reply INTEGER UNIQUE NOT NULL REFERENCES comments(id) ON DELETE CASCADE,
        PRIMARY KEY(uid,post));
    CREATE TRIGGER IF NOT EXISTS undo_answer BEFORE DELETE ON comments WHEN old.target='post' BEGIN
        INSERT INTO point_entries(uid,units,kind,detail)
        SELECT a.uid,-1,'answer_removed',p.title FROM answer_rewards a JOIN posts p ON p.id=a.post
        WHERE a.reply=old.id;
    END;
    CREATE TABLE IF NOT EXISTS upload_rewards(
        item INTEGER PRIMARY KEY REFERENCES items(id), uid INTEGER NOT NULL REFERENCES users(id),
        award_units INTEGER NOT NULL, CHECK (item>0));
    CREATE TRIGGER IF NOT EXISTS adjust_upload AFTER UPDATE OF status ON items
        WHEN (old.status='public')<>(new.status='public') BEGIN
        INSERT INTO point_entries(uid,units,kind,detail)
        SELECT uid,CASE WHEN new.status='public' THEN award_units ELSE -award_units END,
            CASE WHEN new.status='public' THEN 'restore' ELSE 'upload_removed' END,
            CASE WHEN new.status='public' THEN new.title ELSE old.title END
        FROM upload_rewards WHERE item=new.id;
    END;
    CREATE TABLE IF NOT EXISTS point_orders(
        oid INTEGER PRIMARY KEY REFERENCES orders(id), created INTEGER NOT NULL DEFAULT(unixepoch()),
        refunded INTEGER);
    CREATE TRIGGER IF NOT EXISTS adjust_sales AFTER UPDATE OF status ON items
        WHEN old.status<>new.status BEGIN
        INSERT INTO point_entries(uid,units,kind,detail)
        SELECT s.uid,CASE WHEN new.status='public' THEN 2 ELSE -2 END,
               CASE WHEN new.status='public' THEN 'sale_restore' ELSE 'sale_removed' END,
               old.title||' · '||o.ref
        FROM point_orders p JOIN orders o ON p.oid=o.id JOIN order_sellers s ON s.oid=o.id
        WHERE o.item=new.id AND p.refunded IS NULL AND (old.status='public' OR new.status='public');
        INSERT INTO point_entries(uid,units,kind,detail)
        SELECT o.buyer,o.amount*2,'refund',old.title||' · '||o.ref FROM point_orders p JOIN orders o ON p.oid=o.id
        WHERE o.item=new.id AND new.status='deleted' AND p.refunded IS NULL;
        UPDATE point_orders SET refunded=unixepoch() WHERE new.status='deleted' AND refunded IS NULL
            AND oid IN (SELECT id FROM orders WHERE item=new.id);
    END;
    CREATE TABLE IF NOT EXISTS catalog_fingerprints(
        item INTEGER PRIMARY KEY REFERENCES items(id), digest TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS same_material ON catalog_fingerprints(digest);
    CREATE TRIGGER IF NOT EXISTS remove_fingerprint AFTER UPDATE OF status ON items
        WHEN new.status='deleted' BEGIN
        DELETE FROM catalog_fingerprints WHERE item=new.id;
    END;
    """)


    seed_known(db.execute)


def today(one):
    return one("select date('now','+8 hours')")[0]


def balance(one, uid):
    return one('select coalesce(sum(units),0) from point_entries where uid=?',uid)[0]


def monday(day):
    value=date.fromisoformat(day)
    return (value-timedelta(days=value.weekday())).isoformat()


def summary(one):
    if not g.user or g.guest:
        return None
    day=today(one)
    muted=one('select 1 from metadata where k=? and v=?','points-invite:'+str(g.uid),monday(day))
    return dict(day=day,inviteWeek=monday(day),inviteMuted=bool(muted),balance=balance(one,g.uid)/2,
                checked=bool(one('select 1 from checkins where uid=? and day=?',g.uid,day)))


def hash_stream(stream):
    digest=hashlib.sha256()
    for chunk in iter(lambda:stream.read(1024*1024),b''):
        digest.update(chunk)
    return 'file:'+digest.hexdigest()


def fingerprint(link, path):
    if link:
        u=urlsplit(link)
        host=u.netloc.lower().removesuffix(':443')
        # Only drop tracking and access-code parameters, not identifiers of shared resources.
        query='&'.join(sorted(pair for pair in u.query.split('&') if pair and
            not pair.lower().startswith(('utm_','pwd=','password=','extraction_code='))))
        url=urlunsplit(('https',host,u.path.rstrip('/'),query,u.fragment if u.fragment.startswith('/') else ''))
        return 'link:'+hashlib.sha256(url.encode()).hexdigest()
    with path.open('rb') as stream:
        return hash_stream(stream)


def seed_known(execute):
    for row in execute("""select i.id,i.blob,i.link,i.source from items i
        left join catalog_fingerprints c on c.item=i.id
        where c.item is null and i.status not in ('private','deleted')""").fetchall():
        item,blob,link,source=row
        if link:
            digest=fingerprint(link,None)
        elif re.fullmatch('s3:library/[a-f0-9]{64}',blob or ''):
            digest='file:'+blob.split('/')[-1]
        elif re.fullmatch('import:[a-f0-9]{64}',source or '') and blob:
            digest='file:'+source[7:]
        else:
            continue
        execute("insert or ignore into catalog_fingerprints values(?,?)",(item,digest))


def missing(env,size=None):
    where="and (i.size=? or coalesce(i.size,0)=0)" if size is not None else ""
    return env['rows']("""select i.id,i.blob from items i left join catalog_fingerprints c on c.item=i.id
        where c.item is null and i.status not in ('private','deleted')
        and i.blob is not null and i.blob<>'' """+where+" order by i.id",*(() if size is None else (size,)))


def index_old(env,row):
    blob=row['blob']
    if blob.startswith('s3:'):
        client,name,key=env['object_store'](blob)
        obj=client.get_object(Bucket=name,Key=key)
        with closing(obj['Body']) as stream:
            digest=hash_stream(stream)
    else:
        digest=fingerprint(None,env['BLOBS']/blob)
    env['sql']("""insert or ignore into catalog_fingerprints
        select id,? from items where id=? and blob=? and status not in ('deleted','private')""",
        digest,row['id'],blob)
    return digest


def check_unique(env,digest,size=0,exclude=0):
    db,one,check=env['db'](),env['one'],env['check']
    if not db.in_transaction:
        db.execute('begin immediate')
    seed_known(db.execute)
    if digest.startswith('file:'):
        for row in missing(env,size):
            try:
                index_old(env,row)
            except Exception:
                check(False,'暂时无法核对同大小的历史文件，请稍后重试',503)
    check(not one('select 1 from catalog_fingerprints where digest=? and item<>?',digest,exclude),
          '站内已有相同文件或网盘链接，请勿重复发布。本次未增加积分。',409)


def reward_upload(sql,item,digest,title):
    sql('insert into catalog_fingerprints values(?,?)',item,digest)
    sql('insert into upload_rewards(item,uid,award_units) values(?,?,?)',item,g.uid,UPLOAD_UNITS)
    sql("insert into point_entries(uid,units,kind,detail) values(?,?,'upload',?)",g.uid,UPLOAD_UNITS,title)
    return UPLOAD_UNITS/2


def reward_answer(sql,post,reply,body):
    if not any(c.isalnum() for c in body):
        return 0
    added=sql("""insert or ignore into answer_rewards(uid,post,reply)
        select ?,id,? from posts where id=? and owner<>?""",g.uid,reply,post,g.uid)
    if not added.rowcount:
        return 0
    sql("""insert into point_entries(uid,units,kind,detail)
        select ?,1,'answer',title from posts where id=?""",g.uid,post)
    return 0.5


def install(app,env):
    sql,one,rows,check,field,number,done=(env[k] for k in
        ('sql','one','rows','check','field','number','done'))

    @app.post('/api/duplicates')
    def duplicate_report():
        check(g.admin)
        seed_known(env['db']().execute)
        env['db']().commit()
        failures=0
        for row in missing(env)[:5]:
            try:
                index_old(env,row)
                env['db']().commit()
            except Exception:
                env['db']().rollback()
                failures+=1
        groups=rows("""select group_concat(item) ids from catalog_fingerprints
            group by digest having count(*)>1""")
        return done(groups=[[int(v) for v in r['ids'].split(',')] for r in groups],
            indexed=one('select count(*) from catalog_fingerprints')[0],pending=len(missing(env)),failures=failures)

    @app.post('/api/mute-points-week')
    def mute_points_week():
        check(g.uid and not g.guest)
        sql('insert or replace into metadata values(?,?)','points-invite:'+str(g.uid),monday(today(one)))
        sql('update revisions set id=id+1')
        return done()

    @app.post('/api/checkin')
    def checkin():
        sql('begin immediate')
        day=today(one)
        added=sql('insert or ignore into checkins(uid,day) values(?,?)',g.uid,day).rowcount
        if added:
            sql("insert into point_entries(uid,units,kind,detail) values(?,1,'checkin',?)",g.uid,day)
        return done(reward=0.5 if added else 0,points=summary(one))

    @app.get('/api/points')
    def history():
        before=request.args.get('before','')
        check(not before or (before.isascii() and before.isdigit() and len(before)<=16),code=400)
        sql('begin')
        entries=rows("""select id,units/2.0 amount,kind,detail,created from point_entries
            where uid=? and id<? order by id desc limit 21""",g.uid,int(before or 10**17))
        return jsonify(points=summary(one),entries=entries[:20],more=len(entries)>20,uid=g.uid)

    @app.post('/api/redeem')
    def redeem():
        sql('begin immediate')
        item=env['item'](number())
        price=item['price']
        owner=item['owner']
        check(item['status']=='public' and price and owner and owner!=g.uid,'此资料当前不可兑换',409)
        check(one('select 1 from users where id=?',owner) and not env['seller_paused'](item),
              '上传者暂不可用',409)
        check(str(price)==field('price',6),'价格已变化，请刷新后重新确认',409)
        existing=env['order_for'](item['id'])
        ref=field('ref',10,False)
        if existing:
            check(existing['status']=='open' and existing['ref']==ref,
                  '订单已更新，请刷新查看，勿重复付款',409)
            check(one("""select 1 from orders o join order_sellers s on s.oid=o.id
                where o.id=? and o.amount=? and s.uid=?
                and not exists(select 1 from payment_proofs p where p.oid=o.id)""",
                existing['id'],price,owner),'已有微信付款记录，请先联系上传者核对',409)
            oid=existing['id']
        else:
            check(not ref,'订单已变动，请重新打开资料',409)
            oid=secrets.randbelow(9*10**14)+10**14
            ref=secrets.token_hex(5).upper()
            sql('insert into orders(id,item,buyer,amount,ref) values(?,?,?,?,?)',
                oid,item['id'],g.uid,price,ref)
        # The item price is in fen. One fen costs a whole point, or two ledger units.
        units=price*2
        check(balance(one,g.uid)>=units,'可用积分不足，请先赚取积分',409)
        label=env['display_title'](item)+' · '+ref
        sql("insert into point_entries(uid,units,kind,detail) values(?,?,'redeem',?)",g.uid,-units,label)
        sql("insert into point_entries(uid,units,kind,detail) values(?,?,'sale',?)",owner,2,label)
        sql('insert into point_orders(oid) values(?)',oid)
        check(sql("update orders set status='confirmed' where id=? and status='open'",oid).rowcount,
              '订单已变动，请刷新',409)
        return done(id=oid,ref=ref,spent=price,points=summary(one))
