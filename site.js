'use strict'
const $=s=>document.querySelector(s), root=$('#app'), modal=$('#modal')
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const paths={
 broadcast:'M3 9v6h4l12 4V5L7 9H3ZM7 9v6m-2 0 1 5h3l-1-5m13-6q2 3 0 6',
 user:'M20 21v-2a8 6 0 0 0-16 0v2M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0',
 lock:'M6 10h12q2 0 2 2v7q0 2-2 2H6q-2 0-2-2v-7q0-2 2-2M8 10V7a4 4 0 1 1 8 0v3M12 14v3',
 eye:'M2 12Q12-4 22 12 12 28 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',hide:'M3 3l18 18M4 7 2 12q7 10 15 6M8 6q8-4 14 6l-2 3',
 arrow:'M4 12h16m-6-6 6 6-6 6',more:'m9 6 6 6-6 6',down:'m6 9 6 6 6-6',
 book:'M12 6Q6 3 2 5v14q5-2 10 1 5-3 10-1V5q-4-2-10 1v14',
 map:'M2 5l7-3 6 3 7-3v17l-7 3-6-3-7 3V5M9 2v17M15 5v17',
 folder:'M2 7V5q0-1 1-1h6l2 3h10q1 0 1 1v10q0 2-2 2H4q-2 0-2-2V7ZM2 10h20',
 grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 files:'M6 3h8l5 5v13H6zM14 3v6h5M9 13h7M9 17h5',
 upload:'M12 15V3m-5 5 5-5 5 5M3 15v4q0 2 2 2h14q2 0 2-2v-4',
 dl:'M12 3v12m-5-5 5 5 5-5M3 15v4q0 2 2 2h14q2 0 2-2v-4',
 close:'M5 5l14 14M19 5 5 19',plus:'M5 12h14M12 5v14',
 search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6',
 mark:'M6 4q0-1 1-1h10q1 0 1 1v17l-6-4-6 4z',
 chat:'M3 5q0-2 2-2h14q2 0 2 2v11q0 2-2 2h-9l-6 4v-4q-1 0-1-2zM8 9h8m-8 4h4',
 compass:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M16 7l-2 7-6 3 2-7z',
 shield:'M12 2Q9 5 4 5v7q0 6 8 10 8-4 8-10V5q-5 0-8-3M8 12l3 3 5-6',
 edit:'M4 16l13-13 4 4-13 13-5 1zM14 6l4 4',exit:'M10 3H4v18h6m-1-9h13m-5-5 5 5-5 5',
 tune:'M3 7h3m5 0h10M3 17h10m5 0h3M11 7a2.5 2.5 0 1 0-5 0 2.5 2.5 0 0 0 5 0M18 17a2.5 2.5 0 1 0-5 0 2.5 2.5 0 0 0 5 0',
 link:'M10 13a5 5 0 0 1 1-6l3-3a5 5 0 0 1 7 7l-3 3m-4-3a5 5 0 0 1-1 6l-3 3a5 5 0 0 1-7-7l3-3',
 mountain:'M2 20 9 7l3 5 4-8 7 16zM6 13l3 1 2-3m3-3 3 2 1-2',
}
const ic=(n,w=19)=>`<svg aria-hidden="true" width="${w}" height="${w}" viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[n]}"/></svg>`
let S,page='资料库',path='',tab='',q='',fmt='',cost='',sort='',more=30,reg=false,scene=0,timer
const roots=['教学资源','学科课程','教务资料'], money=p=>p?'¥'+(p/100).toFixed(2):'免费'
const day=t=>new Date(t*1000).toLocaleDateString('zh-CN'),size=n=>n?(n>1048576?(n/1048576).toFixed(1)+' MB':Math.ceil(n/1024)+' KB'):''
const btn=(a,label,v='',cls='plain',title='')=>`<button type="button" class="${cls}" data-act="${a}" data-v="${esc(v)}" ${title?'aria-label="'+esc(title)+'" title="'+esc(title)+'"':''}>${label}</button>`
const submit=(s,icon='')=>`<button class="primary" type="submit">${s}${icon?ic(icon):''}</button>`
const opt=(arr,val)=>arr.map(x=>`<option ${x===val?'selected':''}>${esc(x)}</option>`).join('')
const fld=(label,name,value='',max=140,req=true,placeholder='',type='text')=>`<label>${label}<input type="${type}" name="${name}" value="${esc(value)}" maxlength="${max}" ${req?'required':''} placeholder="${esc(placeholder)}"></label>`
const area=writing
const logo=()=>`<div class="logo"><img width="42" height="42" src="/static/mark.svg" alt=""><strong>${esc(S.settings.brand)}</strong></div>`
function toast(s){const t=$('#toast'); (modal.open?modal:document.body).append(t);t.textContent=s;t.classList.add('show');clearTimeout(timer);timer=setTimeout(()=>t.classList.remove('show'),3300)}
modal.onclose=()=>{
 document.body.append($('#toast'),$('#connection'))
 if(!modal.open&&(modal.querySelector('#memberProfile')||modal.querySelector('#directory'))){
  memberQuery=null;modal.replaceChildren()
 }
}
function dialog(title,body){
 delete modal.dataset.target;delete modal.dataset.id
 document.body.append($('#toast'),$('#connection'));modal.innerHTML=`<div class="modalhead"><h2>${esc(title)}</h2>${btn('close',ic('close'),'','icon','关闭')}</div><div class="modalbody">${body}</div>`
 if(!modal.open)modal.showModal();modal.scrollTop=0
}
async function api(url,data){
 const res=await fetch('/api/'+url,data?{method:'POST',headers:{'X-Atlas':'1'},body:data instanceof FormData?data:new URLSearchParams(data)}:{})
 const j=await res.json()
 if(!res.ok){if(res.status===401&&S?.user){modal.close();await load()}throw Error(j.error||'操作未完成')}
 return j
}
const cohorts=['2023级','2024级','2025级','2026级']
let materialFilter='',subject='',year='',group='',course='',teacher='',kind=''
function reset(){schoolFilter={};materialFilter=subject=year=kind=group=course=teacher=path=q=fmt=cost=sort=tab='';more=30}
let loading=0, epoch=0, pendingUpdate=false, syncing=false
async function load(){
 const req=++epoch
 loading++
 let next
 try{next=await api('state')}finally{loading--}
 if(req!==epoch)return
 S=next;if((S.user?.id||0)!==pushOwner)readDevice();resetInbox(S.user?.id||0);document.title=S.settings.brand+' · 地理资料库';document.body.dataset.theme=S.settings.theme
 if(!S.user){modal.close();page='资料库';reset();auth();showRecoveryLink();return}
 shell();showRecoveryLink();checkPaymentAlerts()
}
let popupTimer, popupVisible=null, popupMemory={};
function schedulePopup(){
  clearTimeout(popupTimer);
  popupTimer=setTimeout(()=>{
    const message=S?.settings?.popup_notice;
    if(!S?.user || modal.open || (typeof recoveryPending!=='undefined' && recoveryPending))return;
    if(showPointsInvite() || !message || page==='公告栏')return;
    const key='shanhe-popup-'+(S.user.id||'guest');
    let seen=popupMemory[key];
    try{seen=localStorage.getItem(key)||seen}catch(e){}
    if(seen===message)return;
    popupVisible={key,message};
    dialog('公告提醒',`<p class="popup-message">${richText(message)}</p><div class="flex">${btn('close','我知道了','','primary')}</div>`);
  },pointsInviteFor==null?700:180);
}
modal.addEventListener('close',()=>{
  if(popupVisible){
    popupMemory[popupVisible.key]=popupVisible.message;
    try{localStorage.setItem(popupVisible.key,popupVisible.message)}catch(e){}
    popupVisible=null;
  }
  schedulePopup();
});

const notes=[['冰川河谷','冰川沿山谷运动时，侵蚀谷底和谷壁，留下宽底陡壁的 U 形谷。'],['辫状河流','泥沙在河道中不断堆积，水流遇到沙洲分开又汇合，从高处看就像一条条发辫。'],['山地垂直带谱','从山脚到山顶，气温和水分条件随海拔变化，森林、草甸和冰雪依次出现。']]
const internalNote='本站暂仅供北京师范大学学生使用。请尊重知识产权，资料仅供校内学习阅读，严禁外传！'
function notifyKey(){
 return 'shanhe-pay-notify-'+S.user.id
}
function optedIn(){
 if(!S?.user||S.user.guest)return false
 try{return localStorage.getItem(notifyKey())==='on'&&pushState!=='active'}catch{return false}
}
function goToReceipts(){
 if(!S?.user||S.user.guest)return
 if(modal.open||dirty()){toast('请先完成当前操作，再进入我的空间核实收款。');return}
 navigate('我的空间');tab='收款核实'
 load().then(()=>sellerReminder()).catch(err=>toast(err.message))
}
let checkingAlerts=false
async function checkPaymentAlerts(){
 if(checkingAlerts||!optedIn()||!('Notification' in window)||Notification.permission!=='granted')return
 checkingAlerts=true
 const key=notifyKey()
 try{
  const r=await fetch('/api/payment-alerts',{cache:'no-store',signal:AbortSignal.timeout(10000)})
  if(!r.ok)return
  const {uid,pending}=await r.json()
  if(!optedIn()||uid!==S.user.id||key!==notifyKey())return
  const seen=JSON.parse(localStorage.getItem(key+'-seen')||'[]')
  const changed=pending.some(id=>!seen.includes(id))
  if(changed){
   const title='山河集 · 收款待核实'
   const options={body:'有新付款记录，请在微信中核对实际到账。',tag:key,icon:'/static/mark.svg'}
   try{
    const notice=new Notification(title,options)
    notice.onclick=()=>{window.focus();notice.close();goToReceipts()}
   }catch{
    if(!('serviceWorker' in navigator))throw Error()
    const registration=await appWorker
    if(!registration.active)return
    if(!optedIn()||key!==notifyKey())return
    await registration.showNotification(title,options)
   }
  }
  localStorage.setItem(key+'-seen',JSON.stringify(pending))
 }catch{}finally{checkingAlerts=false}
}
setInterval(checkPaymentAlerts,15000)
window.addEventListener('focus',checkPaymentAlerts)
if('serviceWorker' in navigator)navigator.serviceWorker.addEventListener('message',e=>{
 if(e.data==='payment-alert')goToReceipts()
})

