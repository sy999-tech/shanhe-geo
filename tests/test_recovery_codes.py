import os, tempfile, hashlib
os.environ['ATLAS_DATA'] = tempfile.mkdtemp(prefix='shanhe-codes-test-')
import app
h = {'X-Atlas': '1'}
def post(c, path, **data):
    return c.post('/api/' + path, data=data, headers=h)
c = app.app.test_client()
d = app.app.test_client()
assert post(c, 'recovery-codes', password='anything').status_code == 401
assert post(c, 'guest').status_code == 200
assert post(c, 'recovery-codes', password='anything').status_code == 403
assert post(c, 'logout').status_code == 200
assert post(c, 'register', name='测试用户', student='RCV1234', password='testpassword123', internal='yes').status_code == 200
assert post(d, 'login', student='RCV1234', password='testpassword123').status_code == 200
assert post(c, 'recovery-codes', password='wrong').status_code == 400
r = post(c, 'recovery-codes', password='testpassword123')
assert r.status_code == 200, r.data
first = r.get_json()['codes']
assert len(first) == 8 and len(set(first)) == 8
with app.app.app_context():
    rows = app.sql('select hash from recovery_codes').fetchall()
    expected = {hashlib.sha256(v.replace('-', '').encode()).hexdigest() for v in first}
    assert {row['hash'] for row in rows} == expected
r = post(c, 'recovery-codes', password='testpassword123')
assert r.status_code == 200, r.data
second = r.get_json()['codes']
assert set(first).isdisjoint(second)
reset = lambda code, student='RCV1234', password='newpassword123': post(app.app.test_client(), 'recovery-reset', student=student, code=code, password=password)
assert reset(first[0]).status_code == 400
assert reset(second[0], student='NOUSER99').status_code == 400
assert reset(second[0], password='short').status_code == 400
assert reset(second[0].lower()).status_code == 200
assert c.get('/api/state').get_json()['user'] is None
assert d.get('/api/state').get_json()['user'] is None
assert reset(second[0]).status_code == 400
assert reset(second[1]).status_code == 400
assert post(c, 'login', student='RCV1234', password='testpassword123').status_code == 401
assert post(c, 'login', student='RCV1234', password='newpassword123').status_code == 200
r = post(c, 'recovery-codes', password='newpassword123')
assert r.status_code == 200, r.data
third = r.get_json()['codes']
assert post(c, 'password', old='newpassword123', password='anotherpass123').status_code == 200
with app.app.app_context():
    assert app.sql('select count(*) from recovery_codes').fetchone()[0] == 0
    app.sql('delete from code_attempts')
    app.db().commit()
assert reset(third[0]).status_code == 400
with app.app.app_context():
    app.sql('delete from code_attempts')
    app.db().commit()
for i in range(5):
    assert reset('BAD', student='LIMIT123').status_code == 400
assert reset('BAD', student='LIMIT123').status_code == 429
print('recovery-code tests passed')
