"""Opt-in Web Push. Notifications contain a fixed event type, never user content."""
import base64
import json
import os
import re
import threading
import time
from urllib.parse import urlsplit

from flask import g, jsonify

try:
    import requests
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from py_vapid import Vapid
    from pywebpush import webpush, WebPushException
except ImportError:
    webpush = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS push_devices(
 id INTEGER PRIMARY KEY AUTOINCREMENT, session TEXT NOT NULL UNIQUE REFERENCES sessions(token) ON DELETE CASCADE,
 uid INTEGER NOT NULL REFERENCES users(id), endpoint TEXT UNIQUE NOT NULL, info TEXT NOT NULL,
 last_test INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS push_owner ON push_devices(uid);
CREATE TABLE IF NOT EXISTS push_queue(
 id INTEGER PRIMARY KEY, device INTEGER NOT NULL REFERENCES push_devices(id) ON DELETE CASCADE,
 kind TEXT NOT NULL, created INTEGER DEFAULT(unixepoch()), attempts INTEGER DEFAULT 0,
 due INTEGER DEFAULT(unixepoch()), UNIQUE(device,kind));
CREATE TRIGGER IF NOT EXISTS push_paid AFTER UPDATE OF status ON orders
 WHEN new.status<>old.status AND (new.status='paid' OR
 (old.status='open' AND new.status='confirmed' AND EXISTS(SELECT 1 FROM payment_proofs WHERE oid=new.id AND mode='auto')))
 BEGIN
 INSERT OR IGNORE INTO push_queue(device,kind)
 SELECT d.id,'receipts' FROM push_devices d JOIN order_sellers s ON s.uid=d.uid WHERE s.oid=new.id;
END;
CREATE TRIGGER IF NOT EXISTS push_confirm AFTER UPDATE OF status ON orders
 WHEN old.status='paid' AND new.status IN ('confirmed','open') BEGIN
 INSERT OR IGNORE INTO push_queue(device,kind) SELECT id,'orders' FROM push_devices WHERE uid=new.buyer;
END;
CREATE TRIGGER IF NOT EXISTS push_due AFTER INSERT ON followups BEGIN
 INSERT OR IGNORE INTO push_queue(device,kind) SELECT id,'orders' FROM push_devices
 WHERE uid=(SELECT buyer FROM orders WHERE id=new.oid);
END;
CREATE TRIGGER IF NOT EXISTS push_resubmit AFTER UPDATE OF state ON followups
 WHEN new.state='submitted' BEGIN
 INSERT OR IGNORE INTO push_queue(device,kind) SELECT id,'receipts' FROM push_devices
 WHERE uid=(SELECT uid FROM order_sellers WHERE oid=new.oid);
END;
CREATE TRIGGER IF NOT EXISTS push_answer AFTER INSERT ON comments WHEN new.target='post' BEGIN
 INSERT OR IGNORE INTO push_queue(device,kind) SELECT id,'community' FROM push_devices
 WHERE uid<>new.owner AND uid=(SELECT owner FROM posts WHERE id=new.tid);
END;
CREATE TRIGGER IF NOT EXISTS push_bulletin AFTER INSERT ON announcements BEGIN
 INSERT OR IGNORE INTO push_queue(device,kind) SELECT id,'board' FROM push_devices;
END;
CREATE TRIGGER IF NOT EXISTS push_feedback AFTER UPDATE OF reply ON support
 WHEN new.reply<>old.reply AND new.reply<>'' BEGIN
 INSERT OR IGNORE INTO push_queue(device,kind) SELECT id,'feedback' FROM push_devices WHERE uid=new.uid;
END;
"""

def parse_subscription(raw):
    item=json.loads(raw)
    endpoint=item['endpoint']
    # Only browser push gateways. Never follow a redirect to another destination.
    url=urlsplit(endpoint)
    if (len(endpoint)>2500 or not endpoint.isascii() or url.scheme!='https'
            or not re.fullmatch(r'(?:fcm\.googleapis\.com|(?:[a-z0-9-]+\.)*push\.apple\.com|'
                r'updates\.push\.services\.mozilla\.com|(?:[a-z0-9-]+\.)+notify\.windows\.com)',url.netloc)
            or not url.path.startswith('/') or len(url.path)<4 or url.fragment
            or re.search(r'[\s\\\x00-\x1f]',endpoint)):
        raise ValueError()
    keys={}
    for name,size in [('p256dh',65),('auth',16)]:
        data=item['keys'][name]
        if not re.fullmatch('[a-zA-Z0-9_-]{20,90}={0,2}',data):
            raise ValueError()
        decoded=base64.urlsafe_b64decode(data+'==')
        if len(decoded)!=size:
            raise ValueError()
        if name=='p256dh':
            ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(),decoded)
        keys[name]=data
    return {'endpoint':endpoint,'keys':keys}


def deliver(vapid,info,kind):
    class Gateway(requests.Session):
        def post(self,*args,**kwargs):
            kwargs['allow_redirects']=False
            return super().post(*args,**kwargs)
    try:
        with Gateway() as client:
            result=webpush(subscription_info=parse_subscription(info),data=json.dumps({'kind':kind}),
                vapid_private_key=vapid,requests_session=client,
                vapid_claims={'sub':os.getenv('PUSH_CONTACT','https://shanhe-geo-production.up.railway.app')},
                ttl=900,timeout=7)
            return result.status_code
    except WebPushException as exc:
        return getattr(exc.response,'status_code',0)
    except Exception:
        return 0


def install(app,env):
    db,sql,one,field,check,done=(env[k] for k in ('db','sql','one','field','check','done'))
    with app.app_context():
        db().executescript(SCHEMA)
    public=''
    vapid=None
    if webpush:
        vapid=Vapid.from_file(str(env['DATA']/'web-push.pem'))
        raw=vapid.public_key.public_bytes(serialization.Encoding.X962,serialization.PublicFormat.UncompressedPoint)
        public=base64.urlsafe_b64encode(raw).decode().rstrip('=')
    app.config['PUSH_PUBLIC']=public

    @app.get('/api/push')
    def push_status():
        enabled=one('select 1 from push_devices where session=? and uid=?',g.token,g.uid)
        return jsonify(publicKey=public,active=bool(enabled),uid=g.uid)

    @app.post('/api/push')
    def push_settings():
        action=field('action',12)
        sql('begin immediate')
        if action=='disable':
            sql("delete from push_devices where session=? and uid=?",g.token,g.uid)
            return done()
        check(public,'此环境尚未配置系统推送',503)
        check(one('select 1 from sessions where token=? and uid=? and expires>unixepoch()',g.token,g.uid))
        if action=='test':
            row=one('select id,info,last_test from push_devices where session=? and uid=?',g.token,g.uid)
            check(row,'请先在这台设备开启通知',409)
            check(row['last_test']<time.time()-15,'请稍后再测试',429)
            sql('update push_devices set last_test=unixepoch() where id=?',row['id'])
            db().commit()
            result=deliver(vapid,row['info'],'test')
            if result in (404,410):
                sql('delete from push_devices where id=?',row['id'])
                db().commit()
            check(200<=result<300,'推送服务暂未接受测试，请检查网络后重新开启通知',502)
            return done()
        check(action=='enable' and field('uid',15)==str(g.uid),code=400)
        try:
            sub=parse_subscription(field('subscription',4096))
        except (ValueError,KeyError,TypeError,AttributeError,RecursionError):
            check(False,'当前浏览器的推送服务暂不支持，请尝试其他系统浏览器',400)
        sql('delete from push_devices where endpoint=? or session=?',sub['endpoint'],g.token)
        sql('insert into push_devices(session,uid,endpoint,info) values(?,?,?,?)',
            g.token,g.uid,sub['endpoint'],json.dumps(sub))
        return done()

    # Single Railway worker. A committed outbox avoids sending on a rolled-back order.
    started=threading.Lock()
    wake=threading.Event()
    def dispatch():
        while True:
            wake.wait(30)
            wake.clear()
            try:
                with app.app_context():
                    sql("delete from push_devices where not exists(select 1 from sessions where token=push_devices.session and expires>unixepoch())")
                    sql('delete from push_queue where created<unixepoch()-900')
                    db().commit()
                    for _ in range(40):
                        row=one("""select q.id,q.kind,q.attempts,d.info,d.id device from push_queue q
                            join push_devices d on d.id=q.device join sessions s on s.token=d.session
                            join member_info m on m.uid=d.uid where s.uid=d.uid and s.expires>unixepoch()
                            and m.suspended=0 and q.due<=unixepoch() order by q.id limit 1""")
                        if not row:
                            break
                        status=deliver(vapid,row['info'],row['kind'])
                        if status in (404,410):
                            sql('delete from push_devices where id=?',row['device'])
                        elif (not status or status==429 or status>=500) and row['attempts']<3:
                            sql('update push_queue set attempts=attempts+1,due=unixepoch()+? where id=? and device=?',
                                30*2**row['attempts'],row['id'],row['device'])
                        else:
                            sql('delete from push_queue where id=? and device=?',row['id'],row['device'])
                        db().commit()
                    else:
                        wake.set()
            except Exception:
                app.logger.warning('Notification queue will retry')
    @app.after_request
    def notify(response):
        if public and not app.testing and env['request'].method=='POST' and response.status_code<300:
            if not started.locked() and not one('select 1 from push_queue limit 1'):
                return response
            if started.acquire(False):
                threading.Thread(target=dispatch,daemon=True,name='webpush').start()
            wake.set()
        return response