function rightsReminder(fresh=false){
 if(!S?.user)return
 queuePointsInvite(fresh)
 schedulePopup()
 if(modal.open)return
 if(S.muted){
  openFeedbackLink()
  if(!modal.open)openPushRoute()
  if(!modal.open&&!S.user.guest){
   try{
    const offered=notifyKey()+'-offered'
    if(!optedIn()&&!localStorage.getItem(offered)){
     localStorage.setItem(offered,'1')
     dialog('系统通知',reminderControl()+btn('close','继续浏览','','primary'))
    }
   }catch{}
  }
  return
 }
 if(!S.user.guest)try{localStorage.setItem(notifyKey()+'-offered','1')}catch{}
 dialog('校内使用与知识产权保护',`<div class="rights"><div class="stamp">${ic('shield',34)}</div><h3>本站暂仅供北京师范大学学生使用</h3><p>请尊重作者和授课教师的知识产权。资料仅供校内学习阅读，<strong>严禁外传！</strong></p><p>请勿转发文件或网盘链接、公开转载或转售。</p><p class="legal">一经发现资料外传，我们将直接联系授课教师和资料上传者，并启动法律程序。</p>${reminderControl()}<div class="flex between">${S.user.guest?'':btn('mute','不再提醒','','link')}${btn('close','我已知悉','','primary')}</div></div>`)
}
function auth(){
 root.innerHTML=`<main class="gate ${reg?'signup':''}">
 <div class="mast">${logo()}<p>${esc(S.settings.subtitle)}</p>${signature()}</div>
 <section class="paper">
 <div class="tabs">${['登录','注册'].map((s,i)=>btn('auth',s,i,+reg===i?'active':'')).join('')}</div>
 <h1>${reg?'创建账号':'欢迎回来'}</h1>
 <div class="internal">${ic('shield',19)}<span>本站暂仅供北京师范大学学生使用。<br>请尊重知识产权，资料仅供校内学习阅读，<strong>严禁外传！</strong></span></div>
 <form data-form="${reg?'register':'login'}">
 ${reg?`<div class="duo">${fld('姓名','name','',40,true,'真实姓名')}${fld('昵称（选填）','alias','',24,false,'对外展示')}</div>`:''}
 <label>学号<span class="withicon">${ic('user')}<input name="student" autocomplete="username" required minlength="4" maxlength="32" placeholder="请输入学号"></span></label>
 <label>密码<span class="withicon">${ic('lock')}<input type="password" name="password" required minlength="8" maxlength="128" autocomplete="${reg?'new':'current'}-password" placeholder="${reg?'至少 8 位字符':'请输入密码'}">${btn('eye',ic('eye'),'','icon','显示密码')}</span></label>
 ${reg?'<label class="check"><input type="checkbox" name="internal" value="yes" required>我确认是北师大学生，承诺不外传资料，同意平台保存姓名、学号及注册和最近登录时间，用于账号管理。普通成员的互动仅显示昵称。</label>':'<label class="check"><input type="checkbox" name="remember">保持登录 14 天</label>'}
 ${submit(reg?'注册并进入':'登录','arrow')}<button type="button" class="link" data-recovery="request">忘记密码？</button>
 </form><div class="small center">${reg?'已有账号？':'还没有账号？'} ${btn('auth',reg?'返回登录':'立即注册',reg?0:1,'link')}</div>
 ${btn('guest','游客浏览','','link')}${installLink()}<p class="small">游客只能浏览，不能上传或下载资料</p>
</section>
 <div class="fieldnote">${btn('note',ic('compass',25)+'<span>地貌手记</span><i></i>'+notes[scene][0]+ic('more',16))}</div></main>`
}
const it=i=>S.items.find(x=>x.id==i)
const pendingReceipts=()=>S.orders.filter(o=>o.seller&&!o.deleted&&(o.followState==='submitted'||o.status==='paid'&&!o.followState)).length
const pending=()=>(S.bookPending||0)+S.items.filter(x=>x.mine&&x.reason).length+(S.unread||0)+pendingReceipts()
function signature(){
 return S.settings.credit?'<small class="signature">2023级地理科学'+esc(S.settings.credit)+'</small>':''
}
function byline(x){
 const source=x.curator&&x.author&&x.author!==x.curator?x.author+' · ':''
 return source+'由'+(x.curator||x.author||'资料库')+'整理'
}
const boardHash='#announcements', bookHash='#books'
function boardLink(label='站点公告'){
 return `<a class="board-jump" href="${boardHash}">${ic('broadcast',19)}<strong>${label}</strong>${ic('more',14)}</a>`
}
function announcementText(body){
 const url='https://shanhe-geo-production.up.railway.app/install'
 return richText(body).replace(url,'<a class="link" href="/install">下载安装指南 '+ic('arrow',15)+'</a>')
}
function board(){
 const news=S.announcements||[], admin=S.user.admin
 $('#view').innerHTML=`<section class="board-title band">
 <h1>公告栏</h1><p>山河集的功能更新与使用提醒</p>
 ${admin?btn('editNews',ic('plus',17)+'发布公告','','primary'):''}</section>
 <div class="board-body">
 <section aria-label="公告列表">
 ${news.map((n,i)=>`<article class="dispatch">
 <div class="dispatch-meta">${!i?'<b>最新公告</b>':'<span>往期公告</span>'}<time>${day(n.created)}</time></div>
 <h2>${esc(n.title)}</h2>${n.body?`<p>${announcementText(n.body)}</p>`:''}
 <div class="dispatch-foot"><small>${esc(S.settings.brand)}${S.settings.credit?' · '+esc(S.settings.credit):''}</small>
 ${admin?`<div class="flex">${btn('editNews',ic('edit',15)+'编辑',n.id,'link')}${btn('removeNews','撤下',n.id,'link')}</div>`:''}</div>
 </article>`).join('')||empty('暂时没有公告')}
 </section>
 <section class="board-guide"><h2>常用入口</h2>
 ${S.user.guest?'':btn('goReceipts',ic('shield')+'收款核实'+ic('more',16),'','board-tool')}
 <a class="board-tool" href="#feedback" data-act="feedback">${ic('chat',19)}问题反馈${ic('arrow',16)}</a>
 ${btn('about',ic('shield')+'资料使用说明'+ic('more',16),'','board-tool')}
 ${btn('recoveryGuide',ic('lock')+'如何找回密码'+ic('more',16),'','board-tool')}
 <small>目前网站由作者一人运营，回复可能不及时，敬请谅解。</small></section></div>`
}
function editNews(id){
 const n=S.announcements.find(x=>x.id==id)
 if(id&&!n)return toast('该公告已撤下')
 dialog(n?'编辑公告':'发布公告',`<form data-form="announcement" data-id="${n?.id||''}">
 <input type="hidden" name="action" value="${n?'edit':'add'}">
 <input type="hidden" name="version" value="${n?.version||''}">
 ${fld('公告标题','title',n?.title,100,true,'例如　v1.3 · 新增实习岗位')}
 ${area('正文','body',n?.body,3000)}
 <small>最新公告会同步显示在首页，所有成员和游客均可阅读。</small>
 ${submit(n?'保存修改':'发布公告')}</form>`)
}
function navigate(pageName){
 const hash=pageName==='公告栏'?boardHash:pageName==='二手书'?bookHash:''
 if(hash!==location.hash&&(hash||[boardHash,bookHash].includes(location.hash)))history.pushState(null,'',hash||location.pathname+location.search)
 reset();page=pageName
}
window.addEventListener('hashchange',()=>{
 if(!S?.user)return
 if([bookHash,boardHash].includes(location.hash)||(!location.hash&&['公告栏','二手书'].includes(page))){
   reset();page=location.hash===boardHash?'公告栏':'资料库'
   shell();window.scrollTo(0,0)
 }
})
function shell(){
 if(location.hash===boardHash)page='公告栏'
 if(location.hash===bookHash&&!S.user.guest)page='二手书'
 const admin=S.user.admin
 const names=['资料库','公告栏','互助社区',...(S.user.guest?[]:['二手书','我的空间']),...(admin?['开发者']:[])]
 root.innerHTML=`<header><div class="wrap top">${logo()}<nav>${names.map(n=>btn('page',n+(n==='我的空间'&&pending()?' · '+pending():''),n,n===page?'active':'')).join('')}</nav>
 <div class="actions">${S.user.guest?'':btn('inbox',ic('chat',24)+badge(S.mail.unread),'','mail-entry',inboxLabel(S.mail.unread))}${S.user.guest?'':btn('upload',ic('upload',17)+'上传资料','','primary')}${S.user.guest?btn('logout','退出游客','','link'):btn('account',esc([...S.user.alias][0]),'','avatar','账号与退出')}</div></div></header>${dueBanner()}
 <main class="wrap main">${page==='资料库'&&S.settings.notice?`<section class="bulletin">${boardLink()}<p>${esc(S.settings.notice.split('\n')[0])}</p><a class="link" href="#feedback" data-act="feedback">问题反馈 ${ic('arrow',15)}</a></section>`:''}<div id="view"></div></main>
 <footer class="wrap">${installLink()}${ic('mountain')}${esc(S.settings.brand)} · ${esc(S.settings.subtitle)}${btn('contact','开发者信息','','link')}${btn('support','客服与反馈','','link')}${btn('donate','打赏开发者','','link')}${btn('about','资料使用说明','','link')}</footer>`
 if(page==='资料库'||page==='我的空间')library()
 else if(page==='信息')inboxLayout()
 else if(page==='补缴')repayment()
 else if(page==='公告栏')board()
 else if(page==='互助社区')community()
 else if(page==='二手书'&&!S.user.guest)bookMarket()
 else developer()
 schedulePopup()
}
function band(title,sub,action=''){
 return `<section class="band"><h1>${esc(title)}</h1><p>${esc(sub)}${page==='资料库'?signature():''}</p>${action}</section>`
}
function search(){return `<div class="search">${ic('search',21)}<input type="search" id="query" value="${esc(q)}" aria-label="搜索" placeholder="${page==='互助社区'?'搜索社区需求':'搜索资料、课程、教师或作者'}">${btn('clear',ic('close',16),'','icon','清空搜索')}</div>`}
const under=(f,p)=>!p||f===p||f.startsWith(p+'/')
function children(p){
 if(!p)return roots.filter(n=>S.folders.some(f=>under(f,n)))
 const start=p?p+'/':''
 return [...new Set(S.folders.filter(f=>f.startsWith(start)).map(f=>f.slice(start.length).split('/')[0]))]
}
function homeTip(){
 return `<div class="home-tip">
 <svg class="tea" aria-hidden="true" width="62" height="62" viewBox="0 0 72 72" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
 <ellipse cx="33" cy="58" rx="27" ry="4" fill="#e2c49a" stroke="none"/>
 <path d="M18 25h33v15c0 11-6 15-16 15h-2c-10 0-15-6-15-16Z" fill="#fff9e9"/>
 <path d="M51 29c16-5 14 15 0 15M13 56h44M25 19c3-4-5-5-1-10m11 10c5-6-6-6-1-13m10 13c5-5-4-6 0-9"/>
 <path d="M19 42l9-9 6 6 6-8 10 11v2q-3 11-16 11-12 0-15-11Z" fill="#417961"/>
 <path d="M21 45l7-7 3 3m2 3 7-8 5 6" stroke="#e5f2db" stroke-width="1.6"/>
 <circle cx="35" cy="31" r="2.8" stroke="none" fill="#d97346"/></svg>
 <span class="tip-copy"><b>支持山河集</b><span>感谢你支持资料整理与网站维护</span></span>
 <div class="tip-buttons"><button type="button" class="tip-action rank-open" data-act="ranking"><svg aria-hidden="true" width="16" height="16" viewBox="0 0 16 16" fill="currentColor"><path d="M1 7h4v8H1zM6 1h4v14H6zM11 5h4v10h-4z"/></svg>下载排行</button>
 <button type="button" class="tip-action" data-act="donate"><svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M12 21 3.5 12.6C-2.4 6.7 5.8-1.5 12 5.1c6.2-6.6 14.4 1.6 8.5 7.5Z"/></svg>微信打赏</button></div>
 </div>`
}
let rankRoot='',rankKind=''
function downloadBoard(items){
 const visible=items.filter(x=>x.status==='public')
 const pool=visible.filter(x=>!rankRoot||x.folder.split('/')[0]===rankRoot)
 const kindOf=x=>x.folder.split('/').at(-1)
 const types=rankRoot?[...new Set(pool.map(kindOf))]:[]
 if(!types.includes(rankKind))rankKind=''
 const top=pool.filter(x=>x.downloads>0&&(!rankKind||kindOf(x)===rankKind)).sort((a,b)=>b.downloads-a.downloads||b.id-a.id).slice(0,20)
 const tabs=(action,values,current,all)=>`<div class="rank-tabs">${['',...values].map(v=>btn(action,esc(v||all),v,v===current?'primary':'light')).join('')}</div>`
 dialog('资料下载排行榜',`${tabs('rankRoot',roots,rankRoot,'总榜')}
 ${types.length?tabs('rankKind',types,rankKind,'全部类型'):''}
 <div class="flex between"><strong>累计下载 · 前 20 名</strong>${rankRoot?btn('rankLibrary','进入'+rankRoot+' →',rankRoot,'link'):''}${btn('rankRefresh','刷新榜单','','link')}</div>
 <div class="rank-list">${top.map((x,i)=>btn('rankDetail',`<b>${String(i+1).padStart(2,'0')}</b><span>${esc(x.displayTitle||x.title)}<small>${esc(x.folder.split('/').slice(-2).join(' / '))} · ${esc(x.author)} · ${esc(x.ext)}</small></span><strong>${x.downloads} 次</strong>`,x.id,'rank-row')).join('')||'<p>这个分类还没有下载记录。</p>'}</div>
 <p>从榜单上线起统计站内下载，不含上传者本人和网盘外链。</p>`)
}
function library(){
 const home=page==='资料库'
 if(!home&&!tab)tab=S.items.some(x=>x.reason&&x.mine)?'我的上传':'我的收藏'
 const mine=['我的收藏','我的上传','我的订单','收款核实','我的需求','我的积分']
 $('#view').innerHTML=band(home?'地理资料库':S.user.alias,home?S.settings.subtitle:`${S.user.admin?'开发者':'成员'} · ${S.items.filter(x=>x.mine).length} 份上传，${S.items.filter(x=>x.marked).length} 份收藏`,home?search()+homeTip():btn('account',ic('user')+'账号设置','','light'))+
 `<div class="layout"><aside>${tab==="我的积分"&&!home?"":pointShortcut()}<h3>${home?'资料目录':'我的空间'}</h3>
 ${home?[['','全部资料','grid'],...roots.map((s,i)=>[s,s,['book','map','files'][i]])].map(([v,n,icon])=>btn('path',ic(icon)+n+'<small>'+S.items.filter(x=>under(x.folder,v)&&x.status!=='hidden').length+'</small>',v,(!v&&!path||v&&under(path,v))?'active':'')).join(''):btn('bookPending',ic('book')+'二手书 · 待评价'+badge(S.bookPending),'','book-pending')+mine.map((n,i)=>btn('tab',ic(['mark','upload','files','shield','chat','compass'][i])+n+(i===3&&pendingReceipts()?' ('+pendingReceipts()+')':''),n,n===tab?'active':'')).join('')}
 ${home?`<div class="sidebottom">${btn('plan',ic('compass')+'培养方案'+ic('more',14))}${btn('about',ic('shield')+'分享须知'+ic('more',14))}</div>`:''}</aside>
 <section class="results" id="results"></section></div>`
 renderList()
}
const schoolLabels={stage:'学段',schoolYear:'年级',edition:'版本',volume:'册次'}
let schoolFilter={}
const inSchool=f=>S.schoolFolders.includes(f)
function schoolInfo(x){
 return inSchool(x.folder)?['地理',...Object.keys(schoolLabels).map(k=>x[k])].filter(Boolean).join(' · '):''
}
function schoolChoices(key,stage){
 if(key==='stage')return Object.keys(S.school)
 return S.school[stage]?S.school[stage][key]:[...new Set(Object.values(S.school).flatMap(s=>s[key]))]
}
function schoolPanel(){
 const fields=Object.entries(schoolLabels).map(([key,label])=>{
  const opts=['',...schoolChoices(key,schoolFilter.stage)]
  if(S.items.some(x=>x.folder===path&&!x[key]))opts.push('未标注')
  return `<div class="school-line"><span>${label}</span><div role="group" aria-label="${label}">${opts.map(v=>`<button type="button" data-act="schoolFilter" data-field="${key}" data-v="${esc(v)}" aria-pressed="${(schoolFilter[key]||'')===v}">${esc(v||'全部')}</button>`).join('')}</div></div>`
 }).join('')
 return `<section class="school-panel"><div class="flex between"><h3>${ic('book',18)} 地理</h3><div class="flex">${S.schoolFolders.map((f,i)=>btn('schoolPath',i?'教学 PPT':'教材与教参',f,path===f?'active':'')).join('')}</div>${btn('clearSchool','重置','','link')}</div>${fields}</section>`
}
function schoolForm(folder,initial){
 const box=$('#schoolForm')
 const active=inSchool(folder)
 box.disabled=box.hidden=!active
 if(!active||box.children.length)return
 const show=selected=>{
  const stage=selected.stage||''
  box.innerHTML='<legend>地理教材信息</legend>'+Object.entries(schoolLabels).map(([key,label])=>{
   const isStage=key==='stage'
   const choices=schoolChoices(key,stage)
   const current=choices.includes(selected[key])?selected[key]:''
   return `<label>${label}<select name="${key}" ${isStage?'required':!stage?'disabled':''}><option value="">${isStage?'请选择学段':'未标注'}</option>${opt(choices,current)}</select></label>`
  }).join('')
  box.querySelector('[name=stage]').onchange=e=>show({stage:e.target.value})
 }
 show(initial)
}

