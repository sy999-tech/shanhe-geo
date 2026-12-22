import os, tempfile, time
os.environ['ATLAS_DATA'] = tempfile.mkdtemp(prefix='shanhe-manual-test-')
import app
from werkzeug.security import check_password_hash
h = {'X-Atlas': '1'}
a, u, q = app.app.test_client(), app.app.test_client(), app.app.test_client()
def post(c, path, **data):
    return c.post('/api/' + path, data=data, headers=h)
def reg(c, student, password):
    return post(c, 'register', name='测试用户', student=student, password=password, internal='yes')
assert reg(a, 'ADM1234', 'adminpass123').status_code == 200
assert reg(u, 'USR1234', 'oldpass123').status_code == 200
with app.app.app_context():
    app.sql("UPDATE users SET admin=1 WHERE student='ADM1234'")
    app.db().commit()
assert post(u, 'recovery-codes', password='oldpass123').status_code == 200
unknown = post(q, 'manual-recovery-request', student='NONE1234', reason='忘记密码', password='unknownpass123')
assert unknown.status_code == 200 and unknown.get_json()['reference']
request = lambda: post(q, 'manual-recovery-request', student='USR1234', reason='<b>忘记密码</b>', password='newpass123')
r = request(); assert r.status_code == 200, r.data
ticket = r.get_json()['reference']
with app.app.app_context():
    row = app.one('SELECT * FROM manual_recovery_requests WHERE id=?', ticket)
    assert row and row['pending_password'] != 'newpass123' and check_password_hash(row['pending_password'], 'newpass123')
    assert app.one('SELECT count(*) AS n FROM manual_recovery_requests')['n'] == 1
assert q.get('/api/manual-recovery-requests').status_code != 200
assert u.get('/api/manual-recovery-requests').status_code != 200
assert post(u, 'manual-recovery-review', id=ticket, decision='approve', verified='yes', password='oldpass123').status_code != 200
listing = a.get('/api/manual-recovery-requests'); assert listing.status_code == 200, listing.data
entry = listing.get_json()['requests'][0]
assert entry['id'] == ticket and entry['reason'] == '<b>忘记密码</b>' and 'pending_password' not in entry
assert post(a, 'manual-recovery-review', id=ticket, decision='approve', password='adminpass123').status_code != 200
assert post(a, 'manual-recovery-review', id=ticket, decision='approve', verified='yes', password='wrongpass').status_code != 200
assert post(a, 'manual-recovery-review', id=ticket, decision='approve', verified='yes', password='adminpass123').status_code == 200
assert u.get('/api/state').get_json()['user'] is None
assert post(q, 'login', student='USR1234', password='oldpass123').status_code != 200
assert post(q, 'login', student='USR1234', password='newpass123').status_code == 200
assert post(a, 'manual-recovery-review', id=ticket, decision='approve', verified='yes', password='adminpass123').status_code != 200
with app.app.app_context():
    assert app.one('SELECT count(*) AS n FROM recovery_codes')['n'] == 0
    assert app.one("SELECT count(*) AS n FROM manual_recovery_audit WHERE decision='approve'")['n'] == 1
    app.sql("DELETE FROM code_attempts WHERE kind='manual-review'")
    app.db().commit()
r = request(); assert r.status_code == 200
ticket2 = r.get_json()['reference']
assert post(a, 'manual-recovery-review', id=ticket2, decision='reject', password='adminpass123').status_code == 200
assert post(q, 'login', student='USR1234', password='newpass123').status_code == 200
r = request(); assert r.status_code == 200
ticket3 = r.get_json()['reference']
assert post(q, 'password', old='newpass123', password='changedpass123').status_code == 200
assert post(a, 'manual-recovery-review', id=ticket3, decision='approve', verified='yes', password='adminpass123').status_code != 200
assert post(q, 'login', student='USR1234', password='changedpass123').status_code == 200
r = request(); assert r.status_code == 200
ticket4 = r.get_json()['reference']
with app.app.app_context():
    app.sql('UPDATE manual_recovery_requests SET created=? WHERE id=?', int(time.time()) - 8 * 86400, ticket4)
    app.db().commit()
assert post(a, 'manual-recovery-review', id=ticket4, decision='approve', verified='yes', password='adminpass123').status_code != 200
with app.app.app_context():
    app.sql("DELETE FROM code_attempts WHERE kind='manual-request'")
    app.db().commit()
for i in range(5):
    assert post(app.app.test_client(), 'manual-recovery-request', student='LIMIT1234', reason='忘记密码', password='anotherpass123').status_code == 200
assert post(app.app.test_client(), 'manual-recovery-request', student='LIMIT1234', reason='忘记密码', password='anotherpass123').status_code == 429
print('manual recovery tests passed')
