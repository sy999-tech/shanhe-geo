"""Private classifieds, handoff, closing races and review ownership."""
import io, tempfile, os
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
assert not os.getenv('RAILWAY_PROJECT_ID')
tmp = tempfile.TemporaryDirectory()
os.environ['ATLAS_DATA']=tmp.name
import app
app.app.testing=True
seller,buyer,other,guest=[app.app.test_client() for _ in range(4)]

def post(c,path,status=200,**data):
    r=c.post('/api/'+path,data=data,headers={'X-Atlas':'1'})
    assert r.status_code==status,(path,r.status_code,r.data[:180])
    return r.json

def get(c,path):
    r=c.get('/api/'+path)
    assert r.status_code==200,(path,r.data[:120])
    return r.json

for j,c in enumerate([seller,buyer,other]):
    post(c,'register',name='测试',student='BOOK'+str(j),internal='yes',alias='读者',password='samplepw')
post(guest,'guest')
assert guest.get('/api/books').status_code==403
uid=get(buyer,'state')['user']['id']
data=dict(title='地理学',details='九成新',price='22.50',method='配送',contactType='微信',address='北门测试点',wechat='test_wechat8')
def picture():
    f=io.BytesIO()
    Image.new('RGB',(200,400),'green').save(f,'PNG')
    f.seek(0)
    return f,'test.png'
for change in [dict(address=''),dict(wechat=''),dict(contactType=''),dict(contactType='电话'),dict(contactType='QQ'),dict(price='-1'),dict(method='其他'),dict(photos=(io.BytesIO(b'no'),'bad.jpg'))]:
    post(seller,'books',400,**{**data,'photos':picture(),**change})
i=post(seller,'books',photos=[picture(),picture()],**data)['id']
path='books/'+str(i)
assert get(buyer,'books')['books'][0]['price']==2250
assert buyer.get('/api/'+path+'/photo/1').mimetype=='image/jpeg'
assert 'wechat' not in get(buyer,path) and 'address' not in get(buyer,path)
post(seller,path+'/interest',403)
post(other,path+'/sold',403)
with ThreadPoolExecutor(2) as pool:
    jobs=[pool.submit(post,c,path+'/interest') for c in [buyer,other]]
    for j in jobs:j.result()
post(buyer,path+'/interest',409)
assert get(buyer,path)['wechat']==data['wechat']
with app.app.app_context():
    msg=app.one('select body from letters where recipient=?',uid)[0]
    assert all(t in msg for t in ['test_wechat8','配送','北门测试点','本站不提供交易服务'])
post(buyer,path+'/destination',400,destination='')
post(buyer,path+'/destination',destination='东门测试点')
assert '东门测试点' not in str(get(other,path))
assert '东门测试点' in str(get(seller,path))
post(buyer,path+'/receive')
assert get(other,'books')['books']
post(seller,path+'/sold')
with app.app.app_context():
    assert app.one("select count(*) from letters where body like '%已售出并下架%'")[0]==2
assert not get(buyer,'books')['books'] and not get(other,'books')['books']
assert buyer.get('/api/'+path+'/photo/0').status_code==404
post(seller,path+'/sold',409)
assert get(buyer,'state')['bookPending']==0
post(seller,path+'/assign',400,id=9999)
post(seller,path+'/assign',id=uid)
assert get(buyer,'state')['bookPending']==1 and get(other,'state')['bookPending']==0
post(other,path+'/review',404,stars=5)
post(buyer,path+'/review',400,stars=6)
new=post(seller,path+'/relist')['id']
post(seller,path+'/relist',409)
post(buyer,path+'/review',stars=5,review='书况很好')
post(buyer,path+'/review',403,stars=5)
assert get(buyer,'state')['bookPending']==0
path='books/'+str(new)
assert get(other,path)['ratings'][0]['stars']==5 and 'address' not in get(buyer,path)
post(seller,path+'/sold')
path='books/'+str(post(seller,path+'/relist')['id'])
post(seller,path+'/remove')
assert not get(other,'books')['books']
with app.app.app_context():
    assert not app.one('select 1 from orders')
    assert not list(app.BLOBS.glob('book-*'))
print('PASS book contacts, automatic messages, private addresses, sold, relisting, ratings')

wish=dict(title='人文地理学',method='求购',contactType='微信',price='18.50',wechat='reader_wx')
for key in ('title','price','wechat'):
    post(buyer,'books',400,**{**wish,key:''})
i=post(buyer,'books',**wish)['id']
path='books/'+str(i)
assert 'reader_wx' not in str(get(seller,'books'))
assert 'wechat' not in get(seller,path)
assert guest.get('/api/'+path).status_code==403
post(buyer,path+'/offer',403)
post(seller,path+'/found',403)
post(seller,path+'/interest',400)
post(buyer,path+'/sold',400)
post(seller,path+'/offer')
post(seller,path+'/offer',409)
assert get(seller,path)['wechat']=='reader_wx'
assert 'wechat' not in get(other,path)
assert get(buyer,path)['contacts'][0]['uid']==get(seller,'state')['user']['id']
with app.app.app_context():
    assert 'reader_wx' in app.one('select body from letters order by id desc limit 1')[0]
post(buyer,path+'/found')
assert get(buyer,path)['status']=='已求到'
assert not get(other,'books')['books']
post(other,path+'/offer',404)
assert get(buyer,'state')['bookPending']==0
print('PASS want ads, private WeChat handoff and closing')

with app.app.app_context():
    old='⟦SH1⟧[[3,"保留格式"],[0,"　原文。"]]'
    title='山河集 App 上线，积分可兑换资料'
    app.sql("delete from metadata where k='bulletin-book-contacts'")
    app.sql('insert or replace into announcements(id,title,body,version,created) values(1,?,?,4,123)',title,old)
    app.db().commit()
    app.init()
    app.init()
    a=app.one('select * from announcements where id=1')
    assert a['title']==title and a['created']==123 and a['version']==5
    assert '微信、QQ 或电话' in a['body'] and a['body'].startswith(old[:-1]+',') and app.plain_text(a['body']).count('求购二手书')==1
print('PASS bulletin preserves formatting and is appended exactly once')

for kind,number in [('电话','13800000000'),('QQ','12345678')]:
    for info,action in [(wish,'offer'),(data,'interest')]:
        form={**info,'contactType':kind,'wechat':number}
        if action=='interest':
            form['photos']=picture()
        i=post(buyer,'books',**form)['id']
        path='books/'+str(i)
        post(seller,path+'/'+action)
        detail=get(seller,path)
        assert detail['contactType']==kind and detail['wechat']==number
        with app.app.app_context():
            message=app.one('select body from letters order by id desc limit 1')[0]
            assert number in message and kind in message and '微信' not in message
        if action=='interest':
            post(buyer,path+'/sold')
            path='books/'+str(post(buyer,path+'/relist')['id'])
            assert get(buyer,path)['contactType']==kind
        post(buyer,path+'/remove')
print('PASS QQ and phone for sellers, wanted books, messages and relisting')