function renderList(){
 const el=$('#results'),home=page==='资料库'
 if(!home&&tab==='我的积分'){wallet(el);return}
 if(!home&&tab==='我的需求'){el.innerHTML=postList(S.posts.filter(p=>p.mine));return}
 if(!home&&['我的订单','收款核实'].includes(tab)){el.innerHTML=orders();return}
 const parts=path?path.split('/'):[]
 const trail=home?[btn('path','全部资料'),...parts.map((n,i)=>btn('path',esc(n),parts.slice(0,i+1).join('/')))].join(ic('more',15)):esc(tab)
 const subs=home&&path&&!q?children(path):[]
 let list=S.items.filter(x=>home?x.status!=='hidden'&&under(x.folder,path):tab==='我的上传'?x.mine:x.marked)
 const academic=home&&(!path||under(path,'学科课程'))
 let filters=''
 if(academic){
  const courseOf=x=>x.folder.startsWith('学科课程/')&&!x.folder.endsWith('待补充培养方案')?x.folder.split('/').at(-2):''
  const distinct=a=>[...new Set(a.filter(Boolean))].sort((a,b)=>a.localeCompare(b,'zh'))
  const groupOf=x=>courseOf(x)?x.folder.split('/')[1]:''
  const categoryOf=x=>courseOf(x)&&x.folder.split('/').length===5?x.folder.split('/')[2]:''
  const places=S.folders.filter(f=>under(f,path)&&f.startsWith('学科课程/')&&!f.endsWith('待补充培养方案')).map(folder=>({folder}))
  const groups=[...new Set(places.map(groupOf).filter(Boolean))]
  if(!groups.includes(group))group=''
  if(group)list=list.filter(x=>groupOf(x)===group)
  const categories=group?distinct(places.filter(x=>groupOf(x)===group).map(categoryOf)):[]
  if(!categories.includes(subject))subject=''
  if(subject)list=list.filter(x=>categoryOf(x)===subject)
  const courses=group?distinct(places.filter(x=>groupOf(x)===group&&(!subject||categoryOf(x)===subject)).map(courseOf)):[]
  if(!courses.includes(course))course=''
  if(course)list=list.filter(x=>courseOf(x)===course)
  const baseKinds=['PPT','期末资料','教材','数据','其他资料']
  const types=[...new Set([...baseKinds,...places.filter(y=>(!group||groupOf(y)===group)&&(!subject||categoryOf(y)===subject)&&(!course||courseOf(y)===course)).map(y=>y.folder.split('/').at(-1)).filter(v=>v!=='待补充培养方案')])]
  if(!types.includes(kind))kind=''
  const teachers=distinct(list.map(x=>x.teacher))
  if(teacher!=='未标注教师'&&!teachers.includes(teacher))teacher=''
  if(teacher)list=list.filter(x=>teacher==='未标注教师'?!x.teacher:x.teacher===teacher)
  if(kind)list=list.filter(x=>courseOf(x)&&x.folder.split('/').at(-1)===kind)
  filters=`<div class="facets"><label>课程大类<select id="group" aria-label="课程大类"><option value="">全部大类</option>${opt(groups,group)}</select></label><label>课程类别<select id="subject" ${categories.length?'':'disabled'}><option value="">全部类别</option>${opt(categories,subject)}</select></label><label>具体课程<select id="course" aria-label="具体课程" ${group?'':'disabled'}><option value="">${group?'全部课程':'请先选大类'}</option>${opt(courses,course)}</select></label><label>授课教师<select id="teacher" aria-label="授课教师"><option value="">全部教师</option>${opt([...teachers,'未标注教师'],teacher)}</select></label><label>资料类型<select id="kind" aria-label="资料类型"><option value="">全部类别</option>${opt(types,kind)}</select></label>${btn('resetFilters','重置','','link')}</div>`
 }
 if(home&&inSchool(path)){
  filters=schoolPanel()
  list=list.filter(x=>Object.entries(schoolFilter).every(([key,val])=>!val||(x[key]||'未标注')===val))
 }else if(home){
  if(year)list=list.filter(x=>x.cohort===year||(!x.cohort&&year==='不限年级'))
  const years='<label>适用入学年级<select id="cohort"><option value="">全部年级</option>'+opt([...cohorts,'不限年级'],year)+'</select></label>'
  filters=filters?filters.replace('<div class="facets">','<div class="facets">'+years):'<div class="facets">'+years+'</div>'
 }
 if(home){
  const available=[...new Set(S.items.filter(x=>x.status!=='hidden'&&under(x.folder,path)&&x.materialYear).map(x=>x.materialYear))].sort((a,b)=>b-a)
  const choices=available.map(n=>n+'年').concat('未标注')
  if(!choices.includes(materialFilter))materialFilter=''
  const select='<label>资料年份<select id="materialFilter"><option value="">全部年份</option>'+opt(choices,materialFilter)+'</select></label>'
  filters=filters.includes('class="facets"')?filters.replace('<div class="facets">','<div class="facets">'+select):filters+'<div class="facets">'+select+'</div>'
  if(materialFilter)list=list.filter(x=>(x.materialYear?x.materialYear+'年':'未标注')===materialFilter)
 }
 if(q)list=list.filter(x=>[x.displayTitle,x.folder,byline(x),x.teacher,x.audience,x.cohort,schoolInfo(x)].join(' ').toLowerCase().includes(q.toLowerCase().trim()))
 if(fmt&&fmt!=='全部格式')list=list.filter(x=>x.ext==='ZIP'?(fmt==='PPT'?x.folder.endsWith('/PPT')||x.folder.includes('PPT 课件/'):fmt==='数据'&&x.folder.endsWith('/数据')):({'数据':['CSV','XLSX','GEOJSON','ZIP'],'文档':['DOCX','DOC'],'PPT':['PPT','PPTX'],'图片':['JPG','JPEG','PNG','WEBP','GIF','BMP','TIF','TIFF','AVIF'],'链接':['网盘','官网']}[fmt]||[fmt]).includes(x.ext))
 if(cost&&cost!=='全部价格')list=list.filter(x=>!!x.price===(cost==='付费'))
 const effectiveSort=sort||(home&&(course||path.startsWith('学科课程/'))?'年份从新到旧':'最新发布')
 if(effectiveSort==='年份从新到旧')list.sort((a,b)=>(b.materialYear||0)-(a.materialYear||0))
 if(sort==='按名称')list.sort((a,b)=>a.title.localeCompare(b.title,'zh'))
 if(sort==='评论最多')list.sort((a,b)=>b.comments-a.comments)
 if(sort==='最近更新')list.sort((a,b)=>b.updated-a.updated)
 el.innerHTML=`<div class="trail">${trail}</div>
 ${path.endsWith('待补充培养方案')?'<p class="notice">这个年级和方向的正式课程表尚未录入，未套用其他年级的分类。</p>':''}
 ${!home?btn('support','客服与问题反馈','','link'):''}
 ${!home&&S.items.some(x=>x.mine&&(stale(x)||x.errors))?'<p class="notice">有资料收到报错，或网盘链接即将到期、已到期或超过 30 天未更新。请进入「我的上传」核对。</p>':''}
 ${filters}
 ${subs.length&&(!group||parts.length>=2)&&(!subject||parts.length>=3)&&!course&&!teacher&&!kind?`<div class="subgrid">${subs.map(n=>{let p=path+'/'+n;return btn('path',ic('folder',20)+esc(n)+'<small>'+S.items.filter(x=>x.status!=='hidden'&&under(x.folder,p)).length+'</small>',p)}).join('')}</div>`:''}
 ${path==='学科课程'?'<p class="hint">按课程大类、课程类别和课程查找。不同年级共用课程目录，培养方案按年级与方向单独归档。</p>':''}
 <div class="tools"><span>共 ${list.length} 份</span><select aria-label="资料格式" id="fmt">${opt(['全部格式','PPT','文档','PDF','图片','数据','链接'],fmt)}</select><select aria-label="价格" id="cost">${opt(['全部价格','免费','付费'],cost)}</select><select aria-label="排序" id="sort">${opt(['最新发布','年份从新到旧','最近更新','按名称','评论最多'],effectiveSort)}</select></div>
 ${list.slice(0,more).map(row).join('')||empty(q||fmt&&fmt!=='全部格式'||cost&&cost!=='全部价格'?'没有匹配的资料，试试其他筛选条件。':home?'这里还没有资料，欢迎上传第一份。':'这里暂时没有资料。',home?btn('upload','上传资料','','link'):btn('page','浏览资料库','资料库','link'))}
 ${list.length>more?btn('more','加载更多 '+ic('down',16),'','loadmore'):''}`
}
const empty=(s,b='')=>`<div class="empty">${ic('mountain',42)}<p>${s}</p>${b}</div>`
const stale=x=>x.ext==='网盘'&&(Date.now()/1000-x.updated>2592000||!!x.linkExpiry&&Date.parse(x.linkExpiry+'T00:00:00+08:00')<=Date.now()+604800000)
function row(x){
 const typ=x.ext,category=typ==='PDF'?'red':typ.startsWith('PPT')?'orange':typ.startsWith('DOC')?'blue':'green'
 const info=[schoolInfo(x)||x.audience,x.cohort,x.folder.split('/').slice(-2).join(' / '),!x.materialYear&&x.teacher?'授课教师 '+x.teacher:'',byline(x),typ,size(x.size)].filter(Boolean).join('　·　')
 return `<article class="row">${btn('item',`<span class="fileicon ${category}">${ic(['网盘','官网'].includes(typ)?'link':'files',23)}</span><span class="meta"><b>${esc(x.displayTitle)}</b><small>${esc(info)}</small>${x.reason?'<em>已退回 · '+richText(x.reason)+'</em>':x.status!=='public'?'<em>'+(x.status==='private'?'仅开发者可见 · 待核对':'已下架')+'</em>':''}${stale(x)?'<em>请核对链接有效期</em>':''}${x.errors?'<em>有报错</em>':''}</span><span class="count">${ic('chat',16)}${x.comments}</span><strong class="price ${x.price?'paid':''}">${money(x.price)}</strong>`,x.id,'file')}${btn('mark',ic('mark'),x.id,'icon '+(x.marked?'marked':''),x.marked?'取消收藏':'收藏')}</article>`
}
function community(){
 $('#view').innerHTML=band('互助社区','发布资料需求，也可以给同学提供线索。',search())+`<div class="flex between section"><h2>资料需求</h2>${btn('postNew',ic('plus')+'发布需求','','primary')}</div><div id="posts"></div>`
 filterPosts()
}
function filterPosts(){$('#posts').innerHTML=postList(S.posts.filter(p=>(p.title+p.author+plainText(p.body)).toLowerCase().includes(q.toLowerCase().trim())))}
function postList(a){
 return a.map(p=>`<article class="entry">${btn('post',esc(p.title),p.id,'title')}<p>${richText(p.body,180)}</p><small>${p.solved?'已解决':'寻找中'} · ${memberLink(p.owner,p.author)} · ${day(p.created)} · ${p.comments} 条回复</small></article>`).join('')||empty(q?'没有找到相关需求。':'还没有需求，在这里说说你要找的资料。',btn('postNew','发布需求','','link'))
}
function developer(){
 if(!S.user.admin)return
 const c=S.settings,a=S.items.filter(x=>x.status==='private'),b=S.items.filter(x=>x.errors||x.status==='hidden')
 $('#view').innerHTML=band('开发者工作台','调整站点外观与课程目录，管理资料与价格。','<div class="flex ops-actions">'+btn('operations','运营管理','','primary')+btn('bulkPricing','批量定价','','light')+'</div>')+
 `${memberSummaryBar()}<div class="admin"><section><h2>站点设置</h2><button type="button" class="light" data-recovery="review">密码找回申请</button><form data-form="settings">${fld('站名','brand',c.brand,8)}${fld('副标题','subtitle',c.subtitle,30)}<label>主题色<select name="theme">${opt(['松柏','海蓝','赭石'],c.theme)}</select></label>${boardLink('管理公告栏')+area('弹窗提醒（留空关闭）','popup_notice',c.popup_notice||'',500)}${submit('保存更改')}</form></section>
 <section><h2>站点管理</h2><p>上传后直接发布。在资料详情中可以编辑、退回修改、下架或删除。</p>
 <div class="flex">${btn('contact','开发者信息','','light')}${btn('support','客服反馈 · '+S.unread+' 待回复','','light')}${btn('donate','打赏设置','','light')}${btn('backupInfo','数据备份','','light')+btn('duplicates','资料查重','','light')}</div>
 ${S.bindKey?btn('ownerLink','绑定线上开发者账号','','light'):''}
 ${a.length?btn('review','本地资料 '+ic('arrow'),'', 'light'):''}
 <h2>新增课程</h2><form data-form="course">
 <label>课程大类<input name="group" required maxlength="40" list="majors" placeholder="选择或输入大类"></label>
 <datalist id="majors">${opt(children('学科课程').filter(v=>v!=='拓展与补充'))}</datalist>
 <label>课程类别<input name="category" required maxlength="40" list="subjects" placeholder="选择或自定义类别"></label>
 <datalist id="subjects"></datalist>
 ${fld('课程名称','courseName','',40,true,'填写具体课程')}
 <small>自动建立 PPT、期末资料、教材、数据和其他资料。新增后全站同步。</small>
 ${submit('添加课程')}</form>
 <h2>新建文件夹</h2><form data-form="folder"><label>所属栏目<select name="root">${opt(roots)}</select></label>
 ${fld('下级路径，用 / 分隔','foldername','',160,true,'例如　PPT 课件/公开课')}
 ${submit('新建目录')}</form></section></div>
 <h2>报错与已下架资料</h2>${b.map(row).join('')||empty('暂时没有待处理的资料。')}`
 refreshMemberStats()
}
function review(){dialog('核对本地资料',`<p class="hint">尚未对其他账号开放。请核对文件内容和分享权限。</p>${S.items.filter(x=>x.status==='private').map(row).join('')||empty('没有待核对资料。')}`)}
function account(){
 dialog('账号设置',`<h2>${esc(S.user.alias)}</h2>${reminderControl()}${btn('wallet',ic('compass')+'我的积分 · '+pointsText(S.points.balance),'','light')}<p>${S.user.admin?'开发者 · 可修改站点与管理资料':'普通成员 · 仅昵称对其他用户可见'}</p><form class="profile-name" data-form="nickname">${fld('公开昵称','alias',S.user.alias,24)}<small>昵称显示在评论、社区和订单中。请勿填写学号。修改昵称不影响登录和微信收款设置。</small>${submit('保存昵称')}</form><hr><form data-form="password">${fld('原密码','old','',128,true,'','password')}${fld('新密码','password','',128,true,'至少 8 位字符','password')}${submit('修改密码')}</form><p class="hint">修改密码后原恢复码失效，请重新生成并保存。</p><button type="button" class="link" data-recovery="bind">生成恢复码</button><hr>${S.claimable?btn('claim','绑定线上开发者','','link'):''}${btn('support','客服与问题反馈','','link')}${btn('donate','打赏开发者','','link')}${btn('receiptBook','我的收款码','','light')}${btn('logout',ic('exit')+'退出登录','','link')}`)
}
function newReceipt(){
 return `<label>微信收款码图片 · 限 5 MB<input type="file" required name="qr" accept="image/png,image/jpeg,image/webp"></label>
 ${fld('收款码名称（选填）','qrLabel','',32,false,'例如　我的微信')}
 <small>仅上传微信收款码，切勿上传付款条码。保存后可在「账号设置 → 我的收款码」管理。</small>`
}
function receiptBook(){
 const saved=S.receipts.filter(r=>r.value!=='tip')
 dialog('我的收款码',`${btn('proofSettings','收款人比对设置','','light')}<p class="hint">上传一次，发布或编辑收费资料时就可以直接选用。</p>
 ${saved.map(r=>`<div class="receipt-row"><img src="${esc(r.url)}" alt="微信收款码"><b>${esc(r.label)}</b>${btn('removeReceipt','移除',r.value.slice(6),'link')}</div>`).join('')}
 ${S.receipts.some(r=>r.value==='tip')?'<small>你的开发者打赏码也可以直接选用。请在打赏设置中管理。</small>':''}
 <form data-form="receipt"><input type="hidden" name="action" value="add">${newReceipt()}${submit('保存收款码')}</form>`)
}
async function bulkPricing(){
 const catalog=await api('bulk-pricing')
 S.receipts=catalog.receipts
 const items=catalog.items,category=x=>x.folder.split('/').at(-1)
 const kinds=[...new Set(['期末资料',...items.map(category)])]
 dialog('批量定价',`<form data-form="bulk-pricing" id="bulkForm">
 <div class="bulk-filters"><label>资料类型<select id="bulkKind"><option value="">全部类型</option>${opt(kinds,'期末资料')}</select></label>
 <label>当前价格<select id="bulkCost"><option value="">全部价格</option><option value="free">仅免费</option><option value="paid">仅收费</option></select></label></div>
 <input type="search" id="bulkSearch" aria-label="筛选资料" placeholder="输入课程、目录或资料名称">
 <div class="flex between"><label class="check"><input type="checkbox" id="bulkAll">全选筛选结果</label><strong id="bulkCount" aria-live="polite"></strong></div>
 <div id="bulkList"></div>
 <small>仅限已上架的本人及资料库资料。灰色条目不可选。更换筛选条件会重新全选当前结果。</small>
 ${payments({id:'bulk'})}
 <small>新价格按每份资料计算。改价或换码后，未付款订单需重新生成，已解锁用户仍可访问。</small>
 ${submit('核对并应用')}</form>`)
 const form=$('#bulkForm'),all=$('#bulkAll'),list=$('#bulkList'),submitButton=form.querySelector('[type=submit]')
 const chosen=()=>[...list.querySelectorAll('input:checked:not(:disabled)')]
 function count(){
  const n=chosen().length,total=list.querySelectorAll('input:not(:disabled)').length
  all.checked=n>0&&n===total;all.indeterminate=n>0&&n<total;all.disabled=!total
  $('#bulkCount').textContent='已选 '+n+' / '+total+' 份可改'
  submitButton.disabled=!n
 }
 function filter(){
  const kind=$('#bulkKind').value,cost=$('#bulkCost').value,term=$('#bulkSearch').value.trim().toLowerCase()
  const visible=items.filter(x=>(!kind||category(x)===kind)&&(!cost||!!x.price===(cost==='paid'))&&(x.folder+' '+x.title).toLowerCase().includes(term))
  list.innerHTML=visible.map(x=>`<label class="bulk-row"><input type="checkbox" value="${x.id}" data-version="${x.version||''}" ${x.reason?'disabled':'checked'}><span>${esc(x.title)}<small>${esc(x.folder.replaceAll('/',' › '))}</small></span><b>${esc(x.reason||money(x.price))}</b></label>`).join('')||'<p>没有符合条件的已上架资料</p>'
  list.scrollTop=0;count()
 }
 all.onchange=()=>{list.querySelectorAll('input:not(:disabled)').forEach(el=>el.checked=all.checked);count()}
 list.onchange=count
 $('#bulkKind').onchange=$('#bulkCost').onchange=$('#bulkSearch').oninput=filter
 form.querySelector('input[name="charge"][value="paid"]').checked=true
 showPaymentFields();filter()
 form.onsubmit=e=>{
  e.preventDefault()
  const selection=chosen()
  const paid=form.elements.charge.value==='paid'
  const price=paid?'每份 ¥'+Number(form.elements.price.value).toFixed(2):'免费'
  const label=paid?'\n收款码　'+form.elements.qrChoice.selectedOptions[0].textContent:''
  if(!selection.length||!confirm('将所选 '+selection.length+' 份资料统一设为'+price+label+'\n确认后会同步更新，是否继续？')){
   e.stopPropagation();return
  }
  form.dataset.selection=JSON.stringify(Object.fromEntries(selection.map(el=>[el.value,el.dataset.version])))
 }
}

