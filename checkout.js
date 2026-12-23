'use strict'

function proofCheckout(x,o){
 const pending=o.status==='paid'
 const payment=pending?`<p>订单 ${esc(o.ref)} 已标记付款，尚未收到截图。请补传原账单，<b>无需再次付款。</b></p>`:
 `<p>微信扫码直接付给上传者 <b>${money(x.price)}</b><br>付款备注请填写订单号 <b>${esc(o.ref)}</b></p>
 <img class="qr" src="/qr/${x.id}?ref=${esc(o.ref)}" alt="上传者的微信收款码">`
 return payment+`<form class="bill-upload" data-form="proof" data-id="${o.id}" data-item="${x.id}">
 <input type="hidden" name="ref" value="${esc(o.ref)}">
 <h3>付款后上传截图，提交成功即解锁</h3>
 <small>请上传微信账单详情，保留成功状态、金额、收款人、时间和单号，裁掉余额等无关信息。</small>
 <label>账单截图 · 最多 5 MB<input required name="proof" type="file" accept="image/png,image/jpeg,image/webp"></label>
 <small>截图仅你和上传者可见，保存 7 天。系统查重后开放资料，上传者后续核对微信到账。请勿重复付款。</small>
 ${submit('提交截图并解锁')}</form>`+
 (pending?btn('paymentRecord','查看付款记录',o.id,'light')+btn('item','刷新状态',x.id,'link'):
 `<details><summary>无法上传截图？</summary><p>仅在无法提交截图时使用。人工核实需等待收款人确认后才能下载。</p>
 ${btn('paid','申请人工核实',o.id+'|'+x.id+'|'+o.ref,'link')}</details>`)
}

async function proofSettings(){
 const {codes}=await api('proof-settings')
 dialog('收款人比对设置',`<p>按收款码分别设置。同一收款码下的所有资料都会同步生效，修改昵称不会改变收款人。</p>
 <p class="notice">买家提交未重复的图片后即解锁。填写账单显示的收款人全称（含遮挡符号），仅用于事后比对。截图可能被伪造，实际收入请在微信中复核。</p>
 ${codes.map(c=>`<form class="proof-setting" data-form="proof-settings" data-id="${c.id}">
 <div class="flex between"><b>${esc(c.label)} · #${c.id}</b><small>${c.name?'已设置比对名':'未设置比对名'}</small></div>
 ${fld('账单收款人（选填）','payee',c.name||'',48,false,'与微信账单一致')}
 ${submit('保存此收款码设置')}</form>`).join('')||'<p>请先添加微信收款码，或在发布收费资料时上传。</p>'}
 ${btn('receiptBook','管理我的收款码','','light')}`)
}

