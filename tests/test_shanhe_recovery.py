import os, tempfile
os.environ['ATLAS_DATA'] = tempfile.mkdtemp(prefix='shanhe-recovery-test-')
import app, recovery
recovery.configured = lambda: True
sent = []
recovery.send_mail = lambda address, kind, token: sent.append((address, kind, token))
c = app.app.test_client()
h = {'X-Atlas': '1'}
def post(path, **data): return c.post('/api/'+path, data=data, headers=h)
def expect(response, status):
    assert response.status_code == status, (response.status_code, response.get_data(as_text=True))
expect(post('register', name='测试用户', student='TEST9876', password='testpassword123', internal='yes'), 200)
expect(post('email-bind', email='owner@example.com', password='wrong'), 400)
expect(post('email-bind', email='owner@example.com', password='testpassword123'), 200)
bind = sent[-1][2]
expect(post('email-verify', token=bind), 200)
expect(post('email-verify', token=bind), 400)
c2 = app.app.test_client()
expect(c2.post('/api/recovery-request', data={'email':'unknown@example.com'}, headers=h), 200)
assert len(sent) == 1
expect(c2.post('/api/recovery-request', data={'email':'owner@example.com'}, headers=h), 200)
reset = sent[-1][2]
expect(c2.post('/api/recovery-reset', data={'token':reset, 'password':'newpassword123'}, headers=h), 200)
expect(c2.post('/api/recovery-reset', data={'token':reset, 'password':'otherpassword123'}, headers=h), 400)
expect(post('password', old='testpassword123', password='anotherpassword'), 401)
expect(c2.post('/api/login', data={'student':'TEST9876', 'password':'newpassword123'}, headers=h), 200)
print('Recovery tests passed: binding, one-use, unknown email, reset, session invalidation, new login')