function payments(x={}){
 const saved=S.receipts||[],paid=!!x.price,editing=!!x.id
 const options=[...(paid?[{value:'keep',label:'沿用此资料当前收款码',url:'/qr/'+x.id}]:[]),...saved,{value:'new',label:'上传新收款码'}]
 const first=options[0]
 return `<section class="sale">
 <div class="flex between"><h3>分享方式</h3><div class="radios"><label><input type="radio" name="charge" ${paid?'':'checked'} value="free">免费共享</label><label><input name="charge" type="radio" ${paid?'checked':''} value="paid">收费资料</label></div></div>
 <fieldset id="paybox" ${paid?'':'hidden disabled'}>
 <small>买家也可使用积分兑换。每 1 元对应 100 积分，每笔兑换你固定获得 1 积分，不能提现。</small>
 <small>买家提交未重复的图片即可解锁。系统无法确认到账，请在「我的空间 → 收款核实」对照微信账单，必要时发起补缴。</small>
 <label>价格（元）<input type="number" name="price" min="0.10" max="200" step="0.01" required placeholder="0.10 至 200.00" value="${paid?(x.price/100).toFixed(2):''}"></label>
 <label>微信收款码<select name="qrChoice">${options.map(r=>`<option value="${esc(r.value)}" data-image="${esc(r.url||'')}">${esc(r.label)}</option>`).join('')}</select></label>
 <div id="qrSample" class="receipt-row" ${first.url?'':'hidden'}><img ${first.url&&paid?'src="'+esc(first.url)+'"':''} alt="所选收款码"><small>请确认收款人。买家标记付款后，到「我的空间 → 收款核实」核对到账。</small></div>
 <fieldset id="freshQR" ${first.url?'hidden disabled':''}>${newReceipt()}</fieldset>
 ${editing&&!paid?'<label class="check"><input name="saleRights" type="checkbox" value="yes" required>我有权收费分享所选资料。</label>':''}
 </fieldset>
 ${paid?'<small>修改价格或收款码后，未付款订单需重新生成。已解锁的用户仍可访问。</small>':''}
 </section>
 ${editing?'':'<label class="check"><input type="checkbox" name="rights" value="yes" required>我有权分享或出售此资料，已排除个人作业、隐私信息和未授权内容。</label>'}`
}
function showPaymentFields(){
 const paid=$('[name=charge]:checked').value==='paid'
 $('#paybox').hidden=$('#paybox').disabled=!paid
 const src=$('[name=qrChoice]').selectedOptions[0].dataset.image
 $('#freshQR').disabled=$('#freshQR').hidden=!!src
 $('#qrSample').hidden=!src
 if(paid&&src)$('#qrSample img').src=src
 else $('#qrSample img').removeAttribute('src')
}
async function showPDF(id){
 const reader=$('#pdfReader')
 if(!reader||modal.dataset.id!==String(id))return
 const control=$('[data-act=previewPDF]')
 if(!control.dataset.caption)control.dataset.caption=control.innerHTML
 if(!reader.hidden){reader.hidden=true;control.innerHTML=control.dataset.caption;return}
 control.textContent='收起预览'
 reader.hidden=false
 if(reader.querySelector('img'))return
 reader.textContent='正在生成站内预览…'
 try{
  const response=await fetch('/preview/'+id,{cache:'no-store'})
  if(!response.ok)throw Error((await response.json()).error)
  const {pages}=await response.json()
  if(!reader.isConnected||!modal.open)return
  reader.innerHTML=`<small>仅供校内阅读 · 请勿外传</small>`+pages.slice(0,2).map((page,j)=>`<figure><img draggable="false" src="data:image/jpeg;base64,${page}" alt="资料第 ${j+1} 页"><figcaption>第 ${j+1} 页</figcaption></figure>`).join('')
  reader.oncontextmenu=e=>e.preventDefault()
 }catch(err){reader.textContent=err.message||'预览生成失败，请稍后重试。'}
}
function namingGuide(folder){
 const p=folder.split('/'),kind=p.at(-1)
 const course=p[0]==='学科课程'
 if(inSchool(folder))return kind==='教材与教参'
  ?['出版年份','地理教科书','填写书名或教参名称。版本、年级和册次在下一步选好后自动加入标题。']
  :['授课年份','第三章 中国的水资源','填写章节和课题。下一步再选教材版本、年级和册次。']
 if(folder.startsWith('教务资料/培养方案/'))return ['修订年份',p.at(-1)+'培养方案','填写方案名称，入学年级沿用所选目录。']
 if(kind==='教材')return ['出版年份',p.at(-2)+'（第 3 版）','按书名和版次填写，出版社可写在资料说明里。']
 if(course){
  const example=({'期末资料':'期末复习提纲','PPT':'春季学期全套课件','数据':'气象观测数据及说明','其他资料':'野外实习手册'})[kind]||kind
  return ['开课年份',example,'按实际开课年份填写，跨年课程填开课时的年份。课程名「'+p.at(-2)+'」会自动补入。']
 }
 if(kind==='课程标准')return ['发布年份','普通高中地理课程标准（修订版）','填写学段、学科和标准名称。']
 return ['资料年份',({'PPT 模板':'等高线主题教学模板','综测':'综合测评实施细则','联系方式':'学院教务联系方式'})[kind]||kind+'使用指南','填资料对应的年份和主题，年份和教师无需写入名称。']
}
function updateNameSample(){
 const form=$('#resourceForm')
 if(!form)return
 const {folder,title,teacher,materialYear}=form.elements
 const f=folder.value
 if(!f)return
 const parts=f.split('/')
 const [label,example,hint]=namingGuide(f)
 $('#materialLabel').textContent=label
 title.placeholder='例如　'+example
 $('#namingHint').textContent=hint
 let name=title.value.trim()||example
 if(materialYear.value||form.dataset.form==='upload'){
  if(parts[0]==='学科课程'&&!name.includes(parts.at(-2)))name=parts.at(-2)+' '+name
  if(inSchool(f)){
   const labels=['edition','schoolYear','volume'].map(k=>form.elements[k]?.value).filter(v=>v&&!name.includes(v))
   if(labels.length)name=labels.join(' ')+' '+name
  }
  name=[materialYear.value?materialYear.value+'年':'年份',name,teacher.value.trim()].filter(Boolean).join(' · ')
 }
 $('#sampleTitle').textContent=name
 $('#sampleLabel').textContent=title.value.trim()?'显示预览':'命名示例'
}
function uploadFields(x,targetYear){
 const editing=!!x.id
 const credit=editing?byline(x):'由'+(S.user.admin&&S.settings.credit||S.user.alias)+'整理'
 const step=(i,title)=>`<h3 class="upload-step"><span>0${i}</span>${title}</h3>`
 return `<section>${step(1,'选择栏目')}
 <div id="uploadRoots" role="group" aria-label="栏目">${children('').map((k,i)=>`<label><input required type="radio" name="column" value="${esc(k)}"><span>${ic(['book','map','files'][i],17)}${esc(k)}</span></label>`).join('')}</div></section>
 <section>${step(2,'细化栏目')}
 <div id="folderPicker"></div>
 <label id="customWrap" hidden>自定义类别（选填）<input name="custom" maxlength="24" placeholder="例如　实验指导、真题解析"></label>
 <small id="folderTrail"></small><input type="hidden" id="folderValue" name="folder">
 <p id="zipGuide" class="hint" hidden></p></section>
 <section>${step(3,'规范命名')}
 <fieldset id="nameFields">
 <div class="name-grid"><label><span id="materialLabel">资料年份</span><input name="materialYear" type="number" inputmode="numeric" min="1900" max="${S.yearLimit}" step="1" ${!editing||x.materialYear?'required':''} placeholder="${editing&&!x.materialYear?'未标注':String(S.yearLimit-1)}" value="${esc(x.materialYear||'')}"></label>
 ${fld('资料名称','title',x.title,250,true,'填写资料主题')}
 ${fld('授课教师（选填）','teacher',x.teacher,70,false,'教师姓名')}</div>
 <small id="namingHint"></small>
 ${editing&&!x.materialYear?'<small>旧资料年份不明可留空，留空保留原标题。</small>':''}
 </fieldset></section>
 <section>${step(4,'适用学段')}
 <fieldset id="stageFields">
 <fieldset id="schoolForm" disabled hidden></fieldset>
 <div class="duo" id="academicRange">
 <label id="audienceField">适用学段<select name="audience"></select></label>
 <label id="yrField">适用入学年级（选填）<select name="cohort"><option value="">不限年级</option>${opt(cohorts,targetYear)}</select></label>
 </div><small id="planRange" hidden></small>
 </fieldset></section>
 <div class="sample-name" hidden><small id="sampleLabel">显示预览</small><b id="sampleTitle"></b><small>${esc(credit)}</small></div>
 <div id="chooseFirst">选好具体分类后，即可继续填写并上传。</div>`
}

