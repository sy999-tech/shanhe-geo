"""Private member support, creator tipping and post-publication moderation."""
import os, sqlite3, secrets, hashlib, io, time
from flask import request, jsonify, g, send_file
def install(app,env):
    global sql,one,rows,check,done,db,field,number,item,save,DATA,BLOBS
    for k in 'sql one rows check done db field number item save DATA BLOBS'.split(): globals()[k]=env[k]
    with app.app_context():
        db().executescript("""
          create table if not exists support(id integer primary key, uid integer, body text, reply text default '', created integer default (unixepoch()), updated integer);
          create table if not exists tip(id integer primary key, png blob);
          create table if not exists returns(item integer primary key, reason text);
          create table if not exists metadata(k text primary key,v text);
        """)
        for tab in ('support','tip','returns'):
            for event in ('insert','update','delete'):
                sql(f'create trigger if not exists sync_{tab}_{event} after {event} on {tab} begin update revisions set id=id+1;end')
        db().commit()
    @app.get('/api/tickets')
    def tickets():
        return jsonify(list=rows("""select s.id,body,reply,created,updated,u.alias from support s join users u on u.id=s.uid where s.uid=? or ? order by s.id desc""",g.uid,g.admin))
    @app.post('/api/tickets')
    def feedback():
        sql('insert into support(uid,body) values(?,?)',g.uid,field('body',1500))
        return done()
    @app.post('/api/reply')
    def reply():
        check(g.admin)
        check(sql('update support set reply=?,updated=unixepoch() where id=?',field('reply',1500),number()).rowcount,code=404)
        return done()
    @app.get('/api/tip')
    def tip():
        return jsonify(ready=bool(one('select id from tip')))
    @app.get('/tip.png')
    def tip_img():
        x=one('select png from tip')
        check(x,code=404)
        return send_file(io.BytesIO(x[0]),mimetype='image/png')
    @app.post('/api/tip')
    def change_tip():
        check(g.admin)
        if request.form.get('clear')=='yes':sql('delete from tip')
        else:
            key=save(request.files.get('qr'),True)[0]
            path=BLOBS/key
            try:sql('insert or replace into tip(id,png) values(1,?)',path.read_bytes())
            finally:path.unlink(missing_ok=True)
        return done()
    @app.post('/api/return')
    def send_back():
        check(g.admin)
        sql('begin immediate')
        x=item(number())
        check(x['owner'] and x['owner']!=g.uid and x['status']=='public','只能退回其他成员已发布的资料',400)
        sql('insert or replace into returns values(?,?)',x['id'],field('reason',600))
        sql("update items set status='hidden',updated=unixepoch() where id=?",x['id'])
        return done()
    @app.post('/api/claim')
    def claim():
        sql('begin immediate')
        check(not one('select id from users where admin=1') and not one("select k from metadata where k='claimed'"),'该站已绑定开发者')
        digest=hashlib.sha256(field('key',128).encode()).hexdigest()
        check(secrets.compare_digest(digest,env['OWNER_HASH']),'绑定码无效')
        sql('update users set admin=1 where id=?',g.uid)
        sql("insert into metadata values('claimed','1')")
        sql("delete from sessions where uid=? and token!=?",g.uid,g.token)
        return done()
