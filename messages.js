'use strict'
let mailOwner=0, peer=0, threads=[], mailRun=0, drafts={}, rechargeId=0, dismissed=''
function resetInbox(uid){
 if(mailOwner===uid)return
 mailOwner=uid;peer=rechargeId=0;threads=[];drafts={};dismissed='';mailRun++
}
function memberLink(uid,name){
 return uid&&!S.user.guest?btn('profile',esc(name),uid,'member-name'):esc(name)
}
function initials(alias){
 return `<span class="face" aria-hidden="true">${esc(Array.from(alias)[0])}</span>`
}
function badge(count){
 return `<span class="mail-count" ${count?'':'hidden'}>${count>99?'99+':count||0}</span>`
}
async function profile(uid){
 const {user,items}=await api('profile/'+uid)
 const published=items.map(it).filter(Boolean)
 dialog('个人资料',`<div class="person">${initials(user.alias)}<div><h2>${esc(user.alias)}</h2>
 <small>${user.admin?'开发者':'成员'} · ${published.length} 份公开资料</small></div>
 ${user.id===S.user.id?btn('account','账号设置','','light'):btn('chat',ic('chat',16)+'私聊',uid,'primary')}</div>
 <h3>公开上传</h3>${published.map(x=>btn('item',ic('files')+'<span>'+esc(x.displayTitle)+'</span>'+ic('more',16),x.id,'public-work')).join('')||'<small>暂无公开资料</small>'}`)
}
function openInbox(uid=0){
 modal.close();peer=Number(uid);navigate('信息');shell();window.scrollTo(0,0)
}
function inboxLayout(){
 $('#view').innerHTML=`<div class="mail-layout ${peer?'in-thread':''}">
 <section class="mail-side"><div class="flex between"><h2>信息</h2>${btn('newChat',ic('plus',16)+'发私信','','link')}</div>
 <label class="thread-search">${ic('search',17)}<input type="search" id="mail-search" aria-label="搜索会话" placeholder="搜索会话"></label>
 <div id="threads"></div></section><section class="chat-view" id="conversation"></section></div>`
 $('#mail-search').oninput=drawThreads
 refreshInbox().catch(e=>toast(e.message))
}
function mailTime(t){
 const d=new Date(t*1000)
 return d.toDateString()===new Date().toDateString()?d.toTimeString().slice(0,5):(d.getMonth()+1)+'月'+d.getDate()+'日'
}
function drawThreads(){
 if(!$('#threads'))return
 const q=$('#mail-search').value.trim().toLowerCase()
 $('#threads').innerHTML=threads.filter(t=>(t.alias+plainText(t.body)).toLowerCase().includes(q)).map(t=>
 btn('chat',`${initials(t.alias)}<span class="thread-info"><b>${esc(t.alias)}</b><small>${t.oid?'[订单] ':''}${t.sender===mailOwner?'我 · ':''}${esc(plainText(t.body))}</small></span><span class="mail-tail"><small>${mailTime(t.created)}</small>${badge(t.unread)}</span>`,t.id,'thread-row'+(t.id===peer?' current':''))).join('')||
 `<p class="hint">${q?'没有匹配的会话':'还没有私信。点击用户昵称即可发起私聊。'}</p>`
}
function bubble(m){
 const mine=m.sender===mailOwner,order=m.oid&&S.orders.find(x=>x.id===m.oid)
 const pay=order&&!order.seller&&order.followState==='due'
 return `<div class="bubble-row ${mine?'outgoing':''}" data-mid="${m.id}">
 <div class="bubble">${order?btn(pay?'repay':'paymentRecord',ic('files',16)+esc(order.ref)+(pay?' · 去补缴':' · 订单详情'),order.id,'letter-order'):''}<p>${richText(m.body)}</p></div>
 <small>${new Date(m.created*1000).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false})}</small></div>`
}
function olderButton(data){
 return data.more?btn('older','查看更早的信息',data.messages[0].id,'link earlier'):''
}
function drawThread(data,force){
 const el=$('#conversation')
 if(!data){
  el.innerHTML=`<div class="no-thread">${ic('chat',40)}<h2>选择一个会话</h2><p>和同学交流资料，或核对订单信息。</p>${btn('newChat','发起私聊','','light')}</div>`
  return
 }
 const u=data.user
 if(!$('#letters')||el.dataset.peer!=peer||el.dataset.suspended!=u.suspended){
  el.dataset.peer=peer;el.dataset.suspended=u.suspended
  el.innerHTML=`<div class="chat-bar">${btn('inbox','‹ 信息','','link back-thread')}${initials(u.alias)}${memberLink(u.id,u.alias)}
  ${btn('profile','个人资料',u.id,'link')}</div>
  <div id="letters" role="log" aria-label="聊天记录">${olderButton(data)}</div>
  ${u.suspended?'<p class="hint">对方账号当前不可用</p>':`<form id="composer" data-form="message" data-id="${u.id}">
  ${writing('私信内容','body',drafts[u.id]||'',1200,true,'给 '+u.alias+' 发信息…',2,false)}
  <div class="flex between"><small>Enter 发送 · Shift + Enter 换行</small>${submit('发送','arrow')}</div></form>`}`
  const input=$('#composer textarea')
  if(input){
   input.oninput=()=>{drafts[u.id]=encodedText(input)}
   input.onkeydown=e=>{
    if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&innerWidth>720){
     e.preventDefault()
     if(!input.form.querySelector('[type=submit]').disabled)input.form.requestSubmit()
    }
   }
  }
  force=true
 }
 const log=$('#letters')
 el.querySelector('.chat-bar .member-name').textContent=u.alias
 for(const action of log.querySelectorAll('.letter-order')){
  const order=S.orders.find(o=>o.id==action.dataset.v)
  if(!order)continue
  const due=order.followState==='due'&&!order.seller
  action.dataset.act=due?'repay':'paymentRecord'
  action.innerHTML=ic('files',16)+esc(order.ref)+(due?' · 去补缴':' · 订单详情')
 }
 const bottom=log.scrollHeight-log.clientHeight-log.scrollTop<60
 const last=Number(log.querySelector('.bubble-row:last-of-type')?.dataset.mid||0)
 const fresh=data.messages.filter(m=>m.id>last)
 if(last&&fresh.length===50)log.innerHTML=olderButton(data)
 if(last&&fresh.length&&data.messages[0].id>last&&data.more)log.innerHTML=olderButton(data)
 log.insertAdjacentHTML('beforeend',fresh.map(bubble).join(''))
 if(!data.messages.length)log.innerHTML='<small class="chat-start">这是你们的第一次对话。请勿在私信中发送密码或付款截图。</small>'
 if(fresh.length)log.querySelector('.chat-start')?.remove()
 if(force||bottom)log.scrollTop=log.scrollHeight
}
async function olderLetters(before){
 const uid=peer,log=$('#letters')
 const data=await api('thread/'+uid+'?before='+before)
 if(uid!==peer||log!==$('#letters')||mailOwner!==data.owner)return
 const h=log.scrollHeight
 log.querySelector('.earlier')?.remove()
 log.insertAdjacentHTML('afterbegin',olderButton(data)+data.messages.map(bubble).join(''))
 log.scrollTop+=log.scrollHeight-h
}
function inboxLabel(count){
 return count?'信息，'+count+' 条未读':'信息'
}
function updateUnread(mail){
 S.mail=mail
 const entry=$('.mail-entry')
 if(entry){
  entry.title=inboxLabel(mail.unread)
  entry.setAttribute('aria-label',entry.title)
  entry.querySelector('.mail-count').outerHTML=badge(mail.unread)
 }
}
async function refreshInbox(force=false){
 const run=++mailRun,id=peer
 const [list,data]=await Promise.all([api('inbox'),id?api('thread/'+id):null])
 if(run!==mailRun||page!=='信息'||list.owner!==mailOwner||(data&&data.owner!==mailOwner))return
 threads=list.threads;drawThreads();drawThread(data,force)
 const incoming=data?.messages.filter(m=>m.sender===id&&!m.seen).at(-1)
 if(incoming&&document.visibilityState==='visible'&&!modal.open){
  const res=await api('read-mail',{id:incoming.id})
  if(run!==mailRun||page!=='信息')return
  const t=threads.find(t=>t.id===id)
  if(t)t.unread=0
  drawThreads();updateUnread({...res.mail,latest:S.mail.latest})
 }
}
async function sendLetter(form,data){
 const uid=Number(form.dataset.id),owner=mailOwner
 if(!String(data.get('body')).trim())throw Error('请填写私信内容')
 const input=form.querySelector('textarea')
 input.readOnly=true
 try{
  await api('message',data)
  if(owner!==mailOwner)return
  delete drafts[uid];input.value='';paintPreview(input)
  if(page==='信息'&&uid===peer){await refreshInbox(true);input.focus()}
 }finally{input.readOnly=false}
}
async function searchMember(data){
 const {users}=await api('find-member',data)
 if(!$('#member-results'))return
 $('#member-results').innerHTML=users.map(u=>`<div class="person">${initials(u.alias)}${memberLink(u.id,u.alias)}${btn('chat','私聊',u.id,'light')}</div>`).join('')||'<p class="hint">没有找到其他同名成员，请检查完整昵称。</p>'
}
function newChat(){
 dialog('发私信',`<form data-form="find-member">${fld('对方的完整昵称','alias','',24)}${submit('查找成员')}</form><div id="member-results"></div>`)
}


