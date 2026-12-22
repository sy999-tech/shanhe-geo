import hashlib, os, re, secrets, time
from flask import abort, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash
def install(app, db, sql, one, done, field, check):
    with app.app_context():
        db().executescript("""
        CREATE TABLE IF NOT EXISTS recovery_codes(uid INTEGER NOT NULL, hash TEXT NOT NULL, PRIMARY KEY(uid, hash));
        CREATE TABLE IF NOT EXISTS code_attempts(kind TEXT NOT NULL, subject_hash TEXT NOT NULL, ip_hash TEXT NOT NULL, created INTEGER NOT NULL);
        CREATE INDEX IF NOT EXISTS code_attempts_time ON code_attempts(kind, created);
        """)
        db().commit()
    def digest(s):
        return hashlib.sha256(s.encode('utf-8')).hexdigest()
    def permit(kind, subject):
        conn = db()
        now = int(time.time())
        addr = request.headers.get('X-Real-IP', request.remote_addr) if os.getenv('ATLAS_PROXY') == '1' else request.remote_addr
        sh, ih = digest(subject), digest(addr or '')
        conn.execute('BEGIN IMMEDIATE')
        try:
            conn.execute('DELETE FROM code_attempts WHERE created<?', (now-86400,))
            n = conn.execute('SELECT count(*) FROM code_attempts WHERE kind=? AND subject_hash=? AND created>?', (kind, sh, now-3600)).fetchone()[0]
            m = conn.execute('SELECT count(*) FROM code_attempts WHERE kind=? AND ip_hash=? AND created>?', (kind, ih, now-3600)).fetchone()[0]
            if n >= 5 or m >= 30:
                conn.commit()
                abort(429, description='操作过于频繁，请稍后再试')
            conn.execute('INSERT INTO code_attempts VALUES(?,?,?,?)', (kind, sh, ih, now))
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    @app.post('/api/recovery-codes')
    def generate_codes():
        permit('generate', str(g.uid))
        user = one('SELECT password FROM users WHERE id=?', g.uid)
        check(user and check_password_hash(user['password'], request.form.get('password', '')), '密码不正确', 400)
        values = [secrets.token_hex(16).upper() for _ in range(8)]
        conn = db()
        conn.execute('BEGIN IMMEDIATE')
        try:
            conn.execute('DELETE FROM recovery_codes WHERE uid=?', (g.uid,))
            conn.executemany('INSERT INTO recovery_codes(uid,hash) VALUES(?,?)', [(g.uid, digest(v)) for v in values])
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        return jsonify(ok=True, codes=['-'.join(v[i:i+8] for i in range(0,32,8)) for v in values])
    @app.post('/api/recovery-reset')
    def reset_with_code():
        student = field('student', 32).upper()
        check(re.fullmatch(r'[A-Z0-9_-]{4,32}', student), '学号或恢复码无效', 400)
        password = request.form.get('password', '')
        check(8 <= len(password) <= 128 and password.strip(), '密码长度应为 8 至 128 位', 400)
        permit('reset', student)
        code = request.form.get('code', '').replace('-', '').replace(' ', '').upper()
        valid_format = bool(re.fullmatch(r'[0-9A-F]{32}', code))
        conn = db()
        conn.execute('BEGIN IMMEDIATE')
        try:
            user = conn.execute('SELECT id FROM users WHERE student=?', (student,)).fetchone()
            used = None
            if user and valid_format:
                used = conn.execute('DELETE FROM recovery_codes WHERE uid=? AND hash=? RETURNING uid', (user['id'], digest(code))).fetchone()
            if not used:
                conn.rollback()
                abort(400, description='学号或恢复码无效')
            conn.execute('UPDATE users SET password=? WHERE id=?', (generate_password_hash(password), user['id']))
            conn.execute('DELETE FROM sessions WHERE uid=?', (user['id'],))
            conn.execute('DELETE FROM recovery_codes WHERE uid=?', (user['id'],))
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        return done()
