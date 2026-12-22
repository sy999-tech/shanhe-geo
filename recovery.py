import hashlib, os, re, secrets, smtplib, ssl, time, sqlite3
from email.message import EmailMessage
from urllib.parse import urlsplit
from flask import g, request, abort
from werkzeug.security import check_password_hash, generate_password_hash

def configured():
    base = os.getenv('PUBLIC_BASE_URL', '').rstrip('/')
    u = urlsplit(base)
    local = u.hostname in ('127.0.0.1', 'localhost', '::1')
    return bool(os.getenv('MAIL_HOST') and os.getenv('MAIL_USER') and os.getenv('MAIL_PASSWORD') and os.getenv('MAIL_FROM') and u.hostname and not u.username and not u.password and not u.query and not u.fragment and not u.path and (u.scheme == 'https' or (u.scheme == 'http' and local)))

def send_mail(address, kind, token):
    base = os.environ['PUBLIC_BASE_URL'].rstrip('/')
    action = 'verify-email' if kind == 'bind' else 'reset-password'
    msg = EmailMessage()
    msg['From'], msg['To'] = os.environ['MAIL_FROM'], address
    msg['Subject'] = '山河集：' + ('验证邮箱' if kind == 'bind' else '重置密码')
    msg.set_content('请打开以下链接并按页面提示操作。链接 30 分钟内有效，只能使用一次。若不是本人操作，请忽略此邮件。\n\n' + base + '/#' + action + '=' + token)
    host, port = os.environ['MAIL_HOST'], int(os.getenv('MAIL_PORT', '587'))
    context = ssl.create_default_context()
    server = smtplib.SMTP_SSL(host, port, timeout=10, context=context) if port == 465 else smtplib.SMTP(host, port, timeout=10)
    with server:
        if port != 465: server.starttls(context=context)
        server.login(os.environ['MAIL_USER'], os.environ['MAIL_PASSWORD'])
        server.send_message(msg)

def install(app, db, sql, one, done, field, check):
    with app.app_context():
        db().executescript('''
            create table if not exists verified_emails(uid integer primary key, email text not null unique collate nocase);
            create table if not exists email_tokens(hash text primary key, uid integer not null, email text not null, kind text not null, expires integer not null);
            create table if not exists email_requests(address_hash text not null, ip_hash text not null, created integer not null);
        ''')
        db().commit()
    def norm_email():
        value = field('email', 254).lower()
        check(re.fullmatch(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?\.[a-z]{2,63}", value) and '..' not in value, '请输入有效邮箱', 400)
        return value
    def digest(value):
        return hashlib.sha256(value.encode()).hexdigest()
    def permit(email):
        now = int(time.time())
        addr = request.headers.get('X-Real-IP', request.remote_addr) if os.getenv('ATLAS_PROXY') == '1' else request.remote_addr
        ah, ih = digest(email), digest(addr or '')
        sql('delete from email_requests where created<?', now-86400)
        check(one('select count(*) from email_requests where address_hash=? and created>?', ah, now-3600)[0] < 3, '请求过于频繁，请稍后再试', 429)
        check(one('select count(*) from email_requests where ip_hash=? and created>?', ih, now-3600)[0] < 20, '请求过于频繁，请稍后再试', 429)
        sql('insert into email_requests values(?,?,?)', ah, ih, now)
        db().commit()
    def issue(uid, email, kind):
        token = secrets.token_urlsafe(32)
        sql('delete from email_tokens where expires<? or (uid=? and kind=?)', int(time.time()), uid, kind)
        sql('insert into email_tokens values(?,?,?,?,?)', digest(token), uid, email, kind, int(time.time())+1800)
        try: send_mail(email, kind, token)
        except Exception:
            db().rollback()
            app.logger.warning('Email delivery failed')
            if kind == 'bind': abort(503, description='邮件暂时无法发送，请稍后再试')
            return
        db().commit()
    def consume(kind):
        token = field('token', 100)
        check(re.fullmatch(r'[A-Za-z0-9_-]{43}', token), '链接无效或已过期', 400)
        row = one('delete from email_tokens where hash=? and kind=? and expires>? returning uid,email', digest(token), kind, int(time.time()))
        check(row, '链接无效或已过期', 400)
        return row
    @app.post('/api/email-bind')
    def email_bind():
        check(configured(), '邮件服务未配置', 503)
        email = norm_email()
        permit(email)
        check(check_password_hash(one('select password from users where id=?', g.uid)[0], request.form.get('password', '')), '密码不正确', 400)
        check(not one('select uid from verified_emails where email=? and uid<>?', email, g.uid), '邮箱已被绑定', 409)
        issue(g.uid, email, 'bind')
        return done()
    @app.post('/api/email-verify')
    def email_verify():
        row = consume('bind')
        check(row['uid'] == g.uid, '请登录申请绑定的账号', 403)
        try:
            sql('insert into verified_emails(uid,email) values(?,?) on conflict(uid) do update set email=excluded.email', row['uid'], row['email'])
            sql("delete from email_tokens where uid=?", row['uid'])
            return done()
        except sqlite3.IntegrityError:
            db().rollback()
            abort(409, description='邮箱已被绑定')
    @app.post('/api/recovery-request')
    def recovery_request():
        check(configured(), '邮件服务未配置', 503)
        email = norm_email()
        permit(email)
        user = one('select uid from verified_emails where email=?', email)
        if user: issue(user['uid'], email, 'reset')
        return done()
    @app.post('/api/recovery-reset')
    def recovery_reset():
        password = request.form.get('password', '')
        check(8 <= len(password) <= 128 and password.strip(), '密码长度应为 8 至 128 位', 400)
        row = consume('reset')
        check(one('select uid from verified_emails where uid=? and email=?', row['uid'], row['email']), '链接无效或已过期', 400)
        sql('update users set password=? where id=?', generate_password_hash(password), row['uid'])
        sql('delete from sessions where uid=?', row['uid'])
        sql('delete from email_tokens where uid=?', row['uid'])
        return done()