function write(x={},d={}){
 const editing=!!x.id
 let f=editing?(x.folder||''):path||''
 if(!editing&&group&&(!path||under(path,'学科课程'))){
  const found=S.folders.filter(v=>under(v,path)&&v.startsWith('学科课程/')&&v.split('/')[1]===group&&(!subject||v.split('/')[2]===subject)&&(!course||v.split('/').at(-2)===course)&&(!kind||v.split('/').at(-1)===kind))
  if(found.length){
   const parts=found[0].split('/')
   while(parts.length>1&&!found.every(v=>under(v,parts.join('/'))))parts.pop()
   if(parts.length>f.split('/').length)f=parts.join('/')
  }
 }
 const targetYear=editing?x.cohort:year
 dialog(editing?'编辑资料':'上传资料',`<form id="resourceForm" data-form="${editing?'edit':'upload'}" data-id="${x.id||''}">
 ${editing?'<input type="hidden" name="original" value="'+esc(d.original)+'">':''}
 ${editing&&x.mine&&x.reason?`<div class="notice">退回原因　${richText(x.reason)}</div>`:''}
 ${uploadFields(x,targetYear)}
 <fieldset id="resourceContent" hidden disabled>
 ${editing?'':`<div class="radios"><label><input type="radio" name="mode" checked value="file">本地文件</label><label><input type="radio" name="mode" value="campus">师大云盘</label><label><input type="radio" name="mode" value="link">其他网盘</label></div>
 <label id="filebox" class="drop">PPT、Word、PDF、图片、CSV、XLSX、GeoJSON 或 ZIP · 限 100 MB。更大的文件可选师大云盘。<input type="file" name="file" required accept=".ppt,.pptx,.doc,.docx,.pdf,.png,.jpg,.jpeg,.gif,.bmp,.webp,.tif,.tiff,.avif,.csv,.xlsx,.geojson,.zip"></label>`}
 ${!editing||x.ext==='网盘'&&x.mine?`<fieldset id="linkbox" ${editing?'':'hidden disabled'}><div id="campusHelp" ${editing&&d.link?.startsWith('https://pan.bnu.edu.cn/')?'':'hidden'}>
 ${opsLink('https://pan.bnu.edu.cn/','打开师大云盘')} ${opsLink('https://pan.bnu.edu.cn/helpCenter','外链帮助')}
 <p>先在云盘上传文件，右键选择「外链分享」，只开通所需的查看和下载权限，设置密码和有效期，再将外链粘贴到下方。</p>
 仅分享有权分发的教学资料。外链可被转发，建议用于免费资料。本站不保存原文件，也无法限制云盘预览页数。</div>${fld('网盘链接','link',d.link,1500,true,'https://','url')}${fld('提取码（选填）','code',d.code,120,false)}${fld('外链到期日（选填）','linkExpiry',x.linkExpiry||'',10,false,'','date')}<small>到期前 7 天或超过 30 天未更新时，站内会提示核对。修改日期不会延长网盘有效期。</small></fieldset>`:''}
 <div id="examGrade" hidden>${fld('期末资料成绩备注（选填，仅详情可见）','grade',d.grade,50,false,'例如　期末成绩 90 或综合成绩 92')}</div>
 ${area('资料说明（选填）','description',d.description)}${area('作者介绍（选填）','bio',d.bio,500)}
 ${!editing||x.mine||(S.user.admin&&!x.owner)?payments(x):''}
 ${editing?'':'<small>公开上传可得 2 积分，站内相同文件或链接无法重复发布。</small>'}
 ${submit(editing?(x.reason&&x.mine?'修改并重新发布':'保存修改'):'发布资料',editing?'':'upload')}</fieldset></form>`)
 const form=$('#resourceForm')
 form.addEventListener('input',updateNameSample)
 form.addEventListener('change',updateNameSample)
 folderPicker(f,editing?x:schoolFilter)
}
function discuss(t,id,arr){
 return `<hr><h3>${t==='post'?'回复':'评论与报错'} · ${arr.length}</h3>${S.user.guest?'':`<form data-form="comment" data-id="${id}" data-target="${t}">
 ${t==='post'&&!S.posts.find(p=>p.id==id)?.mine?'<small>回答他人的问题可得 0.5 积分，每个问题限一次。</small>':''}
 ${writing('留言','body','',1200,true,t==='post'?'分享线索或回复需求':'留下使用反馈，或说明需要更正的位置',3,false)}
 <div class="flex between">${t==='post'?'':`<select name="kind" aria-label="留言类型">${opt(['评论','报错','链接失效'])}</select>`}${submit('发送')}</div></form>`}
 ${arr.map(c=>`<div class="comment"><small>${memberLink(c.owner,c.author)} · ${day(c.created)} · ${esc(c.kind)}</small>${c.mine||S.user.admin?btn('delete','删除',t+'|'+id+'|'+c.id,'link'):''}<p>${richText(c.body)}</p></div>`).join('')}`
}
async function detail(i,fromRank=false){
 const x=it(i)
 if(!x)return toast('资料已变动，请刷新页面')
 const d=await api('item/'+i),o=d.order
 const can=x.mine||S.user.admin
 let action=''
 if(S.user.guest){action='<p class="notice">游客可浏览资料信息，登录后才能下载或上传。</p>'}else if(d.access){
  action=d.link?`<a class="primary" href="${esc(d.link)}" target="_blank" rel="noreferrer noopener">${ic('link')}打开${x.ext}</a>${d.code?'<p>提取码　'+esc(d.code)+'</p>':''}<small>外部网站 · ${esc(new URL(d.link).hostname)}</small>`:`<a class="primary" href="/file/${i}" download>${ic('dl')}下载 ${x.ext}　${size(x.size)}</a>`
 }else if(d.checkoutPaused)action='<p>暂时无法收款，请勿付款。若已付款，请联系开发者。</p>'+btn('support','联系客服','','link')
 else if(!o)action=btn('order',ic('lock')+'微信扫码获取 · '+money(x.price),i,'primary')
 else if(d.followState==='due')action='<p>请先核对原订单，已扣款勿重复支付。</p>'+btn('repay','核对并补交截图',o.id,'primary')
 else if(!d.proofEnabled)action='<p>当前订单无法提交截图，请联系收款人，勿重复付款。</p>'+btn('paymentRecord','付款记录',o.id,'light')
 else action=proofCheckout(x,o)
 if(!S.user.guest&&!d.access&&!d.checkoutPaused&&(!o||o.status==='open')){
  const choice=redemptionChoice(x,o)
  action=o?action+choice:choice+action
 }
 dialog(x.displayTitle,`${fromRank===true?btn('rankBack','← 返回排行榜','','link')+'<br>':''}${x.reason?'<p class="notice">已退回 · '+richText(x.reason)+'</p>':''}<small>${esc(x.folder.replaceAll('/',' › '))}</small>
 <div class="flex between"><p>${memberLink(x.owner,byline(x))} · 发布于 ${day(x.created)} · ${money(x.price)}</p>${btn('mark',ic('mark')+(x.marked?'已收藏':'收藏'),i,'link '+(x.marked?'marked':''))}</div>
 ${d.grade&&x.folder.endsWith('/期末资料')?'<div class="grade"><b>上传者成绩参考</b><p>'+esc(d.grade)+'</p><small>成绩由上传者提供，仅供参考。</small></div>':''}
 ${x.audience?'<p>适用学段　'+esc(x.audience)+'</p>':''}
 ${schoolInfo(x)?'<p class="school-detail">'+esc(schoolInfo(x))+'</p>':x.cohort?'<p>适用年级　'+esc(x.cohort)+'</p>':''}${x.teacher?'<p>授课教师　'+esc(x.teacher)+'</p>':''}${d.description?'<p>'+richText(d.description)+'</p>':''}${d.bio?'<h3>作者介绍</h3><p>'+richText(d.bio)+'</p>':''}
 ${x.status==='private'?'<p class="notice">本地待核对。请检查内容与授权，确认不含作业和个人信息。</p>':''}
 ${x.ext==='网盘'?'<p class="hint">链接更新于 '+day(x.updated)+(x.linkExpiry?' · 到期 '+esc(x.linkExpiry):'')+(stale(x)?'，请及时检查是否有效。':'。失效时请在下方报错。')+'</p>':''}
 <div class="access">${d.access&&['PDF','DOC','DOCX','JPG','JPEG','GIF','PNG','AVIF','WEBP','BMP','TIF','TIFF'].includes(x.ext)?btn('previewPDF',ic('eye',17)+(['PDF','DOC','DOCX'].includes(x.ext)?'站内预览 · 仅前两页':'预览图片 · 最多两页'),i,'light')+'<div id="pdfReader" hidden aria-live="polite"></div>':''}${action}</div>
 ${can?'<div class="flex">'+btn('edit',ic('edit',16)+'编辑资料',i,'link')+(x.reason?'':btn('visibility',x.status==='private'?'核对并发布':x.status==='public'?'下架资料':'重新上架',i,'link'))+(S.user.admin&&x.owner&&!x.mine&&x.status==='public'?btn('return','退回修改',i,'link'):'')+(d.canDelete?btn('removeItem','删除资料',i+'|'+d.original,'link'):'')+'</div>':''}
 ${discuss('item',i,d.comments)}`)
 modal.dataset.target='item';modal.dataset.id=i
}
async function post(i){
 const p=S.posts.find(p=>p.id==i)
 const d=await api('post/'+i)
 dialog(p.title,`<small>${memberLink(p.owner,p.author)} · ${day(p.created)} · ${p.solved?'已解决':'寻找中'}</small><p>${richText(p.body)}</p>
 ${p.mine||S.user.admin?'<div class="flex">'+btn('solve',p.solved?'重新开放':'标为已解决',i,'link')+btn('delete','删除需求','post|'+i,'link')+'</div>':''}
 ${discuss('post',i,d.comments)}`)
 modal.dataset.target='post';modal.dataset.id=i
}
document.addEventListener('input',e=>{
 if(e.target.name==='group'&&$('#subjects')){
  $('#subjects').innerHTML=opt(children('学科课程/'+e.target.value.trim()))
  $('[name=category]').value=''
 }
 if(e.target.id==='query'){q=e.target.value;more=30;page==='互助社区'?filterPosts():renderList()}
})
document.addEventListener('change',e=>{
 const t=e.target
 if(t.id==='materialFilter'){materialFilter=t.value;more=30;renderList()}else if(t.id==='subject'){subject=t.value;course=teacher=kind='';more=30;renderList()}else if(t.id==='cohort'){year=t.value;more=30;renderList()}else if(t.id==='kind'){kind=t.value;more=30;renderList()}else if(t.id==='group'){group=t.value;subject=course=teacher=kind='';more=30;renderList()}else if(t.id==='course'||t.id==='teacher'){
 if(t.id==='course'){course=t.value;teacher=kind=''}else teacher=t.value
 more=30;renderList()
 }else if(['fmt','cost','sort'].includes(t.id)){
 fmt=$('#fmt').value;cost=$('#cost').value;sort=$('#sort').value;more=30;renderList()
 }else if(t.name==='mode'){
 const file=t.value==='file'
 $('#filebox').hidden=$('[name=file]').disabled=!file
 $('#linkbox').hidden=$('#linkbox').disabled=file
 $('#campusHelp').hidden=t.value!=='campus'
 }else if(t.name==='charge'||t.name==='qrChoice')showPaymentFields()

})
document.addEventListener('submit',async e=>{
 e.preventDefault()
 if(S.user?.guest){toast('游客只能浏览，请先登录');return}
 const form=e.target,{form:a,id,target}=form.dataset, data=new FormData(form)
 if(form.id==='resourceForm'&&!data.get('folder')){toast('请先选好具体分类');return}
 if(a==='bulk-pricing')data.set('selection',form.dataset.selection)
 if(id)data.set('id',id)
 if(target)data.set('target',target)
 if(a==='folder')data.set('path',data.get('root')+'/'+data.get('foldername').trim())
 if(['upload','visibility','edit'].includes(a)&&data.get('charge')==='free')data.set('price','0')
 const b=form.querySelector('[type=submit]');b.disabled=true
 try{
 if(a==='ops-budget'){await api('operations',data);await operations();return}
 if(a?.startsWith('books')){await saveBook(a,data);return}
 if(a==='message'){await sendLetter(form,data);return}
 if(a==='find-member'){await searchMember(data);return}
 if(a==='proof')b.textContent='正在提交截图…'
 const res=await api(a,data)
 if(a==='register'||a==='login'){reg=false;reset();page='资料库'}
 if(a==='upload'){navigate('我的空间');tab='我的上传'}
 if(a==='post')q=''
 await load()
 if(a==='request-payment'){modal.close();toast('已发送订单私信和补缴提醒');return}
 if(a==='proof'){await detail(form.dataset.item);toast('截图已提交，资料已解锁');return}
 if(a==='proof-settings'){await proofSettings();toast('收款人比对设置已保存');return}
 if(a==='tickets'||a==='reply')await helpdesk()
 else if(a==='tip')await tip()
 else if(a==='receipt')receiptBook()
 else if(a==='comment')target==='item'?await detail(id):await post(id)
 else if(a==='upload'||a==='edit'||a==='visibility')await detail(id||res.id)
 else if(a==='post')await post(res.id)
 else modal.close()
 if(a==='register'||a==='login'){await bindOnline();rightsReminder(true);if(modal.open)return}
 if(res.reward){toast((a==='upload'?'资料已发布':'已回复')+'，获得 '+pointsText(res.reward));return}
 if(a==='bulk-pricing'){toast('已更新 '+res.changed+' 份资料，另有 '+(res.total-res.changed)+' 份设置未变');return}
 toast(({login:'已登录',register:'注册成功',password:'密码已修改',upload:'资料已发布',visibility:'资料已发布',post:'需求已发布',folder:'目录已建立',course:'课程已添加，目录已同步',announcement:'公告已保存',comment:'已发送'})[a]||'已保存')
 }catch(err){toast(err.message)}finally{b.disabled=false;if(a==='proof')b.textContent=data.has('follow')?'提交补缴凭证':'提交截图并解锁'}
})
document.addEventListener('click',async e=>{
 const b=e.target.closest('[data-act]')
 if(!b)return
 const {act:a,v}=b.dataset
 b.disabled=true
 try{
 if(S.user?.guest&&['upload','edit','mark','order','paid','confirm','reject','post','solve','delete','removeItem','visibility','return','mute'].includes(a)){toast('游客只能浏览，请先登录');return}
 if(a.startsWith('book')){await bookAction(a,v);return}
 switch(a){
 case 'guest':await api('guest',{});reset();page='资料库';await load();rightsReminder();break
 case 'auth':reg=!!+v;auth();break
 case 'eye':{const input=b.previousElementSibling;input.type=input.type==='password'?'text':'password';b.innerHTML=ic(input.type==='text'?'hide':'eye');b.title=input.type==='text'?'隐藏密码':'显示密码';b.setAttribute('aria-label',b.title);break}
 case 'note':dialog('地貌手记',`<div class="terrain"></div><h2>${notes[scene][0]}</h2><p>${notes[scene][1]}</p>${btn('nextnote','下一篇 '+ic('arrow'),'','link')}`);break
 case 'nextnote':scene=(scene+1)%notes.length;$('.fieldnote button').innerHTML=ic('compass',25)+'<span>地貌手记</span><i></i>'+notes[scene][0]+ic('more',16);$('.fieldnote button').click();break
 case 'mute':await api('mute-notice',{});S.muted=true;modal.close();toast('已关闭校内使用提醒');break
 case 'mutePointsWeek':{
  const uid=S.user.id
  await api('mute-points-week',{})
  if(S.user?.id===uid){
   S.points.inviteMuted=true
   pointsInviteFor=null
   if(modal.querySelector('.points-invite'))modal.close()
   toast('积分提醒已暂停至下周一（北京时间）')
  }
  break
 }
 case 'pointsNews':goPointsNews();break
 case 'close':modal.close();break
 case 'editNews':editNews(v);break
 case 'removeNews':{
  const n=S.announcements.find(x=>x.id==v)
  if(n&&confirm('确定撤下《'+n.title+'》？')){await api('announcement',{action:'remove',id:n.id,version:n.version});await load();toast('公告已撤下')}
  break
 }
 case 'recoveryGuide':dialog('如何找回密码','<h3>有恢复码</h3><p>在登录页点击「忘记密码？」，选择「使用已保存的恢复码」，填写学号、恢复码和新密码。</p><hr><h3>没有恢复码</h3><p>在「忘记密码？」填写学号、申请理由和新密码。保存申请编号并联系开发者核验身份。申请 7 天内有效。</p><hr><small>登录后可在「账号设置」生成恢复码，请妥善保管。</small>');break
 case 'page':navigate(v);await load();window.scrollTo(0,0);break
 case 'schoolPath':path=v;more=30;renderList();break
 case 'schoolFilter':{
  const key=b.dataset.field
  if(key==='stage'&&v!==schoolFilter.stage)schoolFilter={}
  schoolFilter[key]=v
  more=30;renderList();break
 }
 case 'clearSchool':schoolFilter={};more=30;renderList();break
 case 'path':reset();path=v;if(path.startsWith('学科课程/')){group=path.split('/')[1];if(path.split('/').length>=3&&group!=='拓展与补充')subject=path.split('/')[2]};library();if(innerWidth<760)$('#results').scrollIntoView({block:'start'});break
 case 'tab':reset();tab=v;library();if(v==='收款核实')sellerReminder();break
 case 'profile':await profile(v);break
 case 'inbox':openInbox();break
 case 'newChat':newChat();break
 case 'chat':openInbox(v);break
 case 'older':await olderLetters(v);break
 case 'checkBills':sellerReminder(true);break
 case 'repay':openRepay(v);break
 case 'myOrders':modal.close();navigate('我的空间');tab='我的订单';shell();break
 case 'dismissDue':dismissed=dueOrders().map(o=>o.followId).join(',');b.closest('.payment-alert').remove();break
 case 'askPayment':askPayment(v);break
 case 'withdraw-payment':if(confirm('撤回这笔补缴提醒？买家将收到撤回通知。')){await api(a,{id:v});modal.close();await load();toast('补缴提醒已撤回')}break
 case 'resetFilters':materialFilter=subject=year=kind=group=course=teacher=q=fmt=cost=sort='';more=30;$('#query').value='';renderList();break
 case 'clear':q='';$('#query').value='';$('#query').focus();page==='互助社区'?filterPosts():renderList();break
 case 'more':more+=30;renderList();break
 case 'refresh':await load();break
 case 'upload':S=await api('state');write();break
 case 'edit':S=await api('state');write(it(v),await api('item/'+v));break
 case 'testPush':await testPush();break
 case 'payAlerts':await setPayAlerts(v);break
 case 'goReceipts':goToReceipts();break
 case 'account':account();readDevice();break
 case 'contact':await showContact();break
 case 'feedback':
 case 'support':
  if(a==='feedback')e.preventDefault()
  if(S.user.guest){dialog('问题反馈','<p>请登录后提交反馈，方便开发者回复。</p>'+btn('logout','前往登录','','primary'));break}
  await helpdesk();break
 case 'ranking':case 'rankRefresh':
  S=await api('state')
  if(a==='ranking')rankRoot=rankKind=''
  downloadBoard(S.items);break
 case 'rankRoot':rankRoot=v;rankKind='';downloadBoard(S.items);break
 case 'rankKind':rankKind=v;downloadBoard(S.items);break
 case 'rankDetail':await detail(v,true);break
 case 'rankBack':downloadBoard(S.items);break
 case 'rankLibrary':modal.close();page='资料库';reset();path=v;library();$('#results').scrollIntoView({block:'start'});break
 case 'donate':await tip();break
 case 'operations':await operations();break
 case 'backupInfo':await backupInfo();break
 case 'backupNow':
  if(confirm('立即备份数据库？今天已有的副本将更新为当前状态。'))await backupInfo(true)
  break
 case 'members':openMembers(v);break
 case 'memberPage':await fetchMembers(+v);break
 case 'member':await openMember(v);break
 case 'memberAction':memberAction(v);break
 case 'memberCancel':memberAction('');break
 case 'bulkPricing':await bulkPricing();break
 case 'receiptBook':S=await api('state');receiptBook();break
 case 'removeReceipt':
  if(confirm('从我的收款码移除？已发布资料仍使用原码，如要更换，请编辑相应资料。')){
    await api('receipt',{id:v,action:'remove'});await load();receiptBook()
  }
  break
 case 'previewPDF':await showPDF(v);break
 case 'clearTip':if(confirm('确认撤下打赏码？')){await api('tip',{clear:'yes'});await tip()}break
 case 'return':sendBack(v);break
 case 'ownerLink':if(confirm('将在新窗口打开山河集线上站。请登录自己的账号并确认绑定。不要转发绑定链接。'))window.open('https://shanhe-geo-production.up.railway.app/#owner='+encodeURIComponent(S.bindKey),'_blank','noopener,noreferrer');break
 case 'claim':dialog('绑定线上开发者',`<form data-form="claim">${fld('本机开发者工作台提供的绑定码','key','',128,true,'','password')}${submit('绑定此账号')}</form>`);break
 case 'logout':await api('logout',{});modal.close();await load();break
 case 'plan':modal.close();navigate('资料库');path='教务资料/培养方案';shell();break
 case 'about':dialog('资料使用说明','<p class="notice">'+internalNote+'</p><h3>分享前请核对</h3><p>只上传有权分享的内容，排除个人作业、成绩、私人联系方式和未授权教材。网盘分享请及时续期，收到报错后可在「我的上传」编辑链接。</p><h3>扫码与核实</h3><p>请先确认资料和收款人信息。付款后提交未重复的截图即解锁。上传者请在「我的空间 → 收款核实」对照微信账单核实到账。遇到问题可在资料页留言，请勿公开支付截图或个人信息。</p><h3>账号信息</h3><p>本平台保存注册时填写的姓名和学号，公开互动仅显示昵称。请勿分享密码，谨慎打开外部链接或含宏文件。</p>');break
 case 'item':await detail(v);break
 case 'review':review();break
 case 'mark':await api('mark',{id:v});await load();if(modal.open){if($('.modalhead h2').textContent==='核对本地资料')review();else await detail(v)}break
 case 'duplicates':await duplicateReport();break
 case 'wallet':openWallet();break
 case 'morePoints':await pointHistory(v);break
 case 'checkin':{
  const r=await api('checkin',{})
  await load()
  toast(r.reward?'签到成功，获得 0.5 积分':'今天已经签到过了')
  break
 }
 case 'redeem':await redeemItem(v);break
 case 'order':await api(a,{id:v,price:it(v).price});await load();await detail(v);break
 case 'proofSettings':await proofSettings();break
 case 'paymentRecord':await paymentRecord(v);break
 case 'verify-proof':if(confirm('已在微信账单核对这笔收入？')){await api(a,{id:v});await load();await paymentRecord(v)}break
 case 'paid':{const [id,i,ref]=v.split('|');if(confirm('使用人工核实需等待收款人确认。已有截图请取消并直接上传。确认申请人工核实？')){await api(a,{id,ref});await load();await detail(i)}break}
 case 'reject':case 'confirm':if(confirm(a==='confirm'?'已在微信账单核对订单号与金额，确定解锁？':'未查到这笔收入，将订单退回买家核对？')){await api(a,{id:v});await load();modal.close();toast('订单已更新')}break
 case 'removeItem':{
 const [id,original]=v.split('|'),x=it(id)
 if(!x)break
 const warning=x.price?'\\n已购买者也会立即失去站内访问权。积分兑换将自动退回买家积分，微信付款不会自动退款。请先处理待核实款项。如需保留买家访问，请改用下架。':''
 if(confirm('确认永久删除《'+x.title+'》？\\n平台资料、评论和收藏将一并删除，无法恢复。电脑和网盘中的原件不受影响。该作品的上传和兑换奖励将收回。'+warning)){
   await api('delete',{target:'item',id,original,confirm:'yes'})
   modal.close();await load();toast('资料已删除')
 }
 break}
 case 'visibility':{
 const x=it(v)
 if(x.status==='private'){
  dialog('发布本地资料',`<h3>${esc(x.title)}</h3><p>发布后平台会保存独立副本。请确认你已核对文件内容，并拥有相应的分享或销售授权。</p><form data-form="visibility" data-id="${v}">${payments()}${submit('确认发布')}</form>`)
 }else if(confirm(x.status==='public'?'下架后不再接受新订单，已解锁的买家仍可访问。该作品奖励会暂时扣回，重新上架后恢复。':'确认重新上架？')){await api(a,{id:v});modal.close();await load();toast('资料状态已更新')}
 break}
 case 'postNew':dialog('发布需求',`<form data-form="post">${fld('标题','title','',100,true,'你需要什么地理资料？')}${area('具体需求','body','',1600,true)}${submit('发布需求')}</form>`);break
 case 'post':await post(v);break
 case 'solve':await api(a,{id:v});await load();await post(v);break
 case 'delete':{const [t,i,c]=v.split('|');if(confirm('确认删除？')){await api(a,{id:c||i,target:c?'comment':'post'});await load();if(!c)modal.close();else if(t==='item')await detail(i);else await post(i)}break}
 }
 }catch(err){toast(err.message)}finally{b.disabled=false}
})
let ownerTicket=''
if(location.hash.startsWith('#owner=')){
 ownerTicket=decodeURIComponent(location.hash.slice(7))
 history.replaceState(null,'',location.pathname)
}
async function bindOnline(){
 if(!ownerTicket||!S?.user)return
 const key=ownerTicket;ownerTicket=''
 if(!S.claimable){toast(S.user.admin?'当前账号已是开发者':'此站已有开发者');return}
 if(confirm('确认将当前账号「'+S.user.alias+'」绑定为唯一开发者？请仅在本人账号上确认。')){
   await api('claim',{key});await load();toast('开发者账号已绑定')
 }
}
function openFeedbackLink(){
 if(location.hash!=='#feedback'||!S?.user||modal.open)return
 pendingRoute=''
 history.replaceState(null,'',location.pathname)
 if(!S.user.guest)helpdesk().catch(err=>toast(err.message))
 else dialog('问题反馈','<p>请登录后提交反馈。</p>'+btn('logout','前往登录','','primary'))
}
modal.addEventListener('close',()=>{openFeedbackLink();setTimeout(openPushRoute,0)})
window.addEventListener('hashchange',openFeedbackLink)
load().then(bindOnline).then(rightsReminder).catch(()=>{if(!S)root.textContent='站点正在连接中，请稍后刷新重试。'})

