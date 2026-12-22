'use strict'
const inApp=matchMedia('(display-mode: standalone)').matches||navigator.standalone===true
const appleMobile=/iPhone|iPad|iPod/.test(navigator.userAgent)||navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1
const platform=appleMobile?'ios':/Android/.test(navigator.userAgent)?'android':/Mac/.test(navigator.platform)?'mac':'windows'
const appWorker='serviceWorker' in navigator&&window.isSecureContext?
 navigator.serviceWorker.register('/sw.js',{scope:'/',updateViaCache:'none'}).then(()=>navigator.serviceWorker.ready).catch(()=>null):Promise.resolve(null)

function installGuide(){
 const tips={
  android:['用 Chrome 打开此页。微信内请先选择「在浏览器打开」。','点右上角 ⋮，选择「添加到主屏幕」或「安装应用」，按提示确认。'],
  ios:['用 Safari 打开此页，点「共享」。','选择「添加到主屏幕」。如出现「作为网页 App 打开」，请保持开启，再点「添加」。','系统通知需要 iOS 16.4 或更高版本，请从主屏幕图标打开后授权。'],
  windows:['用 Edge 或 Chrome 打开此页。','点击地址栏右侧的安装图标，或从浏览器菜单选择安装此网站。确认后可从开始菜单打开。'],
  mac:['macOS 14 或更高版本，在 Safari 选择「文件」→「添加到程序坞」。','也可以在 Chrome 地址栏点击安装图标。安装后从程序坞或应用程序打开。']
 }
 const button=document.querySelector('#install-now'),status=document.querySelector('.install-status')
 let choice=platform,installEvent
 function select(system){
  choice=system
  for(const el of document.querySelectorAll('[data-system]'))el.setAttribute('aria-pressed',String(el.dataset.system===system))
  document.querySelector('#guide').innerHTML='<ol>'+tips[system].map(line=>'<li>'+line+'</li>').join('')+'</ol>'
  button.hidden=!installEvent||choice!==platform||inApp
  status.textContent=inApp?'你已经在使用山河集 App。':''
 }
 document.querySelectorAll('[data-system]').forEach(el=>el.onclick=()=>select(el.dataset.system))
 window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();installEvent=e;select(choice)})
 button.onclick=async()=>{
  if(!installEvent)return
  const current=installEvent;installEvent=null;button.hidden=true
  try{await current.prompt();const result=await current.userChoice
   status.textContent=result.outcome==='accepted'?'已提交安装，请按系统提示完成。':'可以稍后从浏览器菜单安装。'
  }catch{status.textContent='请按上面的步骤从浏览器菜单安装。'}
 }
 window.addEventListener('appinstalled',()=>{button.hidden=true;status.textContent='安装完成，请从新图标打开。'})
 select(platform)
}
if(document.querySelector('#install-now'))installGuide()
if(inApp&&location.pathname==='/install'&&!location.search)location.replace('/')
const installLink=()=>inApp?'':'<a class="install-entry" href="/install">安装山河集 App</a>'
let pushOwner=0, pushState='off', checkingPush=false
function canPush(){
 return window.isSecureContext&&'serviceWorker' in navigator&&'PushManager' in window&&
  'Notification' in window&&typeof Notification.requestPermission==='function'&&(!appleMobile||inApp)
}
function updatePanels(){
 for(const panel of document.querySelectorAll('.pay-reminder'))panel.outerHTML=reminderControl()
}
async function readDevice(){
 if(!S?.user||S.user.guest){pushOwner=0;pushState='off';return}
 const uid=S.user.id
 if(pushOwner===uid&&checkingPush)return
 if(pushOwner!==uid){pushOwner=uid;pushState='off'}
 if(!canPush())return
 checkingPush=true
 try{
  const server=await api('push')
  const reg=await appWorker
  const sub=reg&&await reg.pushManager.getSubscription()
  if(pushOwner!==uid||server.uid!==uid)return
  pushState=!reg||!server.publicKey?'unavailable':server.active&&sub&&Notification.permission==='granted'?'active':'off'
  updatePanels()
 }catch{if(pushOwner===uid){pushState='unavailable';updatePanels()}}
 finally{checkingPush=false}
}
function reminderControl(){
 if(!S.user||S.user.guest)return ''
 const active=pushState==='active'&&pushOwner===S.user.id
 const blocked=canPush()&&Notification.permission==='denied'
 const help=appleMobile&&!inApp?'iPhone 请先在 Safari 添加到主屏幕，再从图标打开并授权。':
 blocked?'系统已阻止通知，请在设备或浏览器的通知设置中允许山河集。':
 !canPush()?'此环境不支持后台推送，请尝试系统浏览器。':
 pushState==='unavailable'?'暂时连不上推送服务，请稍后重试。':
 '通知包括收款核实、订单变动、互助帖回复、客服回复和新公告。普通私聊保持静默。'
 const controls=active?btn('payAlerts','关闭本机通知','off','light')+btn('testPush','发送测试通知','','link'):
 canPush()&&!blocked?btn('payAlerts','开启系统通知','on','light'):''
 const legacy=!active&&optedIn()
 return '<div class="pay-reminder device"><b>系统通知 · '+(active?'已开启':legacy?'仅网页内提醒':'未开启')+'</b><small>'+help+'</small>'+
 (active?'<small>退出或登录到期后停止推送。若未收到通知，请检查系统权限和网络。</small>':'')+
 '<div class="device-buttons">'+controls+(legacy?btn('payAlerts','关闭旧收款提醒','off','link'):'')+installLink()+'</div></div>'
}
async function setPayAlerts(mode){
 const uid=S.user.id
 if(mode==='off'){
  await api('push',{action:'disable'})
  localStorage.removeItem(notifyKey())
  pushState='off';updatePanels()
  const reg=await appWorker
  const sub=await reg?.pushManager?.getSubscription()
  if(sub)await sub.unsubscribe().catch(()=>{})
  toast('本机通知已关闭');return
 }
 if(!canPush())return toast('请从支持通知的浏览器或主屏幕图标打开')
 const permission=await Notification.requestPermission()
 if(permission!=='granted'){updatePanels();toast('未获得系统通知权限');return}
 const config=await api('push'),reg=await appWorker
 if(!reg||!config.publicKey||uid!==config.uid)return toast('请检查网络并重新登录')
 const key=Uint8Array.from(atob(config.publicKey.replaceAll('-','+').replaceAll('_','/')+'='),c=>c.charCodeAt(0))
 let sub=await reg.pushManager.getSubscription()
 try{
  if(sub&&sub.options.applicationServerKey){
   const old=new Uint8Array(sub.options.applicationServerKey)
   if(old.length!==key.length||old.some((v,i)=>key[i]!==v)){await sub.unsubscribe();sub=null}
  }
  if(!sub)sub=await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:key})
 }catch{toast('浏览器未能连接推送服务，请检查系统权限和网络');return}
 if(S.user?.id!==uid)return
 await api('push',{action:'enable',subscription:JSON.stringify(sub.toJSON()),uid})
 pushState='active'
 try{localStorage.removeItem(notifyKey())}catch{}
 updatePanels();toast('通知已开启，可发送一条测试通知')
}
async function testPush(){
 try{
  await api('push',{action:'test'})
  toast('推送服务已受理，请查看本机通知中心')
 }finally{readDevice()}
}

let pendingRoute=location.hash.slice(1)
const pushRoutes=['orders','receipts','community','board','wallet','feedback']
function openPushRoute(){
 if(!pushRoutes.includes(pendingRoute)||!S?.user||S.user.guest||modal.open||dirty()||document.querySelector('#composer textarea')?.value)return
 const target=pendingRoute;pendingRoute=''
 if(pushRoutes.includes(location.hash.slice(1)))history.replaceState(null,'',location.pathname+location.search)
 if(target==='feedback'){helpdesk().catch(err=>toast(err.message));return}
 if(target==='board')navigate('公告栏')
 else if(target==='community')navigate('互助社区')
 else{navigate('我的空间');tab=({receipts:'收款核实',orders:'我的订单',wallet:'我的积分'})[target]}
 load().then(()=>{if(target==='receipts')sellerReminder()}).catch(err=>toast(err.message))
}
if('serviceWorker' in navigator)navigator.serviceWorker.addEventListener('message',e=>{
 if(pushRoutes.includes(e.data?.shanhe)){
  pendingRoute=e.data.shanhe
  if(modal.open||dirty()||document.querySelector('#composer textarea')?.value){
   toast('有新提醒，请先完成当前操作。');return
  }
  openPushRoute()
 }
})
