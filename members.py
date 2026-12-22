"""Developer-only member directory. Personal identifiers never enter the public state."""
from flask import g, jsonify
import time

def init(conn):
    conn.executescript("""
    create table if not exists member_info(
      uid integer primary key, joined integer, last_login integer,
      suspended integer not null default 0, version integer not null default 0);
    insert or ignore into member_info(uid) select id from users;
    create trigger if not exists member_join after insert on users begin
      insert or replace into member_info(uid,joined) values(new.id,unixepoch());
    end;
    create table if not exists member_actions(
      id integer primary key, uid integer not null, actor integer not null,
      action text not null, reason text not null, created integer default (unixepoch()));
    create index if not exists by_member on member_actions(uid,id);
    create index if not exists items_by_owner on items(owner,status);
    create index if not exists sessions_by_user on sessions(uid);
    """)

def mask(student):
    return student[:4]+'••••'+student[-3:] if len(student)>8 else '••••'+student[-2:]

def install(app,db,sql,one,rows,check,done,field,number):
    source=""" from users u join member_info m on m.uid=u.id """
    uploads="(select count(*) from items i where i.owner=u.id and i.source is null and i.status!='deleted')"
    selection="u.id,u.alias,u.student,u.admin,m.joined,m.last_login,m.suspended,m.version,"+uploads+" uploads"

    @app.post('/api/members')
    def directory():
        check(g.admin)
        sql('begin')
        now=int(time.time())
        today=(now+28800)//86400*86400-28800
        week=now-7*86400
        filters={'all':'1','today':'m.joined>=:today','week':'m.last_login>=:week',
                 'authors':uploads+'>0','suspended':'m.suspended=1','normal':'m.suspended=0',
                 'member':'u.admin=0','admin':'u.admin=1'}
        summary=dict(sql("""select count(*) total, count(case when m.joined>=? then 1 end) today,
            count(case when m.last_login>=? then 1 end) week,sum(m.suspended) suspended,
            count(case when """+uploads+""">0 then 1 end) authors,
            count(case when u.admin=0 then 1 end) members"""+source,today,week).fetchone())
        if field('view',10,False)=='summary':return jsonify(summary=summary)
        q=field('q',64,False)
        filt=field('filter',12,False) or 'all'
        sort=field('sort',12,False) or 'new'
        index=field('page',8,False) or '1'
        sorters={'new':'u.id desc','login':'m.last_login desc,u.id desc','uploads':'uploads desc,u.id desc'}
        check(index.isascii() and index.isdigit() and filt in filters and sort in sorters,'筛选条件无效',400)
        where=source+' where '+filters[filt]
        if q:
            where+=' and (instr(lower(u.name),lower(:q)) or instr(lower(u.alias),lower(:q)) or instr(u.student,upper(:q)))'
        args={'q':q,'today':today,'week':week}
        conn=db()
        count=conn.execute('select count(*)'+where,args).fetchone()[0]
        pages=max(1,(count+14)//15)
        page=min(max(1,int(index)),pages)
        args['offset']=(page-1)*15
        query='select '+selection+where+' order by '+sorters[sort]+' limit 15 offset :offset'
        users=[]
        for r in conn.execute(query,args):
            users.append(dict(r,student=mask(r['student'])))
        return jsonify(summary=summary,users=users,count=count,pages=pages,page=page)

    @app.post('/api/member')
    def profile():
        check(g.admin)
        sql('begin')
        uid=number()
        user=one('select '+selection+',u.name'+source+' where u.id=?',uid)
        check(user,code=404)
        counts=dict(one("""select
          (select count(*) from posts where owner=?) posts,
          (select count(*) from comments where owner=?) comments,
          (select count(*) from orders o join items i on i.id=o.item
           where i.owner=? and o.status='paid' and i.status!='deleted') pending""",uid,uid,uid))
        history=rows('select action,reason,created from member_actions where uid=? order by id desc limit 10',uid)
        return jsonify(user=dict(user),counts=counts,history=history)

    @app.post('/api/member-action')
    def modify():
        check(g.admin)
        uid=number()
        action=field('action',12)
        check(action in ('suspend','restore','logout'),'操作不支持',400)
        reason=field('reason',200)
        version=field('version',15)
        sql('begin immediate')
        target=one('select u.admin,m.suspended,m.version'+source+' where u.id=?',uid)
        check(target,code=404)
        check(uid!=g.uid and not target['admin'],'不能操作开发者账号')
        check(str(target['version'])==version and bool(target['suspended'])==(action=='restore'),
              '账号状态已变动，请重新打开详情。',409)
        sql('update member_info set suspended=?,version=version+1 where uid=?',int(action=='suspend'),uid)
        sql('delete from sessions where uid=?',uid)
        sql('insert into member_actions(uid,actor,action,reason) values(?,?,?,?)',uid,g.uid,action,reason)
        sql('update revisions set id=id+1')
        return done()