// Poll a lightweight database revision. Never replace an unfinished submission.
const banner=$('#connection')
function statusLine(message){
 if(message)(modal.open?modal:document.body).append(banner)
 banner.textContent=message
 banner.hidden=!message
}
const busy=()=>loading||document.querySelector('button:disabled')||document.hidden
document.addEventListener('input',e=>{
 const f=e.target.closest('.paper form, .admin form')
 if(f)f.dataset.changed='1'
})
function dirty(){
 return [...document.querySelectorAll('.paper form, .admin form')].some(f=>f.dataset.changed==='1')
}
async function synchronize(){
 if(!S||syncing||busy())return
 syncing=true
 try{
  const before=epoch
  const signal=AbortSignal.timeout(10000)
  const response=await fetch('/api/sync',{cache:'no-store',signal})
  if(!response.ok)throw Error()
  const meta=await response.json()
  if(busy()||epoch!==before)return
  if(meta.release!==document.documentElement.dataset.release){
   if(modal.open||dirty()||ownerTicket||$('#composer textarea')?.value||$('#view [name=proof]')?.files.length){pendingUpdate=true;statusLine('新版本已就绪，完成填写并关闭窗口后将自动更新。');return}
   location.reload();return
  }
  const sameUser=meta.account===(S.user?.id||0)
  if(sameUser&&meta.account&&(meta.mail.latest!==S.mail.latest||meta.mail.unread!==S.mail.unread)){
   updateUnread(meta.mail)
   if(page==='信息')await refreshInbox()
  }
  if(sameUser&&meta.revision===S.revision&&(!S.points||S.points.day===meta.pointDay)&&!pendingUpdate){statusLine('');return}
  if(!sameUser){
   modal.close();reg=false;page='资料库';reset();pendingUpdate=false
   await load();rightsReminder();statusLine('');return
  }
  if((modal.open&&!modal.dataset.target)||(page==='开发者'&&dirty())||$('#view [name=proof]')?.files.length){
    pendingUpdate=true;statusLine('资料已有更新，完成当前操作后自动同步。');return
  }
  const data=await api('state')
  if(busy()||before!==epoch)return
  if((data.user?.id||0)!==meta.account)return
  if((modal.open&&!modal.dataset.target)||(page==='开发者'&&dirty())||$('#view [name=proof]')?.files.length)return
  const {target,id}=modal.dataset
  const focus=document.activeElement
  const searchActive=['query','bookQuery'].includes(focus?.id)
  const start=focus?.selectionStart,end=focus?.selectionEnd
  const y=scrollY
  S=data;pendingUpdate=false
  document.title=S.settings.brand+' · 地理资料库'
  document.body.dataset.theme=S.settings.theme
  if(S.user){
   if(page==='开发者'&&!S.user.admin)page='资料库'
   if(page==='信息'){
    $('.payment-alert')?.remove()
    $('header').insertAdjacentHTML('afterend',dueBanner())
    await refreshInbox()
   }else shell()
   if(searchActive&&document.getElementById(focus.id)){const input=document.getElementById(focus.id);input.focus({preventScroll:true});input.setSelectionRange(start,end)}
   window.scrollTo(0,y)
  }else{
   $('.mast strong').textContent=S.settings.brand
   $('.mast p').textContent=S.settings.subtitle
  }
  if(modal.open&&target){
   if(target==='item'?!it(id):!S.posts.some(p=>p.id==id)){
     modal.close();toast('该内容已删除或下架')
   }else if(modal.querySelector('[name=proof]')?.files.length||modal.querySelector('textarea')?.value||modal.contains(focus)&&['TEXTAREA','SELECT'].includes(focus.tagName)){
     pendingUpdate=true
     statusLine('当前内容已更新，发送或关闭留言后同步。');return
   }else{
     const y=modal.scrollTop
     if(target==='item'){
      const previewing=$('#pdfReader:not([hidden])')
      await detail(id)
      if(previewing&&$('#pdfReader')){
       $('#pdfReader').replaceWith(previewing)
       const control=$('[data-act=previewPDF]')
       control.dataset.caption=control.innerHTML;control.textContent='收起预览'
      }
     }else await post(id)
     modal.scrollTop=y
   }
  }
  statusLine('')
 }catch{statusLine('同步暂时中断，正在自动重连。')}finally{syncing=false}
}
setInterval(synchronize,3000)
window.addEventListener('online',synchronize)
window.addEventListener('pageshow',synchronize)
document.addEventListener('visibilitychange',synchronize)
modal.addEventListener('close',()=>{
 if(pendingUpdate)setTimeout(synchronize,100)
 if(page==='信息'&&S?.mail?.unread&&!modal.open)refreshInbox().catch(()=>{})
})


