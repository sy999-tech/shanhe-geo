"""Private messaging and payment follow-up scenarios with isolated test accounts."""
import io
import os
import tempfile
from PIL import Image

assert not os.getenv('RAILWAY_PROJECT_ID') and not os.getenv('BUCKET')
root=tempfile.TemporaryDirectory()
os.environ['ATLAS_DATA']=root.name
import app,proofs

a,b,c,guest=[app.app.test_client() for _ in range(4)]
def post(client,endpoint,status=200,**fields):
    r=client.post('/api/'+endpoint,headers={'X-Atlas':'1'},data=fields)
    assert r.status_code==status,(endpoint,r.status_code,r.data)
    return r.json

def picture(color):
    f=io.BytesIO()
    Image.new('RGB',(180,240),color).save(f,'PNG')
    f.seek(0)
    return f,'demo.png'

for uid,user in enumerate((a,b,c),1):
    post(user,'register',student='TESTMAIL'+str(uid),name='隐藏姓名',alias='成员'+str(uid),
         password='testingSample',internal='yes')
post(guest,'guest')
assert guest.get('/api/inbox').status_code==403
assert guest.get('/api/profile/1').status_code==403
post(guest,'message',403,id=1,body='test')
post(a,'message',403,id=1,body='test')
post(a,'receipt',action='add',qr=picture('blue'),qrLabel='测试')
with app.app.app_context():
    app.sql('update users set admin=1 where id=3')
    for i in (1,2,3):
        app.sql("""insert into items(owner,title,folder,price,qr,status) values(1,?,'教学资源',100,'saved:1',?)""",
                '作品'+str(i),'private' if i==3 else 'public')
    app.db().commit()
    app.init()
user=b.get('/api/profile/1').json
assert len(user['items'])==2 and set(user['user'])=={'id','alias','admin','suspended'}
assert post(b,'find-member',alias='成员1')['users']==[{'alias':'成员1','id':1}]
assert not post(b,'find-member',alias='隐藏姓名')['users']
i,j=user['items']
o=post(b,'order',id=i)
params=dict(id=o['id'],body='请核对微信账单')
post(a,'request-payment',403,**params)
post(b,'paid',id=o['id'],ref=o['ref'])
mid=post(a,'message',id=2,body='你好',oid=o['id'])['id']
assert b.get('/api/sync').json['mail']['unread']==1
assert b.get('/api/thread/1').json['messages'][0]['oid'] is None
assert not b.get('/api/state').json['orders'][0]['followState']
assert not c.get('/api/inbox').json['threads'] and not c.get('/api/thread/1').json['messages']
post(c,'read-mail',404,id=mid)
post(b,'read-mail',id=mid)
assert not b.get('/api/sync').json['mail']['unread']
for user in (c,b):
    post(user,'request-payment',403,**params)
post(a,'request-payment',**params)
post(a,'request-payment',409,**params)
post(a,'reject',409,id=o['id'])
post(c,'withdraw-payment',403,id=o['id'])
post(b,'logout')
post(b,'login',student='TESTMAIL2',password='testingSample')
row=b.get('/api/state').json['orders'][0]
assert row['followState']=='due' and row['followNote']==params['body']
assert b.get('/api/thread/1').json['messages'][-1]['oid']==o['id']
assert not c.get('/api/state').json['orders']
proofs.recognize=lambda image:''
def upload(client,follow,status):
    return post(client,'proof',status,id=o['id'],ref=o['ref'],follow=follow,proof=picture('green'))
upload(c,row['followId'],409)
upload(b,row['followId']+1,409)
upload(b,row['followId'],200)
proofs.ocr_pool.submit(lambda:None).result(timeout=5)
upload(b,row['followId'],409)
assert a.get('/api/payment-alerts').json['pending']==[o['id']]
assert b.get('/api/item/'+str(i)).json['access']
url='/api/proof/'+str(o['id'])+'/extra/'+str(row['followId'])
assert a.get(url).status_code==b.get(url).status_code==200 and c.get(url).status_code==404
post(a,'verify-proof',id=o['id'])
assert b.get('/api/item/'+str(i)).json['access']
assert not b.get('/api/state').json['orders'][0]['followState']
post(a,'request-payment',403,**params)
other=post(b,'order',id=j)
post(b,'paid',id=other['id'],ref=other['ref'])
post(a,'request-payment',id=other['id'],body='请核对')
post(a,'withdraw-payment',id=other['id'])
assert not any(o['followState'] for o in b.get('/api/state').json['orders'])
post(a,'request-payment',429,id=other['id'],body='请核对')
print('PASS private messages, profiles, reminders, re-login, proof isolation, re-upload, seller confirmation, cancellation')
