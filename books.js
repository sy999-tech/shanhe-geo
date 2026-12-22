'use strict'
const bookWarning = (person='卖家') => `<div class="book-warning">${ic('shield',19)}<span>请按${person}提供的联系方式在站外交易，<strong>本站不提供交易服务。</strong>请双方核实身份和书况，谨防诈骗。</span></div>`
const bookContactNames={'微信':'微信号','QQ':'QQ 号','电话':'电话号码'}
function bookContactFields(){
 return `<div class="duo"><label>联系方式（必选）<select name="contactType" required>${opt(Object.keys(bookContactNames),'微信')}</select></label>
 <label><span id="contactLabel">微信号（必填）</span><input name="wechat" required maxlength="50" placeholder="请输入微信号"></label></div>`
}
document.addEventListener('change',e=>{
 if(e.target.name!=='contactType')return
 const kind=e.target.value, input=e.target.form.elements.wechat
 $('#contactLabel').textContent=bookContactNames[kind]+'（必填）'
 input.placeholder='请输入'+bookContactNames[kind]
 input.inputMode=kind==='QQ'?'numeric':kind==='电话'?'tel':'text'
 input.value=''
})
function bookContactText(b){
 return bookContactNames[b.contactType]+'：'+esc(b.wechat)
}
const bookPhoto = (id,n=0) => `/api/books/${id}/photo/${n}`
const bookPrice = p => '¥'+(p/100).toFixed(2).replace(/\.00$/,'')
const bookTabs = ['逛书摊','求购','我的发布','我想要的','待评价']
async function bookMarket(){
 const view=$('#view')
 if(!tab)tab=bookTabs[0]
 view.innerHTML=`<section class="band book-band"><h1>二手书集市</h1><p>让读过的书，遇见下一位读者。</p><div class="book-buttons">${btn('bookNew',ic('plus')+'发布二手书','','primary')}${btn('bookWant',ic('search')+'发布求购','','light')}</div></section>
 ${bookWarning('对方')}<div class="book-tools"><div class="tabs">${bookTabs.map(t=>btn('bookTab',t+(t==='待评价'&&S.bookPending?' · '+S.bookPending:''),t,t===tab?'active':'')).join('')}</div>
 <div class="book-filters"><input id="bookQuery" type="search" placeholder="搜索书名或昵称" aria-label="搜索书名或昵称" value="${esc(q)}"><select id="bookMethod" ${tab==='求购'?'hidden':''} aria-label="交付方式">${opt(['全部方式','自取','配送','求购'],fmt)}</select><select id="bookSort" aria-label="排序">${opt(['最新发布','价格从低到高','价格从高到低'],sort)}</select></div></div>
 <div id="bookList" aria-live="polite">正在找书…</div>`
 const list=$('#bookList')
 try{
  const {books}=await api('books')
  if(!list.isConnected)return
  function draw(){
   const items=books.filter(b=>[b.status==='在售',b.status==='求购中',b.mine,b.interested&&b.method!=='求购',b.pending][bookTabs.indexOf(tab)]&&
     (!fmt||b.method===fmt)&&(b.title+' '+b.alias).toLowerCase().includes(q.trim().toLowerCase()))
   if(sort)items.sort((a,b)=>(a.price-b.price)*(sort==='价格从低到高'?1:-1))
   list.innerHTML=items.length?`<div class="book-grid">${items.map(b=>b.method==='求购'?wantedCard(b):btn('bookDetail',`
    <div class="book-cover">${b.status==='在售'?`<img loading="lazy" src="${bookPhoto(b.id)}" alt="">`:ic('book',52)}<span>${b.pending?'待评价':b.status==='在售'?b.method:b.status}</span></div>
    <div class="book-info"><strong>${esc(b.title)}</strong><div><b>${bookPrice(b.price)}</b><small>${b.mine?b.contacts+' 人想要':b.bought?'已购':b.interested?'已联系':day(b.created)}</small></div>
    <small>${b.mine?'我发布的':esc(b.alias)}</small></div>`,b.id,'book-card')).join('')}</div>`:
    empty(q||fmt?'没有找到匹配的书':({'求购':'暂时没有求购信息，发布一本你想找的书吧','逛书摊':'书摊还空着，来发布第一本书吧','我的发布':'你还没有发布二手书','我想要的':'点过「我想要」的书会出现在这里','待评价':'暂时没有待评价的书'})[tab],
    !q&&!fmt&&tab===bookTabs[0]?btn('bookNew','发布第一本书','','link'):'')
  }
  $('#bookQuery').oninput=e=>{q=e.target.value;draw()}
  $('#bookMethod').onchange=e=>{fmt=e.target.selectedIndex?e.target.value:'';draw()}
  $('#bookSort').onchange=e=>{sort=e.target.selectedIndex?e.target.value:'';draw()}
  draw()
 }catch(e){list.innerHTML=empty(esc(e.message),btn('refresh','重试','','link'))}
}
function newBook(){
 dialog('发布二手书',`<form data-form="books">
 ${fld('标题','title','',70,true,'书名、作者、版次')}
 <label>详情<textarea required name="details" maxlength="1500" rows="4" placeholder="介绍新旧程度、笔记、缺页和随书附件等"></textarea></label>
 <label>实拍照片 · 1–4 张，首张为封面<input type="file" name="photos" accept="image/jpeg,image/png,image/webp" multiple required></label>
 <div class="book-preview" hidden></div>
 <div class="duo"><label>标价（元）<input name="price" required type="number" inputmode="decimal" min="0" max="99999.99" step=".01" placeholder="0.00"></label>
 <label>交付方式<select name="method">${opt(['自取','配送'])}</select></label></div>
 <label><span id="bookAddress">自取地址</span><input name="address" maxlength="100" required placeholder="例如图书馆南门，请填写公共地点"></label>
 ${bookContactFields()}
 <small>买家点击「我想要」后，系统会自动私信发送联系方式和地址。请勿填写宿舍门牌或私人住址，照片请避开个人信息。每张不超过 10 MB。</small>
 ${bookWarning()}${submit('确认发布')}</form>`)
 const f=modal.querySelector('form')
 f.elements.method.onchange=e=>{
  const delivery=e.target.value==='配送'
  $('#bookAddress').textContent=delivery?'配送地址或交接点':'自取地址'
  f.elements.address.placeholder=delivery?'例如东校区快递站，具体收书地址联系后确认':'例如图书馆南门，请填写公共地点'
 }
 f.elements.photos.onchange=e=>{
  const files=[...e.target.files],preview=$('.book-preview')
  preview.replaceChildren()
  const err=files.length>4?'最多选择 4 张照片':files.some(x=>x.size>10485760)?'单张照片不能超过 10 MB':''
  e.target.setCustomValidity(err)
  if(err){e.target.reportValidity();return}
  preview.hidden=!files.length
  for(const file of files){
   const img=new Image()
   img.onload=img.onerror=()=>URL.revokeObjectURL(img.src)
   img.src=URL.createObjectURL(file);img.alt='照片预览';preview.append(img)
  }
 }
}
async function bookDetail(id){
 const b=await api('books/'+id)
 if(b.method==='求购')return wantedDetail(b)
 const mine=b.owner===S.user.id,live=b.status==='在售',sold=b.status==='已售出',contact=b.contacts[0]
 const action=(a,label,cls='light')=>btn('bookChange',label,id+'/'+a,cls)
 const chat=uid=>btn('chat',ic('chat',16)+'私信',uid,'light')
 let body=`<div class="book-summary"><b>${bookPrice(b.price)}</b><span>${b.method} · ${b.status}</span>${memberLink(b.owner,b.alias)}</div>
 ${bookWarning()}`
 if(live&&!mine){
  if(!contact)body+=`<small>点击后将自动收到卖家联系方式和交付方式，卖家会收到意向提醒。此操作不锁定书籍。</small>${action('interest','我想要','primary')}`
  else{
   body+=`<div class="book-contact"><b>${b.wechat?bookContactText(b):'请先私信卖家获取站外联系方式'}</b><p>${b.method}地址：${esc(b.address)}</p><small>联系方式及交付方式已发送至「信息」。</small></div>${chat(b.owner)}`
   if(b.method==='配送')body+=`<form data-form="books/${id}/destination">${fld('收书地址（确认配送时必填，仅卖家可见）','destination',contact.destination,100,true,'请先核实身份，建议使用公共交接点')}${submit('发送收书地址')}</form>`
  }
 }
 if(mine&&live)body+=action('sold','✓ 已售出，立即下架','primary')
 if(mine&&sold&&b.photos)body+=b.wechat?action('relist','重新上架','primary'):`<form data-form="books/${id}/relist">${bookContactFields()}${submit('补充联系方式并重新上架')}</form>`
 if(mine&&sold&&!b.buyer)body+='<small>已从书摊下架。可选中实际买家发送待评价。重新上架将清空本帖意向名单。</small>'
 if(mine&&b.contacts.length){
  body+=`<h3>${b.buyer?'成交买家':'想要这本书的人'} · ${b.contacts.length}</h3>`+b.contacts.map(c=>`<div class="book-person"><span>${esc(c.alias)} · #${c.uid}${c.received?' ✓ 已收到':''}${c.destination?'<p>收书地址：'+esc(c.destination)+'</p>':''}</span>${chat(c.uid)}${sold&&!b.buyer?btn('bookAssign','选为买家',id+'/'+c.uid,'light'):''}</div>`).join('')
 }
 if(!mine&&contact&&!contact.received)body+=action('receive','✓ 我已收到书')
 if(!mine&&contact?.received)body+='<small>✓ 已确认收书</small>'
 if(sold&&b.buyer===S.user.id&&!b.stars)body+=`<form data-form="books/${id}/review"><label>评价卖家<select required name="stars"><option value="">请选择星级</option>${[5,4,3,2,1].map(n=>`<option value="${n}">${'★'.repeat(n)} · ${n} 分</option>`).join('')}</select></label><label>评价内容（选填，匿名展示）<textarea name="review" maxlength="300" placeholder="书况与描述是否一致？请勿填写个人信息"></textarea></label>${submit('提交评价')}</form>`
 if(b.stars)body+=`<p>成交评价 · ${'★'.repeat(b.stars)} ${esc(b.review)}</p>`
 if(b.photos)body+=`<div class="book-gallery">${Array.from({length:b.photos},(_,n)=>`<img src="${bookPhoto(id,n)}" alt="书籍实拍 ${n+1}">`).join('')}</div>${b.photos>1?'<small>左右滑动查看全部 '+b.photos+' 张照片</small>':''}`
 body+=`<p>${esc(b.details)}</p><small>发布于 ${day(b.created)}</small>`
 if(mine&&b.address)body+=`<p>${b.method}地址：${esc(b.address)}\n${b.wechat?bookContactText(b):'未留联系方式'}</p>`
 if(live&&b.ratings.length)body+='<h3>卖家近期评价</h3>'+b.ratings.map(r=>`<p>${'★'.repeat(r.stars)} ${esc(r.review)}</p>`).join('')
 if(live&&(mine||S.user.admin))body+=action('remove','撤下帖子并删除照片','link')
 dialog(b.title,body)
}
async function saveBook(path,data){
 const result=await api(path,data)
 const action=path.split('/').pop()
 if(['books','relist','sold'].includes(action)){reset();tab='我的发布'}
 await load()
 if(['review','remove','assign','found'].includes(action))modal.close()
 else await bookDetail(result.id)
 toast(({books:data.get?.('method')==='求购'?'求购已发布':'二手书已发布',offer:'求购者联系方式已发到「信息」',found:'已求到，求购帖已下架',interest:'联系方式及交付方式已发到「信息」',sold:'已售出，帖子已下架',relist:'已重新上架',assign:'已向买家发送待评价',review:'评价已提交',receive:'已确认收书',destination:'已发送收书地址',remove:'已撤下'})[action])
}
async function bookAction(a,v){
 if(a==='bookWant')return newWantedBook()
 if(a==='bookNew')return newBook()
 if(a==='bookDetail')return bookDetail(v)
 if(a==='bookTab'||a==='bookPending'){
  navigate('二手书');tab=v||'待评价';shell();return
 }
 if(a==='bookWithdraw'&&confirm('确认撤下这条求购？'))return saveBook('books/'+v+'/remove',{})
 if(a==='bookAssign'){
  const [id,buyer]=v.split('/')
  if(confirm('确认这位用户是实际买家？待评价将只发给该用户，确认后不可更换。'))await saveBook('books/'+id+'/assign',{id:buyer})
 }else if(a==='bookChange'){
  const msg={found:'已找到这本书，确认结束求购？',remove:'确认撤下并删除照片？此操作不可恢复。',receive:'确认已经收到这本书？',relist:'确认按原标价、联系方式和地址重新上架？旧意向不会带到新帖。'}[v.split('/')[1]]
  if(!msg||confirm(msg))await saveBook('books/'+v,{})
 }
}

