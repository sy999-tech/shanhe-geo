"""Participant-only conversations and order-bound reconciliation requests."""
from flask import g, jsonify, request


def init(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS letters(
      id INTEGER PRIMARY KEY, sender INTEGER NOT NULL REFERENCES users(id),
      recipient INTEGER NOT NULL REFERENCES users(id), body TEXT NOT NULL,
      created INTEGER NOT NULL DEFAULT(unixepoch()), seen INTEGER NOT NULL DEFAULT 0,
      oid INTEGER REFERENCES orders(id) ON DELETE SET NULL, CHECK(sender<>recipient));
    CREATE INDEX IF NOT EXISTS mail_in ON letters(recipient,seen,id);
    CREATE INDEX IF NOT EXISTS mail_out ON letters(sender,recipient,id);
    CREATE TABLE IF NOT EXISTS checkout_receipts(
      oid INTEGER PRIMARY KEY REFERENCES orders(id) ON DELETE CASCADE, receipt TEXT);
    INSERT OR IGNORE INTO checkout_receipts SELECT o.id,i.qr FROM orders o JOIN items i ON i.id=o.item;
    CREATE TRIGGER IF NOT EXISTS remember_order_code AFTER INSERT ON orders BEGIN
      INSERT INTO checkout_receipts SELECT new.id,qr FROM items WHERE id=new.item;
    END;
    CREATE TABLE IF NOT EXISTS followups(
      id INTEGER PRIMARY KEY, oid INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
      state TEXT NOT NULL, note TEXT NOT NULL, receipt TEXT NOT NULL,
      started INTEGER NOT NULL DEFAULT(unixepoch()), submitted INTEGER,
      cents INTEGER,payee TEXT,paid_at INTEGER,suffix TEXT,reason TEXT,image_key TEXT);
    CREATE UNIQUE INDEX IF NOT EXISTS active_followup ON followups(oid)
      WHERE state IN ('due','submitted');
    CREATE INDEX IF NOT EXISTS followup_order ON followups(oid,id);
    """)


def summary(one):
    if not g.user or g.guest:
        return {}
    return dict(one("""select max(coalesce((select max(id) from letters where recipient=?),0),
        coalesce((select max(id) from letters where sender=?),0)) latest,
        (select count(*) from letters where recipient=? and seen=0) unread""",g.uid,g.uid,g.uid))


def notify(sql, sender, recipient, text, oid=None):
    return sql('insert into letters(sender,recipient,body,oid) values(?,?,?,?)',
               sender,recipient,text,oid).lastrowid


def finish(sql, one, oid, state='resolved'):
    row=one("""select o.buyer,s.uid from orders o join order_sellers s on s.oid=o.id
      join followups f on f.oid=o.id where o.id=? and f.state in ('due','submitted')""",oid)
    if row:
        sql("update followups set state=? where oid=? and state in ('due','submitted')",state,oid)
        notify(sql,row['uid'],row['buyer'],'已核实到账，无需补缴。' if state=='resolved'
               else '已撤回补缴提醒，请勿重复付款。',oid)
        sql('update revisions set id=id+1')


def install(app, env):
    sql,one,rows,check,field,number,done=(env[k] for k in
        ('sql','one','rows','check','field','number','done'))

    def profile(uid):
        check(0<uid<10**15,code=404)
        user=one("""select u.id,u.alias,u.admin,m.suspended from users u
          join member_info m on m.uid=u.id where u.id=?""",uid)
        check(user,code=404)
        return dict(user)

    @app.get('/api/profile/<int:uid>')
    def public_profile(uid):
        user=profile(uid)
        check(not user['suspended'],'此账号当前不可用',403)
        return jsonify(user=user,items=[x[0] for x in sql(
            "select id from items where owner=? and status='public' order by created desc",uid)])

    @app.post('/api/find-member')
    def find_member():
        return jsonify(users=rows("""select u.id,u.alias from users u join member_info m on m.uid=u.id
            where u.alias=? and u.id<>? and m.suspended=0 limit 20""",field('alias',24),g.uid))

    @app.get('/api/inbox')
    def inbox():
        return jsonify(owner=g.uid,threads=rows("""with mine as (
            select id,sender peer,1-seen unread from letters where recipient=?
            union all select id,recipient,0 from letters where sender=?),
            latest as (select peer,max(id) last,sum(unread) unread from mine group by peer)
            select u.id,u.alias,l.body,l.created,l.oid,l.sender,t.unread from latest t
            join users u on u.id=t.peer join letters l on l.id=t.last order by l.id desc""",g.uid,g.uid))

    @app.get('/api/thread/<int:uid>')
    def thread(uid):
        user=profile(uid)
        check(uid!=g.uid)
        before=request.args.get('before','')
        check(not before or (before.isascii() and before.isdigit() and len(before)<=16),code=400)
        messages=rows("""select id,sender,body,created,oid,seen from letters where
            ((sender=? and recipient=?) or (sender=? and recipient=?)) and id<?
            order by id desc limit 51""",g.uid,uid,uid,g.uid,int(before or 10**17))
        return jsonify(owner=g.uid,user=user,messages=messages[:50][::-1],more=len(messages)>50)

    @app.post('/api/read-mail')
    def read_mail():
        # Acknowledge only the conversation and range actually loaded on this device.
        mid=number()
        msg=one('select sender from letters where id=? and recipient=?',mid,g.uid)
        check(msg,code=404)
        sql('update letters set seen=1 where sender=? and recipient=? and id<=? and seen=0',
            msg['sender'],g.uid,mid)
        return done(mail=summary(one))

    @app.post('/api/message')
    def send_message():
        uid=number()
        body=field('body',1200)
        sql('begin immediate')
        check(uid!=g.uid and not profile(uid)['suspended'],'暂时无法给该用户发送信息',403)
        check(one('select count(*) from letters where sender=? and created>unixepoch()-60',g.uid)[0]<30,
              '发送太频繁，请稍后再试',429)
        return done(id=notify(sql,g.uid,uid,body))

    @app.post('/api/request-payment')
    def request_payment():
        oid=number()
        note=field('body',300)
        sql('begin immediate')
        row=one("""select o.buyer,i.qr from orders o join order_sellers s on s.oid=o.id
            join checkout_receipts cr on cr.oid=o.id
            join items i on i.id=o.item and i.qr=cr.receipt join receipts r on i.qr='saved:'||r.id and r.uid=s.uid
            left join payment_proofs p on p.oid=o.id
            where o.id=? and i.owner=s.uid and s.uid=? and o.buyer<>s.uid
            and i.status='public' and i.price=o.amount and o.amount>0
            and (o.status='paid' or (o.status='confirmed' and p.mode='auto'))""",oid,g.uid)
        check(row,'仅收款人可对仍在售、价格一致且未核实的订单发起补缴')
        check(not profile(row['buyer'])['suspended'],'对方账号暂不可用',409)
        check(not one("select 1 from followups where oid=? and state in ('due','submitted')",oid),
              '该订单正在核对，请勿重复发送',409)
        check(not one('select 1 from followups where oid=? and started>unixepoch()-3600',oid),
              '一小时内已发送过提醒，请先通过私聊核对',429)
        sql("insert into followups(oid,state,note,receipt) values(?,'due',?,?)",oid,note,row['qr'])
        notify(sql,g.uid,row['buyer'],note,oid)
        sql('update revisions set id=id+1')
        return done()

    @app.post('/api/withdraw-payment')
    def withdraw_payment():
        oid=number()
        sql('begin immediate')
        check(one("""select 1 from followups f join order_sellers s on f.oid=s.oid
            where f.oid=? and s.uid=? and f.state in ('due','submitted')""",oid,g.uid))
        finish(sql,one,oid,'cancelled')
        return done()
