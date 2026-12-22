"""Member-only classifieds. No payment, order, point or receipt records."""
import io
import re
import secrets
import shutil
from threading import Lock
from flask import g, request, jsonify, send_file
from PIL import Image, ImageOps
from messages import notify

decoder = Lock()


def init(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS books(
      id INTEGER PRIMARY KEY, owner INTEGER NOT NULL REFERENCES users(id),
      title TEXT NOT NULL, details TEXT NOT NULL, price INTEGER NOT NULL,
      method TEXT NOT NULL, address TEXT NOT NULL, wechat TEXT NOT NULL,
      created INTEGER DEFAULT(unixepoch()), status TEXT DEFAULT '在售',
      buyer INTEGER REFERENCES users(id), stars INTEGER, review TEXT);
    CREATE TABLE IF NOT EXISTS book_photos(
      book INTEGER REFERENCES books(id), pos INTEGER, key TEXT NOT NULL,
      PRIMARY KEY(book,pos));
    CREATE TABLE IF NOT EXISTS book_contacts(
      book INTEGER REFERENCES books(id), uid INTEGER REFERENCES users(id),
      destination TEXT NOT NULL, received INTEGER DEFAULT 0, PRIMARY KEY(book,uid));
    CREATE INDEX IF NOT EXISTS books_buyer ON books(buyer,stars);
    """)
    # Keep the original value column for existing listings and older clients.
    if not any(row[1]=='contactType' for row in db.execute('pragma table_info(books)')):
        db.execute("ALTER TABLE books ADD COLUMN contactType TEXT NOT NULL DEFAULT '微信'")


def pending(one):
    return one('SELECT count(*) FROM books WHERE buyer=? AND stars IS NULL', g.uid)[0]


def photo(upload, check):
    check(upload.stream.seek(0, 2) <= 10*1024**2, '单张照片不能超过 10 MB', 400)
    upload.stream.seek(0)
    with decoder:
        try:
            with Image.open(upload.stream, formats=['JPEG','PNG','WEBP']) as im:
                check(im.width*im.height <= 20000000, '请缩小图片后再上传', 400)
                im.draft('RGB', (1280,1280))
                im.thumbnail((1280,1280))
                out = io.BytesIO()
                ImageOps.exif_transpose(im).convert('RGB').save(out, 'JPEG', quality=82, exif=b'', icc_profile=None)
                return out.getvalue()
        except (Image.DecompressionBombError, OSError, ValueError, SyntaxError):
            check(False, '请上传有效的 JPG、PNG 或 WebP 照片', 400)


def install(app, env):
    sql, one, rows, done, check, field, files = (env[k] for k in
        ('sql','one','rows','done','check','field','BLOBS'))

    def contact_fields():
        kind, value = field('contactType',4), field('wechat',50)
        check(kind in ('微信','QQ','电话'),'请选择微信、QQ 或电话',400)
        if kind=='QQ':
            check(re.fullmatch(r'[1-9][0-9]{4,11}',value),'请填写有效的 QQ 号',400)
        elif kind=='电话':
            value=re.sub(r'[ ()-]','',value)
            check(re.fullmatch(r'\+?[0-9]{7,15}',value),'请填写有效的电话号码',400)
        else:
            check(re.fullmatch(r'[a-zA-Z0-9_-]{5,32}',value),'请填写可搜索的微信号',400)
        return kind,value

    def book_active(i):
        x = one("""SELECT b.*,u.alias FROM books b JOIN users u ON u.id=b.owner
                   JOIN member_info m ON m.uid=b.owner WHERE b.id=? AND
                   ((status IN ('在售','求购中') AND m.suspended=0) OR b.owner=? OR buyer=?)""", i,g.uid,g.uid)
        check(x, '帖子已下架', 404)
        return x

    @app.get('/api/books')
    def book_catalog():
        return jsonify(books=rows("""SELECT b.id,b.title,b.price,b.method,b.created,u.alias,b.status,
            b.owner=? mine,c.uid IS NOT NULL interested,b.buyer=? AND b.stars IS NULL pending,b.buyer=? bought,
            (SELECT count(*) FROM book_contacts WHERE book=b.id) contacts
            FROM books b JOIN users u ON u.id=b.owner JOIN member_info m ON m.uid=b.owner
            LEFT JOIN book_contacts c ON c.book=b.id AND c.uid=?
            WHERE (b.status IN ('在售','求购中') AND m.suspended=0) OR b.owner=? OR b.buyer=?
            ORDER BY b.id DESC""", *([g.uid]*6)))

    @app.get('/api/books/<int:i>/photo/<int:pos>')
    def book_image(i,pos):
        b = book_active(i)
        check(b['status']=='在售' or b['owner']==g.uid, '照片已下架', 404)
        x = one('SELECT key FROM book_photos WHERE book=? AND pos=?',i,pos)
        check(x and (files/x[0]).is_file(), '照片不存在',404)
        return send_file(files/x[0], mimetype='image/jpeg')

    @app.get('/api/books/<int:i>')
    def book_detail(i):
        b = dict(book_active(i))
        b['photos'] = one('SELECT count(*) FROM book_photos WHERE book=?',i)[0]
        b['ratings'] = rows("""SELECT stars,review FROM books WHERE owner=? AND stars IS NOT NULL
                              ORDER BY id DESC LIMIT 5""", b['owner'])
        b['contacts'] = rows("""SELECT uid,alias,destination,received FROM book_contacts
            JOIN users ON id=uid WHERE book=? AND (? OR uid=?) ORDER BY received DESC,uid""",
            i,b['owner']==g.uid,g.uid)
        if b['owner']!=g.uid and (not b['contacts'] or b['status'] not in ('在售','求购中')):
            if b['status']!='在售':
                b['photos'] = 0
            del b['wechat'], b['address']
        return jsonify(b)

    @app.post('/api/books')
    def book_publish():
        method = field('method',4)
        wanted = method=='求购'
        check(method in ('自取','配送','求购'),'请选择交付方式或求购',400)
        title, details = field('title',70), field('details',1500,not wanted)
        address = '' if wanted else field('address',100)
        kind, wechat = contact_fields()
        price = field('price',8)
        check(re.fullmatch(r'[0-9]{1,5}(?:\.[0-9]{1,2})?',price),'请填写标价，最多两位小数',400)
        yuan, _, cents = price.partition('.')
        amount = int(yuan)*100 + int(cents.ljust(2,'0'))
        uploads = request.files.getlist('photos')
        check((not uploads if wanted else 1<=len(uploads)<=4),'请上传 1 至 4 张实拍照片',400)
        images = [photo(f,check) for f in uploads]
        sql('BEGIN IMMEDIATE')
        check(one("SELECT count(*) FROM books WHERE owner=? AND created>unixepoch()-86400",g.uid)[0]<20,
              '每天最多发布 20 条书帖',429)
        check(shutil.disk_usage(files).free>sum(map(len,images))+50*1024**2,'站点存储不足',507)
        i = sql("""INSERT INTO books(owner,title,details,price,method,address,wechat,contactType,status)
                   VALUES(?,?,?,?,?,?,?,?,?)""",g.uid,title,details,amount,method,address,wechat,kind,
                   '求购中' if wanted else '在售').lastrowid
        saved = []
        try:
            for pos, data in enumerate(images):
                path = files/('book-'+secrets.token_hex(20))
                saved.append(path)
                path.write_bytes(data)
                sql('INSERT INTO book_photos VALUES(?,?,?)', i,pos,path.name)
            sql('UPDATE revisions SET id=id+1')
            return done(id=i)
        except Exception:
            for path in saved:
                path.unlink(missing_ok=True)
            raise

    @app.post('/api/books/<int:i>/<action>')
    def book_change(i,action):
        sql('BEGIN IMMEDIATE')
        b = book_active(i)
        owner = b['owner']
        mine = owner==g.uid
        kind = b['contactType']
        label = {'微信':'微信号','QQ':'QQ 号','电话':'电话'}[kind]
        reminder = ('请通过电话联系并在站外交易' if kind=='电话' else f'请前往{kind}交易')+'，本站不提供交易服务。请双方核实身份和书况，谨防诈骗。'
        if b['method']=='求购':
            check(b['status']=='求购中','求购已结束',409)
            if action=='offer':
                check(not mine)
                check(sql("""INSERT OR IGNORE INTO book_contacts(book,uid,destination) VALUES(?,?,'')""",
                          i,g.uid).rowcount,'已联系求购者',409)
                notify(sql,g.uid,owner,f"我有你求购的《{b['title']}》，可以聊聊书况和交付方式。")
                notify(sql,owner,g.uid,f"【求购自动回复】《{b['title']}》期望价 ¥{b['price']/100:.2f}\n"
                       f"求购者{label}：{b['wechat']}\n{reminder}")
            elif action in ('found','remove'):
                check(mine or (action=='remove' and g.admin))
                sql("UPDATE books SET status=?,wechat='' WHERE id=?",'已求到' if action=='found' else '已撤下',i)
                sql('DELETE FROM book_contacts WHERE book=?',i)
            else:
                check(False,'求购帖不支持此操作',400)
            sql('UPDATE revisions SET id=id+1')
            return done(id=i)
        if action in ('relist','assign'):
            check(mine and b['status']=='已售出','仅卖家可处理已售出的书',409)
        elif action in ('review','receive'):
            check(b['status']=='在售' or b['buyer']==g.uid)
        else:
            check(b['status']=='在售','该书已下架',409)
        clean = []
        if action=='interest':
            check(not mine)
            check(sql("""INSERT OR IGNORE INTO book_contacts(book,uid,destination) VALUES(?,?,'')""",
                      i,g.uid).rowcount,'已登记意向',409)
            notify(sql,g.uid,owner,f"我想要《{b['title']}》。请在二手书 → 我的发布查看。")
            contact = label+'：'+b['wechat'] if b['wechat'] else '请私信卖家约定站外联系方式。'
            notify(sql,owner,g.uid,f"【二手书自动回复】《{b['title']}》 标价 ¥{b['price']/100:.2f}\n"
                   f"{contact}\n{b['method']}地址：{b['address']}\n{reminder}")
        elif action=='destination':
            check(b['method']=='配送' and sql('UPDATE book_contacts SET destination=? WHERE book=? AND uid=?',
                  field('destination',100),i,g.uid).rowcount,'请先点击我想要',403)
            notify(sql,g.uid,owner,f"《{b['title']}》的收书地址已更新，请在二手书 → 我的发布查看。")
        elif action=='receive':
            check(sql('UPDATE book_contacts SET received=1 WHERE book=? AND uid=? AND received=0',
                      i,g.uid).rowcount,'请先登记意向，勿重复确认',409)
            if b['status']=='在售':
                notify(sql,g.uid,owner,f"我已收到《{b['title']}》，请核实后在二手书 → 我的发布确认成交。")
        elif action=='sold':
            check(mine)
            sql("UPDATE books SET status='已售出' WHERE id=?",i)
            sql("UPDATE book_contacts SET destination='' WHERE book=?",i)
            sql("""INSERT INTO letters(sender,recipient,body)
                   SELECT ?,uid,? FROM book_contacts WHERE book=?""",
                owner,f"【二手书】《{b['title']}》已售出并下架，请勿再按此前的联系信息付款。",i)
        elif action=='assign':
            check(b['buyer'] is None,'已经指定买家',409)
            buyer = env['number']()
            check(one('SELECT 1 FROM book_contacts WHERE book=? AND uid=?',i,buyer),
                  '请选中实际联系过的买家',400)
            sql('UPDATE books SET buyer=? WHERE id=?',buyer,i)
            sql('DELETE FROM book_contacts WHERE book=? AND uid<>?',i,buyer)
            sql("UPDATE book_contacts SET destination='' WHERE book=?",i)
            notify(sql,owner,buyer,f"《{b['title']}》已确认成交。请在我的空间 → 待评价核实并评价。")
        elif action=='relist':
            # A fresh ID keeps late clicks and old contacts out of the new listing.
            check(one("SELECT 1 FROM book_photos WHERE book=?",i),"已经重新上架",409)
            kind, value = (kind,b['wechat']) if b['wechat'] else contact_fields()
            new_id = sql("""INSERT INTO books(owner,title,details,price,method,address,wechat,contactType)
                            SELECT owner,title,details,price,method,address,?,? FROM books WHERE id=?""",value,kind,i).lastrowid
            check(sql('UPDATE book_photos SET book=? WHERE book=?',new_id,i).rowcount,
                  '已经重新上架',409)
            sql("UPDATE books SET address='',wechat='' WHERE id=?",i)
            if not b['buyer']:
                sql('DELETE FROM book_contacts WHERE book=?',i)
                sql('DELETE FROM books WHERE id=?',i)
        elif action=='remove':
            check(mine or g.admin)
            clean = rows('SELECT key FROM book_photos WHERE book=?',i)
            sql('DELETE FROM book_photos WHERE book=?',i)
            sql('DELETE FROM book_contacts WHERE book=?',i)
            sql("UPDATE books SET status='已撤下',wechat='',address='' WHERE id=?",i)
        elif action=='review':
            check(b['buyer']==g.uid and b['stars'] is None,'仅成交买家可评价一次',403)
            stars = field('stars',1)
            check(stars in '12345','请选择星级',400)
            sql('UPDATE books SET stars=?,review=? WHERE id=?',stars,field('review',300,False),i)
        else:
            check(False,'操作无效',400)
        sql('UPDATE revisions SET id=id+1')
        result = done(id=new_id if action=='relist' else i)
        for x in clean:
            try:
                (files/x['key']).unlink(missing_ok=True)
            except OSError:
                app.logger.warning('Book photo cleanup failed for listing %s',i)
        return result