async function backupInfo(manual=false){
 const d=await api('continuity',manual?{action:'snapshot'}:undefined)
 if(!S.user?.admin||page!=='开发者')return
 dialog('数据备份',`<div class="grade"><small>最近成功备份 · 北京时间</small><h2>${d.latest?memberDate(d.latest):'尚无记录'}</h2>
 <p>已保留 ${d.count} 份 · 当前磁盘可用约 ${d.freeMB} MB</p></div>
 ${d.error?'<p class="notice">'+esc(d.error)+'</p>':''}
 <p>${d.automatic?'有访问时每天自动备份，保留最近 7 个备份日。':'当前环境支持手动备份。'}手动备份会替换当天副本。</p>
 <div class="flex">${btn('backupNow',d.running?'正在备份':'立即备份','','primary')}${btn('backupInfo','刷新状态','','link')}</div>
 <h3>备份范围</h3>
 <p>包括账号、密码哈希、资料目录、订单、评论和公告。恢复后需要重新登录。</p>
 <p class="notice">副本和数据库位于同一存储卷。若卷被删除，副本也会丢失。资料原文件${d.bucket?'主要存放在私有存储桶中，':''}需另行备份。网盘链接不会备份外部文件。</p>
 <small>请定期检查 Railway 账单和存储，并将数据库及资料原件另存到独立的加密存储中。</small>`)
}

