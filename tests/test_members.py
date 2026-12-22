"""Run against temporary accounts only, with no production credentials."""
import os,tempfile
data=tempfile.TemporaryDirectory()
os.environ['ATLAS_DATA']=data.name
assert not os.getenv('RAILWAY_PROJECT_ID') and not os.getenv('BUCKET')
import app
def post(c,path,expected=200,**data):
    res=c.post('/api/'+path,headers={'X-Atlas':'1'},data=data)
    assert res.status_code==expected,(path,res.status_code,res.data[:200])
    return res.get_json()
def state(c):return c.get('/api/state').get_json()
admin,normal,other,guest,anon,second=[app.app.test_client() for _ in range(6)]
with app.app.app_context():
    app.sql('drop trigger member_join')
    app.sql('drop table member_info')
    app.sql("insert into users(student,alias,name) values('STU-OLD','旧昵称','旧账号')")
    app.db().commit()
    app.init()
    app.init()
    assert app.one("select joined from member_info where uid=1")[0] is None
for i,c in enumerate((admin,normal,other)):
    post(c,'register',student='TEST20260'+str(i),alias='昵称'+str(i),name='测试'+str(i),password='testingSample',internal='yes')
post(guest,'guest')
with app.app.app_context():
    app.sql('update users set admin=1 where id=2')
    app.db().commit()
for c,code in [(normal,403),(guest,403),(anon,401)]:
    for route in ('members','member','member-action'):post(c,route,code,id=3)
    assert 'TEST202601' not in str(state(c))
r=post(admin,'members')
assert r['summary']==dict(total=4,members=3,today=3,week=3,authors=0,suspended=0),r
assert 'TEST202601' not in str(r) and '测试1' not in str(r) and 'password' not in str(r)
for q in ('TEST202601','测试1','昵称1'):
    result=post(admin,'members',q=q)
    assert result['count']==1 and result['users'][0]['id']==3
u=post(admin,'member',id=3)['user']
assert u['student']=='TEST202601' and 'password' not in u
assert not post(admin,'members',q='%')['count']
post(admin,'members',400,sort='invalid')
post(admin,'member-action',403,id=2,action='suspend',reason='test',version=0)
post(admin,'member-action',400,id=3,action='suspend',reason='',version=0)
post(admin,'member-action',400,id=3,action='delete',reason='test',version=0)
creds=dict(student='TEST202601',password='testingSample')
post(second,'login',**creds)
post(admin,'member-action',id=3,action='logout',reason='设备丢失',version=0)
assert not state(second)['user'] and not state(normal)['user']
post(normal,'login',**creds)
post(second,'login',**creds)
from PIL import Image
import io
f=io.BytesIO()
Image.new('RGB',(20,20),'blue').save(f,format='PNG')
f.seek(0)
i=post(normal,'upload',rights='yes',materialYear='2025',folder='教学资源/课程标准',link='https://example.org',title='资料',price='2.00',qr=(f,'qr.png'))['id']
assert post(admin,'members',filter='authors')['count']==1
o=post(other,'order',id=i)
post(other,'paid',id=o['id'],ref=o['ref'])
assert post(admin,'member',id=3)['counts']['pending']==1
post(normal,'confirm',id=o['id'])
post(admin,'member-action',id=3,action='suspend',reason='停用原因',version=1)
assert not state(second)['user'] and not state(normal)['user']
assert post(admin,'members',filter='suspended')['count']==1
assert '停用原因' not in str(state(other))
post(normal,'login',403,**creds)
post(admin,'order',409,id=i)
assert other.get('/api/item/'+str(i)).json['link']
assert other.get('/qr/'+str(i)).status_code==409
post(admin,'member-action',409,id=3,action='restore',reason='test',version=1)
post(admin,'member-action',id=3,action='restore',reason='复核通过',version=2)
assert len(post(admin,'member',id=3)['history'])==3
post(normal,'login',**creds)
post(admin,'order',id=i)
with app.app.app_context():
    for i in range(20):app.sql('insert into users(student,name,alias) values(?,?,?)','DEMO'+str(i),'测试','用户')
    app.db().commit()
r=post(admin,'members',page='2')
assert len(r['users'])==9 and r['count']==24 and r['pages']==2
print('PASS legacy accounts, statistics, search, pagination, privacy, session revocation, sell controls, restore and audit')
