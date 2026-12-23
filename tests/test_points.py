"""Isolated accounts and artificial files. No production storage or accounts."""
import hashlib, io, os, tempfile
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

assert not os.getenv('RAILWAY_PROJECT_ID') and not os.getenv('BUCKET')
temp=tempfile.TemporaryDirectory()
os.environ['ATLAS_DATA']=temp.name
import app

seller,buyer,other,guest,second=[app.app.test_client() for _ in range(5)]
def post(client,url,status=200,**params):
    r=client.post('/api/'+url,headers={'X-Atlas':'1'},data=params)
    assert r.status_code==status,(url,r.status_code,r.json)
    return r.json

def balance(c):
    return c.get('/api/points').json['points']['balance']

def upload(c,url,status=200,**extra):
    return post(c,'upload',status,title='资料',folder='教学资源/课程标准',rights='yes',
                materialYear='2025',link=url,**extra)

def img(color):
    f=io.BytesIO()
    Image.new('RGB',(130,145),color).save(f,'PNG')
    f.seek(0)
    return f,'test.png'

for i,c in enumerate([seller,buyer,other]):
    post(c,'register',name='测试用户',student='WALLET'+str(i),password='samplePWD',internal='yes')
post(second,'login',student='WALLET1',password='samplePWD')
post(guest,'guest')
assert guest.get('/api/points').status_code==403
assert guest.get('/api/state').json['points'] is None
post(guest,'mute-points-week',403)
from unittest.mock import patch
with patch.object(app.points,'today',return_value='2027-01-03'):
    post(buyer,'mute-points-week')
    state=second.get('/api/state').json
    assert state['points']['inviteMuted'] and state['points']['inviteWeek']=='2026-12-28'
    assert not state['muted'] and not seller.get('/api/state').json['points']['inviteMuted']
with patch.object(app.points,'today',return_value='2027-01-04'):
    assert not buyer.get('/api/state').json['points']['inviteMuted']
post(guest,'checkin',403)
post(guest,'redeem',403)
post(buyer,'duplicates',403)
with ThreadPoolExecutor(2) as pool:
    rewards=list(pool.map(lambda c:post(c,'checkin')['reward'],[buyer,second]))
assert sum(rewards)==.5 and balance(buyer)==.5
question=post(seller,'post',title='课程资料',body='请问如何学习本课程？')['id']
params=dict(target='post',id=question,body='可以参考课堂笔记。')
assert not post(seller,'comment',**params)['reward']
assert not post(buyer,'comment',**dict(params,body='...'))['reward']
cid=post(buyer,'comment',**params)['id']
assert not post(buyer,'comment',**params)['reward']
assert balance(buyer)==1
post(buyer,'delete',target='comment',id=cid)
assert balance(buyer)==.5
assert post(buyer,'comment',**params)['reward']==.5
post(seller,'delete',target='post',id=question)
assert balance(buyer)==1
url='https://example.org/resource'
item=upload(seller,url,price='1.25',qr=img('red'))['id']
assert balance(seller)==2
upload(buyer,url+'/?utm_source=test',409)
assert balance(buyer)==1
post(buyer,'redeem',409,id=item,price=125)
post(seller,'redeem',409,id=item,price=125)
assert not buyer.get('/api/state').json['orders']
for n in range(63):
    sample=upload(buyer,url+str(n))['id']
assert balance(buyer)==127
post(buyer,'edit',409,folder='教学资源/课程标准',materialYear='2025',title='另一标题',id=sample,link=url)
post(buyer,'redeem',409,id=item,price=10)
def redeem(c):
    return c.post('/api/redeem',data=dict(id=item,price=125),headers={'X-Atlas':'1'}).status_code
with ThreadPoolExecutor(2) as pool:
    assert sorted(pool.map(redeem,[buyer,second]))==[200,409]
assert balance(buyer)==2 and balance(seller)==3
assert buyer.get('/api/item/'+str(item)).json['access']
assert buyer.get('/qr/'+str(item)).status_code==403
order=buyer.get('/api/state').json['orders'][0]
assert order['pointPaid'] and not seller.get('/api/payment-alerts').json['pending']
post(seller,'request-payment',403,id=order['id'],body='核对')
post(buyer,'paid',403,id=order['id'])
post(seller,'visibility',id=item)
assert balance(seller)==0 and buyer.get('/api/item/'+str(item)).json['access']
post(seller,'visibility',id=item)
assert balance(seller)==3
post(seller,'delete',target='item',id=item,confirm='yes')
assert balance(seller)==0 and balance(buyer)==127
assert buyer.get('/api/state').json['orders'][0]['pointRefunded']
post(buyer,'delete',target='item',id=sample,confirm='yes')
assert balance(buyer)==125
one=upload(seller,'',file=img('green'))['id']
stream,_=img('green')
upload(other,'',409,file=(stream,'changed-name.png'))
assert balance(other)==0
upload(other,'',file=img('blue'))
assert balance(other)==2
post(seller,'delete',target='item',id=one,confirm='yes')
assert balance(seller)==0
upload(other,'',file=img('green'))
assert balance(other)==4
with app.app.app_context():
    app.sql('update users set admin=1 where id=1')
    data=img('pink')[0].read()
    key='s3:library/'+hashlib.sha256(data).hexdigest()
    for n in range(2):
        app.sql("insert into items(title,folder,blob,size) values('存量','教学资源',?,?)",key,len(data))
    app.db().commit()
    app.init()
upload(other,'',409,file=img('pink'))
assert len(post(seller,'duplicates')['groups'])==1
assert balance(other)==4
for n in range(3):
    assert upload(other,'https://example.net/more'+str(n))['reward']==2
assert balance(other)==10
paid=upload(seller,'https://example.net/wx',price='0.10',qr=img('red'))['id']
o=post(other,'order',id=paid)
post(other,'paid',id=o['id'],ref=o['ref'])
post(other,'redeem',409,id=paid,price=10,ref=o['ref'])
assert balance(other)==10
post(seller,'confirm',id=o['id'])
assert balance(seller)==2 and balance(other)==10
assert buyer.get('/api/points').json['more']
print('PASS half points, concurrent check-in & redemption, seller +1, historical and cross-account duplicates, reversal, refund and WeChat separation')

formatted='⟦SH1⟧[[3,"重点提醒"],[0,"，请阅读。"]]'
post(seller,'announcement',action='add',title='测试',body=formatted)
assert buyer.get('/api/state').json['announcements'][0]['body']==formatted
assert '重点提醒' in buyer.get('/api/state').json['settings']['notice']
post(other,'post',400,title='测试',body='⟦SH1⟧[[4,"无效格式"]]')
post(other,'post',400,title='测试',body='⟦SH1⟧[[1," "]]')
post(other,'post',400,title='测试',body='⟦SH1⟧[[1,"'+'字'*1601+'"]]')
print('PASS formatted announcements, text length and style checks')