function newWantedBook(){
 dialog('发布求购',`<form data-form="books">
 <input type="hidden" name="method" value="求购">
 ${fld('想买的书','title','',70,true,'例如：人文地理学（第二版）')}
 <label>期望价格（元）<input name="price" type="number" required min="0" max="99999.99" step=".01" inputmode="decimal" placeholder="0.00"></label>
 ${bookContactFields()}
 <small>登录成员点击「我有这本书」后，会看到你的联系方式并收到自动私信。请勿将联系方式写在书名或补充说明中。</small>
 <label>补充说明（选填）<textarea name="details" rows="3" maxlength="1500" placeholder="可以说明出版社、版次、书况或交接地点偏好"></textarea></label>
 ${bookWarning('对方')}${submit('确认发布求购')}</form>`)
}
function wantedCard(b){
 return btn('bookDetail',`<div class="wanted-label">${ic('book',20)} ${b.status} <small>${day(b.created)}</small></div>
 <div class="book-info"><strong>${esc(b.title)}</strong><div><b>期望 ${bookPrice(b.price)}</b></div>
 <small>${b.mine?'我发布的':esc(b.alias)}${b.interested?' · 已联系':''}</small></div>`,b.id,'book-card wanted-card')
}
function wantedDetail(b){
 const mine=b.owner===S.user.id, live=b.status==='求购中'
 let body=`<div class="book-summary"><b>期望 ${bookPrice(b.price)}</b><span>${b.status}</span>${memberLink(b.owner,b.alias)}</div>
 ${b.details?'<p>'+esc(b.details)+'</p>':''}<small>发布于 ${day(b.created)}</small>${bookWarning('求购者')}`
 if(live&&b.wechat)body+=`<div class="book-contact"><b>求购者${bookContactText(b)}</b></div>`
 if(live&&!mine){
  if(!b.wechat)body+='<small>点击后可查看求购者联系方式，系统会自动向对方发送联系意向。</small>'+btn('bookChange','我有这本书',b.id+'/offer','primary')
  body+=btn('chat',ic('chat')+'私信求购者',b.owner,'light')
 }
 if(live&&mine){
  body+=btn('bookChange','✓ 已求到，结束求购',b.id+'/found','primary')
  if(b.contacts.length)body+='<h3>有这本书的人</h3>'+b.contacts.map(c=>`<div class="book-person"><span>${esc(c.alias)}</span>${btn('chat','私信联系',c.uid,'light')}</div>`).join('')
 }
 if(live&&(mine||S.user.admin))body+=btn('bookWithdraw','撤下求购',b.id,'link')
 dialog('求购 · '+b.title,body)
}