function orderState(o){
 if(o.pointRefunded)return '已退回积分'
 if(o.pointPaid)return '积分已结算'
 if(o.followState==='due')return '等待付款人核对'
 if(o.followState==='submitted')return '已补交 · 已解锁待对账'
 if(o.status==='confirmed')return o.proofMode==='auto'?'已解锁 · 待对账':'已核实到账'
 if(o.status==='paid'&&o.proofMode==='review')return '已有截图 · 请联系收款人'
 if(o.status==='paid')return o.seller?'未收到截图 · 待人工核实':'未提交截图 · 可补传'
 return o.proofMode==='rejected'?'未查到款项 · 请核对':'待付款或待重新核对'
}
function saleSummary(list){
 const exchanged=list.filter(o=>o.pointPaid)
 const closed=list.filter(o=>o.status==='confirmed'&&!o.pointPaid)
 const verified=closed.filter(o=>o.proofMode!=='auto')
 const total=entries=>'¥'+(entries.reduce((n,o)=>n+o.amount,0)/100).toFixed(2)
 return `<div class="sales-summary">
 <div><small>微信订单</small><strong>${closed.length} 单</strong></div>
 <div><small>微信订单金额</small><strong>${total(closed)}</strong></div>
 <div><small>已核实到账 · ${verified.length} 单</small><strong>${total(verified)}</strong></div>
 </div><div class="earned-sales"><b>积分兑换 · ${exchanged.length} 单</b><span>每笔奖励 1 积分 · 已退回 ${exchanged.filter(o=>o.pointRefunded).length} 单</span>${btn('wallet','积分明细','','link')}</div><p class="hint">微信订单金额含提交截图后解锁的订单，其中 ${closed.length-verified.length} 单尚未对账。另有 ${list.filter(o=>o.status==='paid').length} 单待人工核实。请以微信账单为准。</p>`
}
function reviewActions(o){
 if(o.pointPaid)return ''
 if(!o.seller){
  if(o.followState==='due')return btn('repay','去补缴',o.id,'primary')
  if(o.deleted)return ''
  if(o.status==='paid'&&!o.proofMode)return btn('item','补传原截图',o.item,'primary')
  return o.status==='confirmed'?btn('item','获取资料',o.item,'primary'):''
 }
 const confirm=o.proofMode==='auto'?btn('verify-proof','我已核实到账',o.id,'primary'):o.status==='paid'&&!o.deleted?btn('confirm','确认到账',o.id,'primary'):''
 if(!confirm)return ''
 if(o.followState)return confirm+btn('withdraw-payment','撤回提醒',o.id,'link')
 return confirm+(o.payable?btn('askPayment','未到账，联系补缴',o.id,'link'):'')+(o.status==='paid'?btn('reject','退回核对',o.id,'link'):'')
}
function orders(){
 const seller=tab==='收款核实'
 const priority=o=>seller?Number(o.followState==='submitted')*4+Number(o.status==='paid'&&!o.followState)*3+Number(!!o.proofWarning)*2+Number(o.proofMode==='auto'):Number(o.followState==='due')
 const list=S.orders.filter(o=>!!o.seller===seller).sort((a,b)=>priority(b)-priority(a)||(b.pointPaid||b.created)-(a.pointPaid||a.created))
 return `<div class="flex between"><h2>${tab}</h2>${seller?btn('checkBills','核对提醒','','link')+btn('proofSettings','收款人比对设置','','light'):''}${btn('refresh','刷新状态','','link')}</div>
 ${seller?saleSummary(list):'<p class="hint">付款后在资料详情页提交截图即可解锁。已扣款请勿重复付款。</p>'}`+
 list.map(o=>`<article class="entry">
 ${o.deleted?'<strong>资料已删除 · 仅供对账</strong>':btn('item',esc(o.title),o.item,'title')}
 <p>${o.pointPaid?pointsText(o.amount):money(o.amount)} · ${esc(o.ref)} · ${day(o.pointPaid||o.created)} · ${seller?'买家 '+memberLink(o.buyer,o.buyerName):'收款人 '+memberLink(o.sellerId,o.sellerName||'上传者')}</p>
 <div class="flex"><b>${orderState(o)}</b>${seller&&o.proofWarning?'<strong class="ink-red">请重点核对付款记录</strong>':''}${btn('paymentRecord',o.pointPaid?'兑换记录':'付款记录',o.id,'light')}${btn('chat',seller?'私聊买家':'私聊收款人',seller?o.buyer:o.sellerId,'link')}${reviewActions(o)}</div></article>`).join('')+(list.length?'':empty('暂无订单'))
}

async function paymentRecord(id){
 const o=S.orders.find(v=>v.id==id)
 if(!o)return toast('请刷新订单列表')
 if(o.pointPaid)return pointOrder(o)
 const r=await api('proof/'+id)
 const stamp=t=>t?new Date(t*1000).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false}):'未识别'
 const rows=[['买家',o.buyerName],['订单号',o.ref],['订单金额',money(o.amount)],['下单时间',stamp(o.created)]]
 if(r.mode)rows.push(['提交时间',stamp(r.submitted)],['截图金额',r.cents==null?'未识别':'¥'+(r.cents/100).toFixed(2)],['收款人',r.payee||'未识别'],['付款时间',stamp(r.paid_at)],['交易单号',r.suffix?'尾号 '+r.suffix:'未识别'])
 dialog('付款记录',`<div><h3>${esc(o.title||'资料已删除')}</h3><small>${orderState(o)} · 北京时间</small></div>
 <div class="flex">${o.seller?memberLink(o.buyer,o.buyerName):memberLink(o.sellerId,o.sellerName)}${btn('chat',o.seller?'私聊买家':'私聊收款人',o.seller?o.buyer:o.sellerId,'link')}</div>
 ${extraBills(o,r.extras,stamp)}
 <dl class="bill-fields">${rows.map(([k,v])=>`<dt>${k}</dt><dd>${esc(v)}</dd>`).join('')}</dl>
 ${r.reason?'<p class="notice">对账提示 · '+esc(r.reason)+'</p>':''}
 ${r.hasImage?`<details><summary>查看付款截图 · 提交后保留 7 天</summary><img class="bill-image" src="/api/proof/${id}/image" alt="买家提交的付款截图"></details>`:r.reason==='请查看补交的凭证'?'':r.mode?'<small>截图已过期或不可用</small>':'<small>此订单暂无截图</small>'}
 <small>截图文字识别无法证明真实到账，请以微信交易记录为准。</small><div class="flex">${reviewActions(o)}</div>`)
}
