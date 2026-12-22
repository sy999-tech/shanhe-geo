import os, tempfile
os.environ['ATLAS_DATA']=tempfile.mkdtemp(prefix='notice-test-')
import app
c=app.app.test_client(); h={'X-Atlas':'1'}
def post(path, data): return c.post('/api/'+path,data=data,headers=h)
r=post('register',dict(name='测试',student='NOT1234',password='testpassword123',internal='yes')); assert r.status_code==200,r.data
base=dict(brand='山河集',subtitle='地理资源',theme='松柏',notice='测试公告',popup_notice='请注意测试')
assert post('settings',base).status_code==403
with app.app.app_context():
    app.sql("update users set admin=1 where student='NOT1234'")
    app.init()
    app.init()
r=post('settings',base); assert r.status_code==200,r.data
state=c.get('/api/state').get_json()
assert state['settings']['notice']=='测试公告' and state['settings']['popup_notice']=='请注意测试',state
base.pop('popup_notice')
assert post('settings',base).status_code==200
assert c.get('/api/state').get_json()['settings']['popup_notice']=='请注意测试'
base['popup_notice']=''
assert post('settings',base).status_code==200
assert c.get('/api/state').get_json()['settings']['popup_notice']==''
print('notice tests passed: admin only, persistence, repeat init, old client, blank disables')
