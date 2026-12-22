"""Check the one-time bulletin update and order notification privacy."""
import os,tempfile
data=tempfile.TemporaryDirectory()
os.environ['ATLAS_DATA']=data.name
assert not os.getenv('RAILWAY_PROJECT_ID')
import app
with app.app.app_context():
    app.sql("delete from metadata where k='receipt-notice-v1'")
    app.sql('update announcements set title=?,body=?,version=2 where id=1','v1.2 · 版本已更新！欢迎使用！','原公告')
    app.db().commit()
    app.init()
    app.init()
    entry=app.one('select * from announcements where id=1')
    assert entry['version']==3 and entry['body'].endswith('原公告') and '手动开放' in entry['body']
    assert '微信网页扫码支付' in app.one('select notice from settings')[0]
    assert app.one('select count(*) from announcements')[0]==1
a,b,c,guest=[app.app.test_client() for i in range(4)]
def post(client,path,**data):
    r=client.post('/api/'+path,data=data,headers={'X-Atlas':'1'})
    assert r.status_code==200,r.data
    return r.get_json()
def alerts(client):return client.get('/api/payment-alerts')
assert alerts(c).status_code==401
post(guest,'guest')
assert alerts(guest).status_code==403
for i,client in enumerate([a,b,c]):
    post(client,'register',name='测试',student='ALERT'+str(i),password='examplepw',internal='yes')
with app.app.app_context():
    item=app.sql("insert into items(title,owner,price,folder,ext,link) values('资料',1,100,'教学资源/课程标准','网盘','https://example.org')").lastrowid
    app.db().commit()
order=post(b,'order',id=item)
assert alerts(a).json['pending']==[]
post(b,'paid',id=order['id'],ref=order['ref'])
assert alerts(a).json==dict(uid=1,pending=[order['id']])
assert not alerts(b).json['pending'] and not alerts(c).json['pending']
assert not b.get('/api/item/'+str(item)).json['access']
post(a,'confirm',id=order['id'])
assert not alerts(a).json['pending'] and b.get('/api/item/'+str(item)).json['access']
print('PASS bulletin preserved and amended once, seller-only reminders, manual release')
