import io,os,tempfile
from PIL import Image
os.environ['ATLAS_DATA']=tempfile.mkdtemp()
import app
a,b=app.app.test_client(),app.app.test_client()
def post(c,action,expected=200,**data):
    res=c.post('/api/'+action,data=data,headers={'X-Atlas':'1'})
    assert res.status_code==expected,(action,res.status_code,res.data)
    return res.get_json()
assert a.get('/api/operations').status_code==401
for i,c in enumerate([a,b]):
    post(c,'register',internal='yes',name='学生',student='STU123'+str(i),password='examplepw',alias='作者'+str(i))
with app.app.app_context():
    app.sql("update users set admin=1 where student='STU1230'")
    app.db().commit()
    app.init()
assert b.get('/api/operations').status_code==403
post(b,'operations',403,budget='5',spent='2')
post(a,'operations',400,budget='5',spent='-1')
post(a,'operations',budget='5',spent='0.12')
base=dict(title='地理',folder='教学资源/课程标准',rights='yes',materialYear='2025')
for url in ['https://pan.bnu.edu.cn/user/login','https://pan.bnu.edu.cn.example.org/s/file']:
    post(b,'upload',400,mode='campus',link=url,**base)
with app.app.app_context():
    day=app.one("select date('now','+8 hours','+3 days')")[0]
url='https://pan.bnu.edu.cn/s/test-file'
post(b,'upload',400,link=url,linkExpiry='2020-01-01',**base)
res=post(b,'upload',link=url,mode='campus',linkExpiry=day,code='sample-code',**base)
state=b.get('/api/state').get_json()
assert next(x for x in state['items'] if x['id']==res['id'])['linkExpiry']==day
def stats():
    r=a.get('/api/operations')
    assert r.status_code==200 and b'sample-code' not in r.data and b'test-file' not in r.data
    return r.get_json()
(app.DATA/'payment-images'/'private-image.jpg').write_bytes(b'x'*301)
(app.BLOBS/'book-photo').write_bytes(b'y'*104)
assert app.backups.refresh()
d=stats()
parts=d['volume']['parts']
assert parts['proofs']==301 and parts['books']==104 and parts['database']>0 and parts['copies']>0
assert 'private-image' not in str(d) and d['backupCount']==1
assert d['note']['spent']==.12 and d['campus']==1 and d['review']>=1
class Store:
    def upload_file(self,path,name,key):
        assert os.path.isfile(path) and name=='second' and len(key)==48
    def generate_presigned_url(self,method,Params,ExpiresIn):
        assert Params['Bucket']=='second' and len(Params['Key'])==48
        return 'https://example.org/test'
    def delete_object(self,Bucket,Key):
        assert Bucket=='second' and len(Key)==48
        self.deleted=True
store=Store()
app.bucket=lambda prefix='':store
os.environ.update(BUCKET='first',PRIMARY_TARGET_GB='1',EXTRA_ENDPOINT='https://example.org',
    EXTRA_BUCKET='second',EXTRA_ACCESS_KEY_ID='mock',EXTRA_SECRET_ACCESS_KEY='mock')
with app.app.app_context():
    app.sql("insert into items(title,folder,ext,size,blob) values('主桶','其他','PDF',1000000000,'s3:old')")
    app.db().commit()
    assert app.object_store('s3:old')[1:]==('first','old')
f=io.BytesIO()
Image.new('RGB',(8,8),'red').save(f,'PNG')
f.seek(0)
i=post(b,'upload',file=(f,'img.png'),**base)['id']
assert b.get('/file/'+str(i)).status_code==302
def count():
    return next(x for x in b.get('/api/state').get_json()['items'] if x['id']==i)['downloads']
assert count()==0
assert a.head('/file/'+str(i)).status_code==302 and count()==0
for n in (1,2):
    assert a.get('/file/'+str(i)).status_code==302 and count()==n
d=stats()
assert d['extra'] and d['pools']['extra']['count']==1
assert set(r['event'] for r in d['daily'])=={'link','upload','download'}
post(b,'delete',id=i,target='item',confirm='yes')
assert store.deleted and 'extra' not in stats()['pools']
print('PASS operations, permissions, campus expiry, traffic, simulated second bucket and cleanup')
