"""Naming and year validation against an isolated catalog."""
import tempfile, os
data=tempfile.TemporaryDirectory()
os.environ['ATLAS_DATA']=data.name
assert not os.getenv('RAILWAY_PROJECT_ID') and not os.getenv('BUCKET')
import app
a,b=[app.app.test_client() for i in range(2)]
def post(c,path,expected=200,**data):
    r=c.post('/api/'+path,data=data,headers={'X-Atlas':'1'})
    assert r.status_code==expected,(r.status_code,r.data[:250])
    return r.json
def library():return b.get('/api/state').json
def item(i):return next(x for x in library()['items'] if x['id']==i)
for j,c in enumerate((a,b)):
    post(c,'register',name='测试姓名',alias='山友'+str(j),student='NAME00'+str(j),password='testingSample',internal='yes')
f=next(f for f in library()['folders'] if f.endswith('/中国地理/期末资料'))
fields=dict(title='复习提纲',rights='yes',folder=f,link='https://example.org',audience='大三',cohort='2023级')
for bad in ('','202','2024级','2024.5','0000','9999','２０２３'):
    post(a,'upload',400,**fields,materialYear=bad)
post(a,'upload',400,**dict(fields,materialYear='2025',audience='高中'))
post(a,'upload',400,**dict(fields,materialYear='2025',title='  '))
i=post(a,'upload',**fields,materialYear='2025',teacher='张老师')['id']
j=post(b,'upload',**dict(fields,link='https://example.org/second'),materialYear='2024')['id']
assert item(i)['displayTitle']=='2025年 · 中国地理 复习提纲 · 张老师'
assert item(j)['displayTitle']=='2024年 · 中国地理 复习提纲'
assert item(i)['title']==item(j)['title'] and item(i)['author']!=item(j)['author']
assert item(i)['cohort']=='2023级' and item(i)['audience']=='大三'
original=a.get('/api/item/'+str(i)).json['original']
post(a,'edit',**fields,id=i,materialYear='2026',teacher='',original=original)
post(a,'edit',409,**fields,id=i,materialYear='2025',original=original)
assert item(i)['materialYear']==2026 and not item(i)['teacher']
k=post(b,'upload',title='地理教科书',rights='yes',folder=app.SCHOOL_FOLDERS[0],link='https://example.org/book',materialYear='2024',stage='初中',schoolYear='八年级',edition='人教版',volume='上册')['id']
assert item(k)['displayTitle']=='2024年 · 人教版 八年级 上册 地理教科书'
with app.app.app_context():
    old=app.sql("insert into items(owner,title,folder,ext,link) values(1,'旧资料',?,'网盘','https://example.org')",f).lastrowid
    app.db().commit()
    app.init()
post(a,'edit',id=old,folder=f,materialYear='',title='旧资料')
assert item(old)['materialYear'] is None and item(old)['displayTitle']=='旧资料'
print('PASS years, cohorts, same titles and different authors, editing, old titles, book editions')