function opsLink(url,label){
 return `<a class="link" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ${ic('arrow',15)}</a>`
}
function opsSize(n){
 return n>=1e9?(n/1e9).toFixed(2)+' GB':n>=1e6?(n/1e6).toFixed(1)+' MB':n?Math.ceil(n/1000)+' KB':'0 B'
}
function opsMeter(title,n,total,note,format=opsSize){
 const ratio=n/total,flag=ratio>=.9?'紧张':ratio>=.7?'留意':''
 return `<div class="ops-meter"><div><strong>${title}</strong><b>${format(n)} / ${format(total)}</b></div>
 <progress aria-label="${title}" class="${ratio>=.9?'high':flag?'watch':''}" value="${Math.min(1,ratio)}" max="1"></progress>
 <small>${flag?flag+' · ':''}${note}</small></div>`
}
function diskDetails(d){
 const names={database:'数据库及日志',copies:'数据库备份（'+d.backupCount+' 份）',proofs:'付款截图（保留 7 天）',books:'二手书照片',local:'磁盘上的资料原件',other:'其他文件及上传暂存'}
 const parts=Object.entries(d.volume.parts).sort((a,b)=>b[1]-a[1])
 const alert=d.volume.free<=64*1024**2?'磁盘空间紧张，可能影响截图提交或备份。':d.volume.free<=140*1024**2?'较大的文件可能无法暂存，建议使用网盘外链。':''
 return `<section class="disk-parts"><h3>磁盘占用明细</h3>
 ${parts.map(([k,bytes])=>`<div class="flex between"><span>${names[k]}</span><b>${opsSize(bytes)}</b></div>`).join('')}
 <small>按本地文件大小统计，不含存储桶原件。系统保留空间和文件系统开销会影响可用容量。</small>
 ${alert||d.backupError?`<p class="notice">${alert}${esc(d.backupError||'')}</p>`:''}</section>`
}
async function operations(){
 const d=await api('operations')
 if(!S.user?.admin||page!=='开发者')return
 const traffic=(event,today)=>d.daily.filter(r=>r.event===event&&(!today||r.day===d.today))
   .reduce((a,r)=>({n:a.n+r.n,bytes:a.bytes+r.bytes}),{n:0,bytes:0})
 const activity=t=>['upload','download','link'].map(event=>{
  const r=traffic(event,t)
  return `<span>${r.n}${event==='link'?'':'<small>'+opsSize(r.bytes)+'</small>'}</span>`
 }).join('')
 const pool=(k,i,name)=>opsMeter(name,d.pools[k]?.size||0,d.limits[i],(d.pools[k]?.count||0)+' 份 · 规划余量 '+opsSize(Math.max(0,d.limits[i]-(d.pools[k]?.size||0))))
 const n=d.note,usd=x=>'$'+x.toFixed(2)
 const checks=S.items.filter(x=>stale(x)).slice(0,8)
 const entry=x=>btn('item',`<span>${esc(x.title)}</span><small>${x.ext==='网盘'?(x.linkExpiry?'到期 '+esc(x.linkExpiry):'核对链接'):opsSize(x.size)}</small>`,x.id,'ops-entry')
 dialog('运营管理',`<section class="ops">
 <div class="grade"><small>北京时间 · ${d.today}　${d.users} 名注册用户</small>
 <div class="ops-activity"><small>范围</small><small>上传</small><small>下载请求</small><small>新外链</small>
 <b>今天</b>${activity(true)}<b>近 7 天</b>${activity(false)}</div>
 <small>自功能上线起统计。下载按授权请求的文件大小累计，含重复请求，不代表实际流量。</small></div>
 <div class="flex between"><h3>存储分布</h3>${btn('operations','刷新','','link')}</div>
 ${d.primary||d.pools.primary?pool('primary',0,'主存储桶'):''}
 ${d.extra||d.pools.extra?pool('extra',1,'扩展桶'+(d.extra?'':' · 未连接')):'<small>扩展桶尚未配置，未计入容量。</small>'}
 ${opsMeter('服务器磁盘',d.volume.total-d.volume.free,d.volume.total,'文件系统可用 '+opsSize(d.volume.free)+' · 含数据库与临时文件')}
 ${diskDetails(d)}
 <small>桶容量为规划参考值，未含外部文件及未登记对象。实际配额请查看服务商后台。达到 70% 和 90% 时在此提示。</small>
 <p>最近数据库备份　${d.backup?memberDate(d.backup):'暂无'}　${btn('backupInfo','查看备份','','link')}</p>
 <h3>网盘外链 · ${d.links} 份</h3>
 <p>师大云盘 ${d.campus} 份　待核对 ${d.review} 份</p>
 <small>7 天内到期、已过期或 30 天未更新的链接需核对。外链内容由网盘管理。</small>
 ${checks.map(entry).join('')}
 ${d.largest.length?'<details><summary>占空间最大的免费资料</summary>'+d.largest.map(entry).join('')+'</details>':''}
 <h3>微信截图解锁</h3><small>切换规则时，已为 ${d.released} 笔留有截图的待核实订单开放资料。解锁不代表已到账，请在「收款核实」核对。</small>
 <h3>账户与费用</h3><div class="ops-accounts">
 ${opsLink('https://railway.com/workspace/usage','Railway 用量与账单')}
 ${opsLink(d.project?'https://railway.com/project/'+d.project:'https://railway.com/dashboard',d.project?'山河集项目':'Railway 控制台')}
 ${opsLink('https://pan.bnu.edu.cn/','我的师大云盘')}
 ${opsLink('https://github.com/sy999-tech/shanhe-geo','山河集代码仓库')}</div>
 <small>使用浏览器当前登录的账户。师大云盘需单独登录，本站不保存校园密码。</small>
 ${n?opsMeter('已用 / 预算',n.spent,n.budget,'手动记录于 '+memberDate(n.updated)+' · 非实时账单',usd):''}
 <details><summary>记录本期预算与用量</summary>
 <form data-form="ops-budget"><small>请按 Railway 用量页手动填写。此记录只用于对照，不改变平台扣费或限额。</small>
 <div class="ops-accounts"><label>预算（美元）<input name="budget" required type="number" step="0.01" min="0.01" value="${n?.budget??5}"></label>
 <label>已用（美元）<input name="spent" required type="number" step="0.01" min="0" value="${n?.spent??''}"></label></div>
 ${submit('保存记录')}</form></details></section>`)
}
