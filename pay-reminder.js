self.addEventListener('notificationclick',event=>{
 event.notification.close()
 event.waitUntil((async()=>{
  const windows=await self.clients.matchAll({type:'window',includeUncontrolled:true})
  const site=windows.find(c=>new URL(c.url).pathname==='/')
  if(site){await site.focus();site.postMessage('payment-alert')}
  else await self.clients.openWindow('/')
 })())
})
