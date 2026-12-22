"""Local, provisional screenshot checks. No bank or wallet confirmation."""
import messages
import hashlib
import io
import os
import re
import secrets
import shutil
import subprocess
import time
import unicodedata
from datetime import datetime, timezone, timedelta
from threading import BoundedSemaphore, Lock

from flask import g, jsonify, request, send_file
from PIL import Image, ImageOps

CST = timezone(timedelta(hours=8))
TTL = 7 * 86400
MAX_BYTES = 5 * 1024 * 1024
ocr_slot = BoundedSemaphore(1)


def init(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS receipt_names(
        receipt INTEGER PRIMARY KEY REFERENCES receipts(id) ON DELETE CASCADE,
        name TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS order_sellers(
        oid INTEGER PRIMARY KEY REFERENCES orders(id) ON DELETE CASCADE, uid INTEGER NOT NULL);
    INSERT OR IGNORE INTO order_sellers SELECT o.id,i.owner FROM orders o JOIN items i ON i.id=o.item;
    CREATE TRIGGER IF NOT EXISTS capture_seller AFTER INSERT ON orders BEGIN
        INSERT INTO order_sellers SELECT new.id,owner FROM items WHERE id=new.item;
    END;
    CREATE TABLE IF NOT EXISTS payment_proofs(
        oid INTEGER PRIMARY KEY REFERENCES orders(id) ON DELETE CASCADE,
        mode TEXT NOT NULL, cents INTEGER, payee TEXT, paid_at INTEGER, suffix TEXT,
        reason TEXT NOT NULL, created INTEGER NOT NULL, image_key TEXT);
    CREATE TABLE IF NOT EXISTS used_proofs(
        digest TEXT PRIMARY KEY, ref TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS proof_attempts(uid INTEGER, created INTEGER);
    """)


def compact(s):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', s))


def parse(text, expected, cents, created, now, ref):
    lines = [compact(x) for x in text.splitlines() if compact(x)]
    body = '\n'.join(lines)
    amounts, names, times, serials = set(), set(), set(), set()
    failures = []
    if not any(re.fullmatch('(?:当前状态|交易状态|支付状态)?[:]?(?:支付成功|交易成功|转账成功|已支付|已完成|已收款|对方已收钱)',line) for line in lines):
        failures.append('未读到支付成功状态')
    if re.search('退款|已退|退回|撤销|关闭|失败|待收|未支付|未完成|处理中|已取消|未收款|待确认|待对方|等待对方', body):
        failures.append('交易状态需确认')
    for i, line in enumerate(lines):
        following = lines[i+1] if i+1 < len(lines) else ''
        if re.fullmatch(r'(?:支付金额|付款金额|转账金额|实付金额|金额):?', line):
            line += following
        m = re.fullmatch(r'(?:(?:支付成功|支付金额|付款金额|转账金额|实付金额|金额):?)?[−-]?[¥￥]?(?:人民币)?([0-9]{1,7})[.。]([0-9]{2})元?', line)
        if m:
            amounts.add(int(m[1])*100 + int(m[2]))
        elif re.search(r'[¥￥]|(?:付款|支付|实付|转账)金额',line):
            failures.append('金额不清晰')
        m = re.fullmatch(r'(?:收款(?:方|人)(?:全称|名称|昵称)?|商户(?:全称|名称)|转账给|扫二维码付款[-一]?给?|二维码收款[-一]?给?):?(.{0,64})',line)
        if m:
            name = m[1] or following
            if name and len(name)<=48:
                names.add(name)
        m = re.fullmatch(r'(?:交易单号|微信支付(?:订单号|单号|交易单号)|微信订单号|转账单号):?(.*)',line)
        if m:
            serial = m[1] or following
            if re.fullmatch('[0-9]{20,40}', serial):
                serials.add(serial)
            else:
                failures.append('交易单号不完整')
        m = re.fullmatch(r'(?:支付|付款|转账|交易)时间:?(.*)',line)
        if m:
            stamp = m[1] or following
            t = re.fullmatch(r'([0-9]{4})[-年/.]([0-9]{1,2})[-月/.]([0-9]{1,2})日?([0-9]{2}):([0-9]{2}):([0-9]{2})',stamp)
            try:
                if not t:
                    raise ValueError
                times.add(int(datetime(*map(int,t.groups()),tzinfo=CST).timestamp()))
            except ValueError:
                failures.append('时间不清晰')
        note = re.fullmatch(r'(?:付款)?备注:?([A-Fa-f0-9]{10})',line)
        if note and note[1].upper()!=ref:
            failures.append('订单备注不符')
    def single(values):
        return next(iter(values)) if len(values)==1 else None
    amount, payee, stamp, serial = map(single,(amounts,names,times,serials))
    if amount!=cents:
        failures.append('金额不符或不清晰')
    if not expected:
        failures.append('此收款码使用人工核实')
    elif payee!=compact(expected):
        failures.append('收款人不符或不清晰')
    if stamp is None or not max(created-60,now-86400)<=stamp<=now+60:
        failures.append('付款时间需核对')
    if not serial:
        failures.append('未识别唯一交易单号')
    return amount, payee, stamp, serial, '、'.join(dict.fromkeys(failures))


def recognize(image):
    buf = io.BytesIO()
    gray = ImageOps.grayscale(image)
    if gray.resize((1,1)).getpixel((0,0)) < 110:
        gray = ImageOps.invert(gray)
    gray.save(buf, 'PNG')
    result = subprocess.run(['tesseract','stdin','stdout','-l','chi_sim','--psm','6'],
        input=buf.getvalue(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        timeout=15, check=True, env={'PATH':os.environ['PATH'],'OMP_THREAD_LIMIT':'1'})
    return result.stdout.decode('utf-8',errors='replace')


def prepare(file, check):
    check(file,'请选择微信账单详情截图',400)
    raw = file.stream.read(MAX_BYTES+1)
    check(len(raw)<=MAX_BYTES,'截图不能超过 5 MB',400)
    try:
        with Image.open(io.BytesIO(raw),formats=('JPEG','PNG','WEBP')) as src:
            check(src.width*src.height<=14000000 and getattr(src,'n_frames',1)==1,
                  '请上传 1400 万像素以内的静态截图',400)
            src.thumbnail((1800,2600))
            img = ImageOps.exif_transpose(src).convert('RGB')
    except (Image.DecompressionBombError, OSError, ValueError, SyntaxError):
        check(False,'无法读取截图，请使用 PNG、JPEG 或 WebP 图片',400)
    img.info.clear()
    return img


def install(app, env):
    sql, one, rows, check, field, number, done, db = (env[k] for k in
        ('sql','one','rows','check','field','number','done','db'))
    folder = env['DATA']/'payment-images'
    folder.mkdir(mode=0o700, exist_ok=True)
    last_clean = 0
    cleanup_lock = Lock()

    @app.before_request
    def cleanup_proofs():
        nonlocal last_clean
        now = time.time()
        if now-last_clean < 1800 or not cleanup_lock.acquire(False):
            return
        try:
            for f in folder.glob('*.jpg'):
                if f.stat().st_mtime <= now-TTL:
                    f.unlink(missing_ok=True)
            last_clean = now
        except OSError:
            app.logger.warning('Receipt image cleanup deferred')
        finally:
            cleanup_lock.release()

    @app.post('/api/nickname')
    def nickname():
        alias = field('alias',24)
        student = one('select student from users where id=?',g.uid)[0]
        check(student.upper() not in compact(alias).upper() and alias.isprintable(),
              '昵称请勿包含学号或不可见字符',400)
        sql('update users set alias=? where id=?',alias,g.uid)
        return done()

    @app.get('/api/proof-settings')
    def receipt_settings():
        return jsonify(codes=rows("""select r.id,r.label,n.name from receipts r
          left join receipt_names n on n.receipt=r.id where r.uid=? and
          (r.listed or exists(select 1 from items where owner=r.uid and qr='saved:'||r.id))
          order by r.id desc""",g.uid))

    @app.post('/api/proof-settings')
    def set_receipt():
        rid, name = number(), field('payee',48,False)
        check(not name or (name.isprintable() and compact(name).strip('*＊')),
              '请填写微信账单实际显示的收款人',400)
        sql('begin immediate')
        check(one('select 1 from receipts where uid=? and id=?',g.uid,rid))
        if name:
            sql('insert or replace into receipt_names values(?,?)',rid,name)
        else:
            sql('delete from receipt_names where receipt=?',rid)
        sql('update revisions set id=id+1')
        return done()

    def available(oid, ref, follow):
        row = one("""select o.amount,o.created,i.qr,n.name,i.owner from orders o
          join items i on i.id=o.item join order_sellers s on s.oid=o.id and s.uid=i.owner
          join receipts r on i.qr='saved:'||r.id and i.owner=r.uid
          left join receipt_names n on n.receipt=r.id
          left join followups f on f.oid=o.id and f.state='due' and f.receipt=i.qr
          where o.id=? and o.buyer=? and o.ref=? and
          ((?='' and o.status='open') or (f.id=? and o.status in ('paid','confirmed')))
          and i.status='public' and o.amount=i.price and i.price>0""",oid,g.uid,ref,follow,follow)
        check(row and not env['seller_paused'](row),'订单或收款信息已变化，请刷新核对，勿重复付款',409)
        return dict(row)

    @app.post('/api/proof')
    def submit_proof():
        check(request.content_length and request.content_length<=MAX_BYTES+65536,'截图不能超过 5 MB',400)
        oid, ref = number(), field('ref',10)
        follow=field('follow',15,False)
        order = available(oid,ref,follow)
        check(shutil.disk_usage(folder).free>64*1024**2,'截图存储空间不足，请改用人工核实',503)
        check(ocr_slot.acquire(False),'正在识别其他账单，请稍后再提交，无需重新付款',429)
        try:
            sql('begin immediate')
            sql('delete from proof_attempts where created<unixepoch()-3600')
            check(one('select count(*) from proof_attempts where uid=?',g.uid)[0]<12,
                  '提交过于频繁，请稍后重试或选择人工核实',429)
            sql('insert into proof_attempts values(?,unixepoch())',g.uid)
            db().commit()
            image = prepare(request.files.get('proof'),check)
            digest = 'img:'+hashlib.sha256(str(image.size).encode()+image.tobytes()).hexdigest()
            try:
                text = recognize(image)
            except (OSError,subprocess.SubprocessError):
                text = ''
            now = int(time.time())
            amount,name,stamp,serial,reason = parse(text,order['name'],order['amount'],order['created'],now,ref)
            if not text.strip():
                reason = '未能读取截图，请上传者核对微信账单'
            sql('begin immediate')
            check(available(oid,ref,follow)==order,'收款设置已更新，请刷新核对，勿重复付款',409)
            keys = [digest]
            if serial:
                keys.append('tx:'+hashlib.sha256(serial.encode()).hexdigest())
            for key in keys:
                prev = one('select ref from used_proofs where digest=?',key)
                check(not prev or (prev[0]==ref and key!=digest),
                      '截图或交易单号已提交过，请核对原订单或申请人工核实，勿重复付款',409)
                sql('insert or ignore into used_proofs values(?,?)',key,ref)
            mode = 'review' if reason else 'auto'
            filename = secrets.token_hex(24)+'.jpg'
            dest = folder/filename
            try:
                image.save(dest,'JPEG',quality=85,optimize=True)
                if follow:
                    check(sql("""update followups set state='submitted',cents=?,payee=?,paid_at=?,
                      suffix=?,reason=?,submitted=?,image_key=? where oid=? and id=? and state='due'""",
                      amount,name,stamp,serial[-6:] if serial else None,reason,now,filename,oid,follow).rowcount)
                    messages.notify(sql,g.uid,order['owner'],'已补交付款凭证，请在微信账单核实。',oid)
                    sql('update revisions set id=id+1')
                    return done(mode='review',reason=reason)
                sql('insert or replace into payment_proofs values(?,?,?,?,?,?,?,?,?)',
                    oid,mode,amount,name,stamp,serial[-6:] if serial else None,reason,now,filename)
                sql('update orders set status=? where id=?','paid' if reason else 'confirmed',oid)
                return done(mode=mode, reason=reason)
            except Exception:
                dest.unlink(missing_ok=True)
                raise
        finally:
            ocr_slot.release()

    def record(oid):
        row = one("""select p.mode,p.cents,p.payee,p.paid_at,p.suffix,p.reason,p.created submitted,
            p.image_key from orders o join order_sellers s on s.oid=o.id
            left join payment_proofs p on p.oid=o.id
            where o.id=? and (o.buyer=? or (s.uid=? and o.status!='open'))""",oid,g.uid,g.uid)
        check(row,code=404)
        result = dict(row)
        key = result.pop('image_key')
        image = folder/key if key and result['submitted']+TTL>time.time() else None
        return result, image if image and image.is_file() else None

    @app.get('/api/proof/<int:oid>')
    def proof_info(oid):
        result, image = record(oid)
        extras=rows("""select id,cents,payee,paid_at,suffix,reason,submitted,image_key from followups
            where oid=? and submitted is not null order by id desc""",oid)
        for extra in extras:
            key=extra.pop('image_key')
            extra['hasImage']=extra['submitted']+TTL>time.time() and (folder/key).is_file()
        return jsonify(**result,hasImage=bool(image),extras=extras)

    @app.get('/api/proof/<int:oid>/extra/<int:fid>')
    def extra_image(oid,fid):
        record(oid)
        row=one("select image_key from followups where oid=? and id=? and submitted>unixepoch()-?",oid,fid,TTL)
        check(row and (folder/row[0]).is_file(),code=404)
        return send_file(folder/row[0],mimetype='image/jpeg',conditional=False,etag=False)

    @app.get('/api/proof/<int:oid>/image')
    def proof_image(oid):
        _, image = record(oid)
        check(image,code=404)
        return send_file(image,mimetype='image/jpeg',conditional=False,etag=False)

    @app.post('/api/verify-proof')
    def verify_proof():
        sql("begin immediate")
        check(sql("""update payment_proofs set mode='verified' where oid=? and mode='auto'
            and oid in (select oid from order_sellers where uid=?)""",number(),g.uid).rowcount)
        sql('update revisions set id=id+1')
        messages.finish(sql,one,number())
        return done()
