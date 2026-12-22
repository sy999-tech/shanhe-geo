"""Catalog and cohort behavior in a disposable instance."""
import io, os, tempfile, zipfile
os.environ['ATLAS_DATA']=tempfile.mkdtemp(prefix='catalog-test-')
import app
client=app.app.test_client()
def post(route, status=200, **data):
    res=client.post('/api/'+route, data=data, headers={'X-Atlas':'1'})
    assert res.status_code==status,(route,res.status_code,res.get_json())
    return res.get_json()
def state():
    return client.get('/api/state').get_json()
post('register',internal='yes',name='测试',student='DEMO1234',password='example-only')
folders=state()['folders']
assert not any(x.startswith('学科课程/') and ('级/' in x or '优师计划' in x or '日语' in x) for x in folders)
assert len([x for x in folders if x.startswith('教务资料/培养方案/') and '级/' in x])==12
assert len([x for x in folders if x.startswith('教学资源/PPT 课件/')])==2
assert len([x for x in folders if x.startswith('学科课程/') and len(x.split('/'))==5 and x.endswith('/数据')])>=92
extra=dict(group='新增大类',category='新增类别',courseName='新课程')
post('course',403,**extra)
with app.app.app_context():
    app.sql('update users set admin=1')
    app.db().commit()
before=state()['revision']
post('course',**extra)
post('course',409,**extra)
with app.app.app_context():app.init()
assert state()['revision']>before
assert len([x for x in state()['folders'] if '新课程' in x])==5
for kind in ['PPT','数据']:
    folder='学科课程/新增大类/新增类别/新课程/'+kind
    base=dict(title='测试',folder=folder,rights='yes',materialYear='2025',cohort='2026级')
    post('upload',400,file=(io.BytesIO(b'%PDF-'),'file.pdf'),**base)
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:z.writestr('PPT.pdf' if kind=='PPT' else 'data.csv','fixture')
    buf.seek(0)
    item=post('upload',file=(buf,'test.zip'),**base)['id']
    assert state()['items'][0]['cohort']=='2026级'
    post('edit',400,id=item,title='测试',folder=folder,cohort='2027级')
post('upload',title='培养方案',folder='教务资料/培养方案/2026级/地理科学（公费师范）',rights='yes',materialYear='2025',link='https://example.org')
assert state()['items'][0]['cohort']=='2026级'
print('catalog tests passed')
