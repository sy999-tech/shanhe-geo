"""Test geography classification with a temporary library, including migration."""
import os,tempfile
data=tempfile.TemporaryDirectory()
os.environ['ATLAS_DATA']=data.name
assert not os.getenv('RAILWAY_PROJECT_ID')
import app
client=app.app.test_client()
def post(route,status=200,**form):
    r=client.post('/api/'+route,data=form,headers={'X-Atlas':'1'})
    assert r.status_code==status,(route,r.status_code,r.get_json())
    return r.get_json()
def state():return client.get('/api/state').get_json()
post('register',internal='yes',name='测试',student='ABC1234',password='testingOnly')
books,ppt=state()['schoolFolders']
samples=[
 ('选择性一-教师用书',('高中','','','选择性必修1')),
 ('【人教版】高中选择性必修2 区域发展',('高中','','人教版','选择性必修2')),
 ('人教版新-地理-高中必修1-教材',('高中','','人教版','必修第一册')),
 ('必修二4.2_交通运输人教版',('高中','','人教版','必修第二册')),
 ('中国的水资源湘教版地理八年级上学期',('初中','八年级','湘教版','上册')),
 ('资料',('','','',''))]
with app.app.app_context():
    app.sql("delete from metadata where k='school-v1'")
    for title,_ in samples:
        app.sql('insert into items(title,folder) values(?,?)',title,ppt)
    app.db().commit()
    app.init()
    app.init()
for title,expected in samples:
    row=next(x for x in state()['items'] if x['title']==title)
    assert tuple(row[k] for k in app.SCHOOL_KEYS)==expected,row
spec=dict(stage='初中',schoolYear='八年级',volume='下册',edition='湘教版')
form=dict(title='教学',folder=books,cohort='2026级',rights='yes',materialYear='2025',link='https://example.org')
post('upload',400,**form,**dict(spec,volume='选择性必修1'))
i=post('upload',**form,**spec)['id']
def get():return next(x for x in state()['items'] if x['id']==i)
assert not get()['cohort'] and get()['schoolYear']=='八年级'
old=client.get('/api/item/'+str(i)).get_json()['original']
post('edit',id=i,title='教学',folder=ppt,stage='高中',volume='必修第二册',schoolYear='高一',edition='鲁教版')
assert get()['schoolYear']=='高一' and get()['edition']=='鲁教版'
post('edit',409,id=i,title='教学',folder=ppt,original=old,**spec)
post('edit',id=i,title='教学',folder='教学资源/PPT 课件/PPT 模板',**spec)
assert not any(get()[k] for k in app.SCHOOL_KEYS)
print('PASS school classification, migration, stage consistency and edit')
