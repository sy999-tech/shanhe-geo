"""Exercise snapshots, verify a restore in isolation, and check developer-only controls."""
import os,sqlite3,tempfile,sys,subprocess
from pathlib import Path
from unittest.mock import patch
from werkzeug.security import check_password_hash
data=tempfile.TemporaryDirectory()
os.environ['ATLAS_DATA']=data.name
assert not os.getenv('RAILWAY_PROJECT_ID') and not os.getenv('BUCKET')
import app
d=Path(data.name)
a,b,g=[app.app.test_client() for _ in range(3)]
def post(c,url,expected=200,**data):
    r=c.post('/api/'+url,data=data,headers={'X-Atlas':'1'})
    assert r.status_code==expected,(url,r.status_code,r.data[:180])
    return r.json
for i,c in enumerate((a,b)):
    post(c,'register',name='测试',student='SAFE123'+str(i),internal='yes',password='testingSample')
post(g,'guest')
for client in (g,b):
    assert client.get('/api/continuity').status_code==403
    post(client,'continuity',403,action='snapshot')
with app.app.app_context():
    app.sql('update users set admin=1 where id=1')
    app.db().commit()
post(b,'upload',title='复习提纲',rights='yes',materialYear='2025',link='https://example.org',folder='教学资源/课程标准')
info=post(a,'continuity',action='snapshot')
assert info['latest'] and info['count']==1
post(a,'continuity',429,action='snapshot')
assert app.backups.refresh() and len(app.backups.copies())==1
copy=app.backups.copies()[0]
assert copy.stat().st_mode&0o077==0
assert g.get('/db-backups/'+copy.name).status_code!=200
cmd=[sys.executable,'-B',str(app.BASE/'continuity.py'),str(copy),str(d/'restored')]
subprocess.run(cmd,check=True)
assert subprocess.run(cmd,stderr=subprocess.DEVNULL).returncode!=0
with sqlite3.connect(d/'restored'/'atlas.db') as con:
    assert con.execute('pragma quick_check').fetchone()[0]=='ok'
    assert not con.execute('select 1 from sessions').fetchone()
    assert check_password_hash(con.execute('select password from users where id=2').fetchone()[0],'testingSample')
    assert con.execute("select materialYear from items where title='复习提纲'").fetchone()[0]==2025
assert a.get('/api/state').json['user']['admin']
for i in range(9):
    with patch('continuity.time.strftime',return_value='2040010'+str(i+1)):
        assert app.backups.refresh()
assert len(app.backups.copies())==7
print('PASS snapshot integrity, restoration, original login safety, session removal, retention and permissions')