function sellerReminder(manual=false){
 if(page!=='我的空间'||tab!=='收款核实'||modal.open)return
 const key='shanhe-check-bills-'+S.user.id
 if(!manual){
  try{
   if(Date.now()-Number(localStorage.getItem(key))<7*86400000)return
   localStorage.setItem(key,Date.now())
  }catch{}
 }
 const count=S.orders.filter(o=>o.seller&&!o.deleted&&(o.proofMode==='auto'||o.status==='paid')).length
 dialog('请定期核对微信到账',`<p>${count?'有 '+count+' 笔订单尚未核实。':''}建议每周打开微信账单，逐笔核对金额、时间和交易单号。截图解锁后仍可能未到账。</p>
 <p>如查不到款项，请打开「付款记录」私聊买家。确认需要补缴后，再发送订单提醒。已扣款的买家可以补交凭证。</p>
 <small>本设备每隔 7 天，在你下次进入收款核实时提醒。</small>${btn('close','知道了，去核对','','primary')}`)
}
function askPayment(id){
 const o=S.orders.find(x=>x.id==id&&x.seller)
 if(!o)return
 dialog('未到账 · 联系付款人',`<p>${esc(o.buyerName)} · ${esc(o.title)}<br>订单 ${esc(o.ref)} · ${money(o.amount)}</p>
 <p class="notice">发送后对方会收到订单私信，并在登录时看到红色提醒。请先核对微信账单，普通询问可直接私聊。</p>
 <form data-form="request-payment" data-id="${o.id}">
 ${area('给付款人的说明','body','你好，我暂时没有查到这笔款项，请核对微信账单。如果已扣款，请补交凭证或联系我，请勿重复支付。',300,true)}
 <div class="flex between">${btn('chat','仅私聊',o.buyer,'link')}${submit('发送补缴提醒')}</div></form>`)
}
function dueOrders(){
 return (S.orders||[]).filter(o=>!o.seller&&o.followState==='due'&&!o.deleted)
}
function dueBanner(){
 if(page==='补缴'||S.user.guest)return ''
 const due=dueOrders()
 if(!due.length||dismissed===due.map(o=>o.followId).join(','))return ''
 return `<div class="payment-alert" role="alert"><div class="wrap">
 ${ic('shield',22)}<div><b>${due.length} 笔付款待核对</b><span>收款人暂未查到款项。已扣款请补交凭证，切勿重复付款。</span></div>
 ${btn('repay','去补缴',due[0].id,'alert-go')}${btn('dismissDue',ic('close',17),'','icon','稍后在我的订单中查看')}</div></div>`
}
function openRepay(id){
 modal.close();rechargeId=Number(id);navigate('补缴');shell();window.scrollTo(0,0)
}
function repayment(){
 const o=S.orders.find(x=>x.id===rechargeId&&!x.seller)
 const due=dueOrders()
 const el=$('#view')
 if(!o||o.followState!=='due'){
  el.innerHTML=`<section class="repay-done">${ic('shield',34)}<h2>${o?.followState==='submitted'?'已补交凭证，资料已解锁':'该提醒已结束'}</h2><p>请勿重复付款。</p>
  <div class="flex">${btn('myOrders','查看我的订单','','light')}${due.length?btn('repay','下一笔待核对订单',due[0].id,'primary'):''}</div></section>`
  return
 }
 el.innerHTML=`<section class="repay-page"><div class="flex between"><h2>核对付款与补缴</h2>${btn('myOrders','我的订单','','link')}</div>
 ${due.length>1?`<label>选择待核对订单<select id="due-switch">${due.map(d=>`<option value="${d.id}" ${d.id===o.id?'selected':''}>${esc(d.title)} · ${esc(d.ref)}</option>`).join('')}</select></label>`:''}
 <div class="repay-grid"><section><h3>${esc(o.title)}</h3><p class="hint">订单 ${esc(o.ref)} · ${money(o.amount)}</p>
 <div class="flex">${memberLink(o.sellerId,o.sellerName)}${btn('chat','私聊收款人',o.sellerId,'link')}</div>
 <p class="follow-note">${richText(o.followNote)}</p>${btn('paymentRecord','查看原付款记录',o.id,'link')}
 </section><section><h3>先检查微信账单</h3><p>已扣款请直接补交账单详情，或私聊收款人。请勿向私信中的其他收款码转账。</p>
 ${o.payable?`<details class="repay-code"><summary>确认未扣款，展开原订单收款码</summary>
 <p>扫码支付 ${money(o.amount)}，备注 ${esc(o.ref)}</p><img class="qr" src="/qr/${o.item}?ref=${esc(o.ref)}" alt="原订单微信收款码"></details>
 <form data-form="proof" data-id="${o.id}" data-item="${o.item}">
 <input type="hidden" name="ref" value="${esc(o.ref)}"><input type="hidden" name="follow" value="${o.followId}">
 <label>补交微信账单截图 · 最多 5 MB<input name="proof" type="file" required accept="image/png,image/jpeg,image/webp"></label>
 <small>请保留金额、收款人、付款时间、交易单号和交易状态，裁掉其他私人信息。截图仅买卖双方可查看，保留 7 天。提交后即可获取资料，收款人后续对账。</small>
 ${submit('提交补缴凭证')}</form>`:'<p class="notice">订单当前无法收款，请勿转账。请联系收款人或客服。</p>'}
 </section></div></section>`
 if($('#due-switch'))$('#due-switch').onchange=e=>openRepay(e.target.value)
}
function extraBills(o,extras,stamp){
 return (extras||[]).map(r=>`<section class="extra-bill"><h3>补交凭证 · ${stamp(r.submitted)}</h3>
 <p>${r.cents==null?'金额未识别':'¥'+(r.cents/100).toFixed(2)} · ${esc(r.payee||'收款人未识别')} · ${stamp(r.paid_at)} · ${r.suffix?'尾号 '+esc(r.suffix):'单号未识别'}</p>
 ${r.reason?'<small>'+esc(r.reason)+'</small>':''}
 ${r.hasImage?`<details><summary>查看补交截图</summary><img class="bill-image" src="/api/proof/${o.id}/extra/${r.id}" alt="补交凭证"></details>`:'<small>截图已过期或不可用</small>'}</section>`).join('')
}
