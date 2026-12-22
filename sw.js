'use strict'
const alerts={
 receipts:['收款待核实','有订单需要核对，请打开收款核实。'],
 orders:['订单有更新','请查看我的订单，已付款请勿重复支付。'],
 community:['互助社区','你的互助帖有新回复。'],
 feedback:['问题反馈','你的反馈有了新回复。'],
 board:['站点公告','有新公告，点击查看。'],
 test:['通知测试','本设备可以接收山河集的系统通知。']
}
self.addEventListener('install',e=>e.waitUntil(self.skipWaiting()))
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()))
// Do not persist pages, order records or protected files on a shared device.
self.addEventListener('fetch',e=>{
 const url=new URL(e.request.url)
 if(e.request.mode!=='navigate'||url.origin!==self.location.origin||!['/','/install'].includes(url.pathname))return
 e.respondWith(fetch(e.request).catch(()=>new Response(
  '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>山河集</title><body style="font:16px/1.7 system-ui;color:#134e45;background:#f7f8f4;margin:15vh 9%"><h1>山河集</h1><p>网络暂时不可用，连接后即可继续查看资料。</p><a href="/">重新连接</a></body></html>',
  {headers:{'Content-Type':'text/html;charset=utf-8','Cache-Control':'no-store'}})))
})
self.addEventListener('push',e=>{
 let kind
 try{kind=e.data.json().kind}catch{}
 if(!Object.hasOwn(alerts,kind))kind='board'
 const [title,body]=alerts[kind]
 e.waitUntil(self.registration.showNotification('山河集 · '+title,{
  body,icon:'/static/app-192.png',tag:'shanhe-'+kind,data:{kind}
 }))
})
self.addEventListener('notificationclick',e=>{
 e.notification.close()
 const kind=e.notification.data?.kind||'receipts'
 const target=Object.hasOwn(alerts,kind)&&kind!=='test'?kind:''
 e.waitUntil((async()=>{
  const windows=await self.clients.matchAll({type:'window',includeUncontrolled:true})
  const page=windows.find(w=>new URL(w.url).pathname==='/')
  if(page){await page.focus();if(target)page.postMessage({shanhe:target})}
  else await self.clients.openWindow('/'+(target?'#'+target:''))
 })())
})
