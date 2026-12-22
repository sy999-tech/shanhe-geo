'use strict'

function proofCheckout(x,o,automatic){
 return `<p>微信扫码直接付给上传者 <b>${money(x.price)}</b><br>付款备注请填写订单号 <b>${esc(o.ref)}</b></p>
 <img class="qr" src="/qr/${x.id}?ref=${esc(o.ref)}" alt="上传者的微信收款码">
 <form class="bill-upload" data-form="proof" data-id="${o.id}" data-item="${x.id}">
 <input type="hidden" name="ref" value="${esc(o.ref)}">
 <h3>${automatic?'上传凭证，审核通过即解锁':'上传凭证，等待上传者核实'}</h3>
 <small>在微信账单中打开这笔付款的详情。请保留成功状态、金额、收款人、付款时间和交易单号，裁掉余额及无关信息。</small>
 <label>账单截图 · 最多 5 MB<input required name="proof" type="file" accept="image/png,image/jpeg,image/webp"></label>
 <small>提交后仅你和上传者可查看截图，7 天后失效。由本站识别，识别结果仅保留单号尾号和查重摘要。识别不全时转人工核实，请勿重复付款。</small>
 ${submit('提交付款截图')}</form>
 ${btn('paid','已付款，改为人工核实',o.id+'|'+x.id+'|'+o.ref,'link')}`
}

async function proofSettings(){
 const {codes}=await api('proof-settings')
 dialog('截图审核设置',`<p>按收款码分别设置。同一收款码下的所有资料都会同步生效，修改昵称不会改变收款人。</p>
 <p class="notice">填写买家微信账单显示的收款人全称，含遮挡符号。保存后，符合条件的截图会自动解锁资料。截图可能被伪造，实际收入请在微信中复核。</p>
 ${codes.map(c=>`<form class="proof-setting" data-form="proof-settings" data-id="${c.id}">
 <div class="flex between"><b>${esc(c.label)} · #${c.id}</b><small>${c.name?'自动解锁已开启':'人工核实'}</small></div>
 ${fld('收款人（留空保存即关闭）','payee',c.name||'',48,false,'与微信账单一致')}
 ${submit('保存此收款码设置')}</form>`).join('')||'<p>请先添加微信收款码，或在发布收费资料时上传。</p>'}
 ${btn('receiptBook','管理我的收款码','','light')}`)
}

function orderState(o){
 if(o.status==='confirmed')return o.proofMode==='auto'?'凭证通过 · 待对账':'已核实到账'
 if(o.status==='paid')return '待人工核实'
 return o.proofMode==='rejected'?'未查到款项 · 请核对':'待付款或待重新核对'
}
function saleSummary(list){
 const closed=list.filter(o=>o.status==='confirmed')
 const verified=closed.filter(o=>o.proofMode!=='auto')
 const total=entries=>'¥'+(entries.reduce((n,o)=>n+o.amount,0)/100).toFixed(2)
 return `<div class="sales-summary">
 <div><small>成交订单</small><strong>${closed.length} 单</strong></div>
 <div><small>成交金额</small><strong>${total(closed)}</strong></div>
 <div><small>已核实到账 · ${verified.length} 单</small><strong>${total(verified)}</strong></div>
 </div><p class="hint">成交含截图已通过的订单，其中 ${closed.length-verified.length} 单尚未对账。另有 ${list.filter(o=>o.status==='paid').length} 单待人工核实。请以微信账单为准。</p>`
}
function reviewActions(o){
 if(!o.seller)return ''
 if(o.proofMode==='auto')return btn('verify-proof','我已核实到账',o.id,'primary')
 if(o.status==='paid'&&!o.deleted)return btn('confirm','确认到账',o.id,'primary')+btn('reject','未查到',o.id,'link')
 return ''
}
function orders(){
 const seller=tab==='收款核实'
 const list=S.orders.filter(o=>!!o.seller===seller).sort((a,b)=>b.created-a.created)
 return `<div class="flex between"><h2>${tab}</h2>${seller?btn('proofSettings','截图审核设置','','light'):''}${btn('refresh','刷新状态','','link')}</div>
 ${seller?saleSummary(list):'<p class="hint">付款后可在资料详情页提交截图。等待核实时请勿重复付款。</p>'}`+
 list.map(o=>`<article class="entry">
 ${o.deleted?'<strong>资料已删除 · 仅供对账</strong>':btn('item',esc(o.title),o.item,'title')}
 <p>${money(o.amount)} · ${esc(o.ref)} · ${day(o.created)} · 买家 ${esc(o.buyerName)}</p>
 <div class="flex"><b>${orderState(o)}</b>${btn('paymentRecord','付款记录',o.id,'light')}${o.status==='paid'?reviewActions(o):''}</div></article>`).join('')+(list.length?'':empty('暂无订单'))
}

async function paymentRecord(id){
 const o=S.orders.find(v=>v.id==id)
 if(!o)return toast('请刷新订单列表')
 const r=await api('proof/'+id)
 const stamp=t=>t?new Date(t*1000).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false}):'未识别'
 const rows=[['买家',o.buyerName],['订单号',o.ref],['订单金额',money(o.amount)],['下单时间',stamp(o.created)]]
 if(r.mode)rows.push(['提交时间',stamp(r.submitted)],['截图金额',r.cents==null?'未识别':'¥'+(r.cents/100).toFixed(2)],['收款人',r.payee||'未识别'],['付款时间',stamp(r.paid_at)],['交易单号',r.suffix?'尾号 '+r.suffix:'未识别'])
 dialog('付款记录',`<div><h3>${esc(o.title||'资料已删除')}</h3><small>${orderState(o)} · 北京时间</small></div>
 <dl class="bill-fields">${rows.map(([k,v])=>`<dt>${k}</dt><dd>${esc(v)}</dd>`).join('')}</dl>
 ${r.reason?'<p class="notice">提交时需复核 · '+esc(r.reason)+'</p>':''}
 ${r.hasImage?`<details><summary>查看付款截图 · 提交后保留 7 天</summary><img class="bill-image" src="/api/proof/${id}/image" alt="买家提交的付款截图"></details>`:r.mode?'<small>截图已过期或不可用</small>':'<small>此订单暂无截图</small>'}
 <small>截图文字识别无法证明真实到账，请以微信交易记录为准。</small><div class="flex">${reviewActions(o)}</div>`)
}
