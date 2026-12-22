"""Synthetic receipt fields, never live data."""
import io
import os
import tempfile
import time
from datetime import datetime
from PIL import Image

assert not os.getenv('RAILWAY_PROJECT_ID') and not os.getenv('BUCKET')
temp = tempfile.TemporaryDirectory()
os.environ['ATLAS_DATA'] = temp.name
import app
import proofs

now = int(time.time())
serial = '1234567'*4
stamp = datetime.fromtimestamp(now,proofs.CST).strftime('%Y年%m月%d日 %H:%M:%S')
fields = f'当前状态 支付成功\n-1.00\n收款方 青山\n支付时间 {stamp}\n交易单号 {serial}'
def failure(text,created=now):
    return proofs.parse(text,'青山',100,created,now,'ABCDEF1234')[-1]

assert not failure(fields)
assert not failure(fields.replace('收款方 ','扫二维码付款-给').replace('-1.00','￥1.00'))
for wrong in (fields.replace('青山','青山湖'),fields.replace('-1.00','11.00'),
              fields.replace('交易单号','商户单号'),fields.replace(stamp,'无'),
              fields.replace('支付成功','支付失败'),fields+'\n已退款',fields+'\n¥2.00',
              fields+'\n付款备注 ABCDEF1235',fields.replace(serial,serial[:8])):
    assert failure(wrong)
assert failure(fields,now+3600)
assert proofs.parse(fields,'青山',100,now,now+86402,'ABCDEF1234')[-1]

seller,buyer,other,guest=[app.app.test_client() for _ in range(4)]
def post(c,path,status=200,**params):
    res=c.post('/api/'+path,headers={'X-Atlas':'1'},data=params)
    assert res.status_code==status,(path,res.data)
    return res.json
def sample(color):
    f=io.BytesIO()
    Image.new('RGB',(300,320),color).save(f,'PNG')
    f.seek(0)
    return f,'test.png'
def submit(c,o,color,status=200):
    return post(c,'proof',status,id=o['id'],ref=o['ref'],proof=sample(color))

post(guest,'guest')
for i,c in enumerate([seller,buyer,other]):
    post(c,'register',name='测试',student='PROOF'+str(i),internal='yes',password='testPassword')
post(buyer,'nickname',400,alias='PROOF1')
post(buyer,'nickname',alias='远山')
post(seller,'receipt',action='add',qr=sample('white'),qrLabel='测试码')
rid=seller.get('/api/proof-settings').json['codes'][0]['id']
post(other,'proof-settings',403,id=rid,payee='青山')
post(seller,'proof-settings',id=rid,payee='青山')
with app.app.app_context():
    item=app.sql("""insert into items(title,owner,price,folder,ext,link,qr)
        values('资料',1,100,'教学资源/课程标准','网盘','https://example.org',?)""",'saved:'+str(rid)).lastrowid
    app.db().commit()
def detail(c):return c.get('/api/item/'+str(item)).json
o=post(buyer,'order',id=item)
o2=post(other,'order',id=item)
assert detail(buyer)['proofEnabled'] and not detail(buyer)['access']
proofs.recognize=lambda img:fields
submit(other,o,'red',409)
post(buyer,'proof',400,id=o['id'],ref=o['ref'],proof=(io.BytesIO(b'not an image'),'a.jpg'))
assert submit(buyer,o,'red')['mode']=='auto'
assert detail(buyer)['access']
submit(buyer,o,'red',409)
submit(other,o2,'blue',409)
proofs.recognize=lambda img:fields.replace(serial,'3'*28)
submit(other,o2,'red',409)
assert not detail(other)['access']
url='/api/proof/'+str(o['id'])
for c in (seller,buyer):
    assert c.get(url).json['suffix']==serial[-6:]
    assert c.get(url+'/image').mimetype=='image/jpeg'
    assert c.get(url+'/image').headers['Cache-Control']=='private, no-store'
    assert b'image_key' not in c.get(url).data
    state=c.get('/api/state').json
    assert state['orders'][0]['buyerName']=='远山' and 'payee' not in state['orders'][0]
for c in (other,guest):
    assert c.get(url).status_code in (403,404)
    assert c.get(url+'/image').status_code in (403,404)
post(buyer,'verify-proof',403,id=o['id'])
post(seller,'verify-proof',id=o['id'])
assert seller.get(url).json['mode']=='verified'
with app.app.app_context():
    app.sql('update payment_proofs set created=created-?',proofs.TTL+10)
    app.db().commit()
    app.init()
assert not seller.get(url).json['hasImage']
assert buyer.get(url+'/image').status_code==404
proofs.recognize=lambda img:fields.replace(serial,'3'*28).replace('1.00','0.10')
assert submit(other,o2,'blue')['mode']=='review'
assert not detail(other)['access']
post(seller,'reject',id=o2['id'])
submit(other,o2,'blue',409)
post(seller,'proof-settings',id=rid,payee='')
assert not detail(other)['proofEnabled']
proofs.recognize=lambda img:fields.replace(serial,'4'*28)
assert submit(other,o2,'green')['mode']=='review'
assert not detail(other)['access']
post(seller,'confirm',id=o2['id'])
assert detail(other)['access']
print('PASS receipt fields, pricing, access, privacy, duplicate checks, retention, verification, manual fallback, nickname')
