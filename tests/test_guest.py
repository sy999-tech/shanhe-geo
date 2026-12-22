import os, tempfile
os.environ['ATLAS_DATA']=tempfile.mkdtemp(prefix='shanhe-guest-test-')
import app
c=app.app.test_client(); h={'X-Atlas':'1'}
def post(path,data=None):return c.post('/api/'+path,data=data or {},headers=h)
r=post('register',dict(name='测试用户',student='GST1234',password='testpassword123',internal='yes')); assert r.status_code==200,r.data
with app.app.app_context():
    uid=app.one("select id from users where student='GST1234'")['id']
    public=app.sql("insert into items(owner,title,folder,ext,price,status,link,code) values(?,?,?,?,?,?,?,?)",uid,'Guest public test','教学资源','PDF',0,'public','https://example.test/file','secret-code').lastrowid
    private=app.sql("insert into items(owner,title,folder,ext,status) values(?,?,?,?,?)",uid,'Guest private test','教学资源','PDF','private').lastrowid
    hidden=app.sql("insert into items(owner,title,folder,ext,status) values(?,?,?,?,?)",uid,'Guest hidden test','教学资源','PDF','hidden').lastrowid
    app.db().commit()
assert post('logout').status_code==200
assert c.get('/api/state').get_json()['user'] is None
assert post('guest').status_code==200
s=c.get('/api/state'); assert s.status_code==200,s.data
state=s.get_json(); assert state['user']['guest'] and not state['user']['admin']
ids={x['id'] for x in state['items']}
assert public in ids and private not in ids and hidden not in ids,ids
d=c.get('/api/item/'+str(public)); assert d.status_code==200,d.data
d=d.get_json(); assert not d['access'] and d['link'] is None and d['code'] is None and not d['canDelete'],d
for i in (private,hidden):
    assert c.get('/api/item/'+str(i)).status_code==404
for path in ('/file/','/preview/','/qr/'):
    assert c.get(path+str(public)).status_code==403,path
for path in ('upload','mark','comment','order','settings','delete','seed','post','password','email-bind'):
    assert post(path).status_code==403,path
assert c.get('/api/contact').status_code==403
assert c.get('/api/sync').get_json()['account']==0
r=post('login',dict(student='GST1234',password='testpassword123')); assert r.status_code==200,r.data
s=c.get('/api/state').get_json(); assert not s['user'].get('guest') and private in {x['id'] for x in s['items']}
d=c.get('/api/item/'+str(public)).get_json(); assert d['access'] and d['link']=='https://example.test/file'
assert post('logout').status_code==200 and c.get('/api/state').get_json()['user'] is None
print('guest tests passed: public metadata only, no private items, no links/files/previews/uploads/writes, normal login/logout')
