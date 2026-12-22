"""Exercise the public HTTP interface using disposable users and generated documents."""
import base64, io, json, os, tempfile
from pathlib import Path
from PIL import Image
test_data=tempfile.TemporaryDirectory()
os.environ['ATLAS_DATA']=test_data.name
assert not os.getenv('RAILWAY_PROJECT_ID') and not os.getenv('BUCKET')
import app
a,b,g=[app.app.test_client() for _ in range(3)]
def post(c,path,expected=200,**data):
    r=c.post('/api/'+path,data=data,headers={'X-Atlas':'1'})
    assert r.status_code==expected,(path,r.status_code,r.data[:250])
    return r.get_json()
def state(c):return c.get('/api/state').get_json()
def detail(c,i):return c.get('/api/item/'+str(i)).get_json()
def sample(fmt='PNG',count=1):
    frames=[Image.new('RGB',(100,130),color) for color in ['red','green','blue']]
    s=io.BytesIO()
    frames[0].save(s,format=fmt,**(dict(save_all=True,append_images=frames[1:count]) if count>1 else {}))
    s.seek(0)
    return s,'sample.'+fmt.lower()
for i,c in enumerate([a,b]):
    post(c,'register',internal='yes',student='TEST10'+str(i),alias='测试'+str(i),name='测试',password='testingSample')
post(g,'guest')
with app.app.app_context():
    app.sql("update users set admin=1 where student='TEST100'")
    folder=app.one("select path from folders where path like '%/期末资料'")[0]
    lib=app.sql("insert into items(title,folder,ext,source,link) values('库内',?,'网盘','import:test','https://example.org')",folder).lastrowid
    app.db().commit()
def upload(c,f):
    return post(c,'upload',title='测试文档',folder=folder,rights='yes',materialYear='2025',file=f)['id']
def preview(i,n):
    url='/preview/'+str(i)
    r=b.get(url)
    assert r.status_code==200 and r.is_json and 'no-store' in r.cache_control.to_header(),(r.status_code,r.data[:200])
    pages=r.get_json()['pages']
    assert len(pages)==n and all(base64.b64decode(p).startswith(b'\xff\xd8') for p in pages)
    assert g.get(url).status_code==403 and b.get(url+'?page=3').status_code==400
    print('PASS preview',i,n)
for fmt,count in [('GIF',3),('TIFF',3),('PNG',1),('PDF',3)]:
    i=upload(a,sample(fmt,count))
    preview(i,min(2,count))
if os.getenv('WORD_TEST_DIR'):
    for ext in ['doc','docx']:
        path=Path(os.environ['WORD_TEST_DIR'])/('input.'+ext)
        preview(upload(a,(io.BytesIO(path.read_bytes()),path.name)),2)
other=upload(b,sample('JPEG'))
def entries():return {x['id']:x for x in a.get('/api/bulk-pricing').get_json()['items']}
def select(*ids):
    e=entries()
    return json.dumps({str(k):e[k]['version'] for k in ids})
assert b.get('/api/bulk-pricing').status_code==403
post(b,'bulk-pricing',403)
assert entries()[other]['reason']
def apply(selection,expected=200,**fields):
    return post(a,'bulk-pricing',expected,selection=selection,charge='paid',saleRights='yes',**fields)
orig=select(lib,i)
apply(select(lib,other),409,price='2.50',qr=sample())
for value in ['0.09','200.01','1.001','0']:
    apply(orig,400,price=value,qr=sample())
assert not state(a)['receipts']
assert apply(orig,price='2.50',qr=sample(),qrLabel='A')['changed']==2
receipt=state(a)['receipts'][0]
saved=receipt['value']
assert len(state(a)['receipts'])==1 and not state(b)['receipts']
assert b.get(receipt['url']).status_code==403 and a.get(receipt['url']).status_code==200
assert all(x['price']==250 for x in state(b)['items'] if x['id'] in [lib,i])
apply(orig,409,price='3',qrChoice=saved)
assert b.get('/preview/'+str(i)).status_code==403 and not detail(b,lib)['link']
def edit(c,k,p,expected=200,**kw):
    post(c,'edit',expected,id=k,title='测试文档',folder=folder,price=p,charge='paid' if p else 'free',saleRights='yes',**kw)
edit(b,other,'1',403,qrChoice=saved)
edit(a,other,'1',403,qrChoice=saved)
old=post(b,'order',id=i,price=250)
edit(a,i,'0.10',qrChoice=saved)
post(b,'paid',409,id=old['id'],ref=old['ref'])
new=post(b,'order',id=i,price=10)
assert b.get('/qr/'+str(i)+'?ref='+new['ref']).data==a.get(receipt['url']).data
before=select(lib,i)
post(b,'paid',id=new['id'],ref=new['ref'])
assert entries()[i]['reason']
apply(before,409,price='200',qrChoice=saved)
assert entries()[lib]['price']==250
edit(a,i,0,409)
post(a,'confirm',id=new['id'])
apply(select(lib,i),price='200',qrChoice=saved)
preview(i,2)
post(a,'bulk-pricing',charge='free',selection=select(lib,i))
assert detail(b,lib)['link']
edit(a,i,'1',qrChoice=saved)
post(a,'receipt',action='remove',id=saved.split(':')[1])
assert not state(a)['receipts'] and a.get('/qr/'+str(i)).status_code==200
post(a,'tip',qr=sample())
apply(select(lib,i),price='2',qrChoice='tip')
post(a,'tip',clear='yes')
assert a.get('/qr/'+str(i)).status_code==200
print('PASS price switches, bulk atomicity, receipts, pending and confirmed orders')
