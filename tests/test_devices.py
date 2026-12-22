"""Simulate the notification gateway locally, with disposable accounts only."""
import os, tempfile, json, base64, sqlite3
from unittest.mock import patch
assert not os.getenv('RAILWAY_PROJECT_ID') and not os.getenv('BUCKET')
tmp=tempfile.TemporaryDirectory()
os.environ['ATLAS_DATA']=tmp.name
import app, push, requests, points
from py_vapid import Vapid
from cryptography.hazmat.primitives import serialization
app.app.testing=True
a,b,guest=[app.app.test_client() for _ in range(3)]

def post(c,path,status=200,**params):
    r=c.post('/api/'+path,data=params,headers={'X-Atlas':'1'})
    assert r.status_code==status,(path,r.status_code,r.json)
    return r.json

for i,c in enumerate((a,b)):
    post(c,'register',name='测试',student='DEVICE'+str(i),internal='yes',password='testingSample')
post(guest,'guest')
assert guest.get('/api/push').status_code==403
assert a.get('/health').json['push']
assert a.get('/api/push').json['publicKey']
def b64(data):return base64.urlsafe_b64encode(data).decode().rstrip('=')
client=Vapid()
client.generate_keys()
key=client.public_key.public_bytes(serialization.Encoding.X962,serialization.PublicFormat.UncompressedPoint)
sub=dict(endpoint='https://web.push.apple.com/test-only',keys={'p256dh':b64(key),'auth':b64(os.urandom(16))})
post(a,'push',action='enable',uid=1,subscription=json.dumps(sub))
assert a.get('/api/push').json['active'] and not b.get('/api/push').json['active']
post(b,'push',409,action='test')
response=requests.Response()
response.status_code=201
response._content=b''
with patch.object(requests.Session,'post',return_value=response) as sent:
    post(a,'push',action='test')
    sent.assert_called_once()
    assert not sent.call_args.kwargs['allow_redirects']
    assert sent.call_args.kwargs['data']
    post(a,'push',429,action='test')

def queue():
    with app.app.app_context():
        return [x[0] for x in app.sql('select kind from push_queue order by id')]
post(b,'message',id=1,body='普通私信')
assert queue()==[]
question=post(a,'post',title='资料问题',body='请问')['id']
post(b,'comment',target='post',id=question,body='回复')
assert queue()==['community']
with app.app.app_context():
    item=app.sql("insert into items(owner,title,folder,price) values(1,'样本','教学资源',100)").lastrowid
    app.db().commit()
order=post(b,'order',id=item)
post(b,'paid',id=order['id'],ref=order['ref'])
assert queue()==['community','receipts']
post(a,'push',action='disable')
assert not queue()
post(a,'push',action='enable',uid=1,subscription=json.dumps(sub))
post(a,'logout')
with app.app.app_context():
    assert not app.one('select 1 from push_devices')
# Verify a real upgrade from the previous schema without an opening-balance adjustment.
conn=sqlite3.connect(':memory:')
conn.executescript("""
create table upload_rewards(item integer primary key,uid integer);
create table items(id integer primary key,status text,title text,link text,blob text,source text);
create table comments(id integer primary key,target text);
create table users(id integer primary key);
create table orders(id integer primary key,item integer,buyer integer,amount integer,ref text);
create table order_sellers(oid integer primary key,uid integer);
create table revisions(id integer);
insert into items values(1,'public','旧作品',null,null,null);
insert into upload_rewards values(1,1);
create trigger adjust_upload after update of status on items begin select 1; end;
""")
points.init(conn)
points.init(conn)
conn.execute("update items set status='hidden'")
conn.execute("update items set status='public'")
assert list(conn.execute('select units from point_entries order by id'))==[(-10,),(10,)]
print('PASS push encoding, mocked gateway, session expiry, opt-out, quiet DMs, order and reply events, old award migration')
