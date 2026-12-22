import tempfile, os
os.environ['ATLAS_DATA']=tempfile.mkdtemp(prefix='board-test-')
import app
with app.app.app_context():
    app.sql("insert into metadata values('contact',?)",'测试人\n不公开')
    app.sql("insert into items(title,folder,ext,author,source) values('测试题','其他','PDF','资料库整理','import:example')")
    app.init()
    app.init()
a,b=app.app.test_client(),app.app.test_client()
def post(c,path,code=200,**data):
    res=c.post('/api/'+path,data=data,headers={'X-Atlas':'1'})
    assert res.status_code==code,(path,res.status_code,res.data)
def get(c):
    res=c.get('/api/state')
    assert '不公开' not in res.get_data(as_text=True)
    return res.get_json()
assert get(a)['settings']['credit']=='测试人'
for i,c in enumerate([a,b]):post(c,'register',internal='yes',name='测试',student='STU123'+str(i),password='examplepw',alias='作者'+str(i))
with app.app.app_context():
    app.sql("update users set admin=1 where student='STU1230'")
    app.db().commit()
s=get(b)
assert len(s['announcements'])==1
initial=s['settings']['notice']
assert all(x['curator']=='测试人' for x in s['items'])
assert any(x['author']=='测试人' for x in s['items']) and any(x['author']=='教育部' for x in s['items'])
post(b,'upload',title='普通成员',rights='yes',materialYear='2025',link='https://example.org',folder='教学资源/课程标准')
x=get(a)['items'][0]
assert 'curator' not in x and x['author']=='作者1'
post(b,'announcement',403,action='add',title='示例')
post(a,'announcement',action='add',title='示例',body='正文')
s=get(b)
assert s['settings']['notice']=='示例\n正文'
n=s['announcements'][0]
post(a,'announcement',action='edit',title='更正',body='正文',id=n['id'],version=n['version'])
post(a,'announcement',409,action='remove',id=n['id'],version=n['version'])
assert get(b)['announcements'][0]['title']=='更正'
post(a,'announcement',action='remove',id=n['id'],version=2)
assert get(b)['settings']['notice']==initial
print('PASS original credits, member ownership, notice history, version checks, moderation')
