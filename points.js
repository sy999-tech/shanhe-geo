'use strict'

const pointLabels={checkin:'每日签到',answer:'互助回答',upload:'上传资料',sale:'作品被兑换',refund:'资料删除退分',sale_removed:'兑换奖励收回',sale_restore:'兑换奖励恢复',redeem:'兑换资料',restore:'重新上架',upload_removed:'资料下架或删除',answer_removed:'回答已删除'}
const pointsText=value=>Number(value).toLocaleString('zh-CN',{maximumFractionDigits:1})+' 积分'

function checkinButton(){
 return S.points.checked?'<span class="checked-today">今日已签到</span>':btn('checkin','签到 +0.5','','primary')
}
function pointShortcut(){
 if(!S.points)return ''
 return `<div class="point-shortcut">${btn('wallet',ic('compass',18)+'<b>'+pointsText(S.points.balance)+'</b>','','balance-link','查看我的积分')}${checkinButton()}</div>`
}
function openWallet(){
 modal.close();navigate('我的空间');tab='我的积分';shell()
 if(innerWidth<841)$('#results').scrollIntoView({block:'start'})
 else window.scrollTo(0,0)
}
function pointRows(data){
 return data.entries.map(e=>`<div class="point-row"><div><b>${pointLabels[e.kind]||'积分变动'}</b>
 <small>${esc(e.detail)}</small></div>
 <div><strong class="${e.amount>0?'earned':'spent'}">${e.amount>0?'+':''}${e.amount}</strong>
 <small>${new Date(e.created*1000).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false,timeZone:'Asia/Shanghai'})}</small></div></div>`).join('')+
 (data.more?btn('morePoints','查看更多记录',data.entries.at(-1).id,'link more-points'):'')
}
async function pointHistory(before=''){
 const box=$('#point-history')
 if(!box)return
 const data=await api('points'+(before?'?before='+before:''))
 if(box!==$('#point-history')||data.uid!==S.user?.id)return
 box.querySelector('.more-points')?.remove()
 if(!before)box.replaceChildren()
 box.insertAdjacentHTML('beforeend',pointRows(data)||'<p class="hint">还没有积分记录，今天签到即可获得 0.5 积分。</p>')
}
function wallet(el){
 const p=S.points
 el.innerHTML=`<h2>我的积分</h2>
 <div class="wallet-top"><div><span>当前余额</span><strong>${pointsText(p.balance)}</strong></div>${checkinButton()}</div>
 <p class="hint">每 100 积分可兑换标价 1 元的资料。积分仅限站内使用，不能提现。</p>
 <div class="earn-list">
 <div><div><b>每日签到</b><small>每天一次，北京时间零点更新</small></div><strong>+0.5</strong></div>
 <div><div><b>回答互助问题</b><small>回复他人的问题，每个问题限一次</small></div><strong>+0.5</strong>${btn('page','去回答','互助社区','link')}</div>
 <div><div><b>上传资料</b><small>公开发布，全站相同文件或链接不可重复发布</small></div><strong>+2</strong>${btn('upload','去上传','','link')}</div>
 <div><div><b>作品被兑换</b><small>每笔积分订单固定奖励，与资料标价无关</small></div><strong>+1</strong></div>
 </div>
 <p class="hint">回答被删除、资料被下架或删除时会扣回对应奖励。资料重新上架会恢复奖励。若余额为负，后续积分会先补足差额。</p>
 <div class="flex between"><h3>积分明细</h3><small>北京时间</small></div><div id="point-history" aria-live="polite">正在加载…</div>`
 pointHistory().catch(e=>{if($('#point-history'))$('#point-history').textContent=e.message})
}
function redemptionChoice(x,o){
 if(!x.owner||!S.points||!x.price)return ''
 const previous=S.orders.find(row=>row.id===o?.id)
 if(previous?.proofMode||previous?.followState)return ''
 const missing=x.price-S.points.balance
 return `<div class="redeem-choice"><div><b>积分兑换 · ${pointsText(x.price)}</b>
 <small>余额 ${pointsText(S.points.balance)}${missing>0?'，还差 '+pointsText(missing):''}</small></div>
 ${missing>0?btn('wallet','赚积分','','light'):btn('redeem','用积分兑换',x.id+'|'+x.price+'|'+(o?.ref||''),'light')}</div>`
}
async function redeemItem(v){
 const [id,price,ref]=v.split('|'),x=it(id)
 if(!x||x.price!==Number(price))throw Error('资料价格已更新，请重新打开')
 const left=S.points.balance-x.price
 if(left<0)throw Error('积分不足，请刷新后再试')
 const warning=ref?'你曾打开微信收款码，如已转账请取消本次兑换，提交微信凭证。\n':''
 if(!confirm(warning+'确认花费 '+pointsText(x.price)+' 兑换《'+x.displayTitle+'》？\n兑换后剩余 '+pointsText(left)+'，无需再微信付款。'))return
 const result=await api('redeem',{id,price,ref})
 await load();await detail(id)
 toast('兑换成功，已扣除 '+pointsText(result.spent))
}
function pointOrder(o){
 dialog('积分兑换记录',`<h3>${esc(o.title||'资料已删除')}</h3>
 <dl class="bill-fields"><dt>订单号</dt><dd>${esc(o.ref)}</dd><dt>兑换价格</dt><dd>${pointsText(o.amount)}</dd>
 ${o.seller?'<dt>兑换奖励</dt><dd>1 积分</dd>':''}
 <dt>兑换时间</dt><dd>${new Date(o.pointPaid*1000).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai'})}</dd></dl>
 <small>${o.pointRefunded?"作品已删除，积分已原路退回，兑换奖励已收回。":"已用积分结算，无需微信付款或核实。"}</small>${btn('wallet','查看积分明细','','light')}`)
}

async function duplicateReport(){
 let result
 dialog('资料查重','<p id="scan-state">正在核对站内文件与网盘链接…</p>')
 const box=$('#scan-state')
 do{
  result=await api('duplicates',{})
  if(!modal.open||$('#scan-state')!==box)return
  box.textContent='已核对 '+result.indexed+' 份，还有 '+result.pending+' 份待核对'
 }while(result.pending&&!result.failures)
 const groups=result.groups.map((ids,i)=>`<section class="matching-items"><h3>重复组 ${i+1} · ${ids.length} 份</h3>
 ${ids.map(id=>{const x=it(id);return x?btn('item',esc(x.displayTitle)+' · '+esc(x.author)+' · #'+id,id,'link'):''}).join('')}</section>`).join('')
 dialog('资料查重',`<h3>已核对 ${result.indexed} 份 · ${result.groups.length} 组重复</h3>
 <p>按文件内容和网盘地址比对。不同链接指向的文件及重新打包、重新导出的版本可能无法识别。历史记录保留，点击标题可核对。</p>
 ${result.pending?'<p class="notice">仍有 '+result.pending+' 份暂未读到，请稍后重试。</p>':''}
 ${groups||'<p class="hint">已核对范围内未发现重复资料。</p>'}`)
}

// Queue only on sign-in or session restore. Ordinary renders must never re-open this dialog.
let pointsInviteFor=null
function queuePointsInvite(fresh){
 pointsInviteFor=null
 if(!S?.user||S.user.guest||!S.points||S.points.inviteMuted||page!=='资料库'||location.hash||dueOrders().length)return
 const uid=S.user.id
 try{
  if(!fresh&&sessionStorage.getItem('shanhe-points-invite-v1-'+uid)===S.points.inviteWeek)return
 }catch{}
 pointsInviteFor=uid
}
function showPointsInvite(){
 if(pointsInviteFor==null||modal.open)return false
 const uid=pointsInviteFor
 pointsInviteFor=null
 if(uid!==S?.user?.id||S.user.guest||!S.points||S.points.inviteMuted||page!=='资料库'||location.hash||dueOrders().length)return false
 dialog('上传资料，赚积分',`<section class="points-invite">
 <div class="invite-map">
 <h3>积分可以兑换资料</h3>
 <p>每 100 积分可兑换标价 1 元的资料。</p>
 </div>
 <p>每上传一份不重复的资料，获得 <strong>2 积分</strong>。分享一份你整理的复习笔记，让同学少走弯路。</p>
 <small>仅分享你有权发布的内容。资料下架或删除后，上传奖励会收回。</small>
 <div class="flex between">${btn('pointsNews',ic('broadcast',17)+'查看公告，了解详情','','link')}${btn('upload',ic('upload',17)+'上传资料','','primary')}</div>
 ${btn('mutePointsWeek','本周不再提醒','','link week-mute')}
 </section>`)
 try{sessionStorage.setItem('shanhe-points-invite-v1-'+uid,S.points.inviteWeek)}catch{}
 return true
}
function goPointsNews(){
 modal.close()
 navigate('公告栏')
 shell()
 const news=[...document.querySelectorAll('.dispatch')]
 const article=news.find(el=>/积分.{0,10}兑换/.test(el.querySelector('p')?.textContent||''))||
    news.find(el=>el.textContent.includes('积分'))
 if(!article){window.scrollTo(0,0);return}
 const rule=[...article.querySelectorAll('p strong')].find(el=>el.textContent.trim()==='积分')
 const target=rule||article
 target.tabIndex=-1
 target.focus({preventScroll:true})
 target.scrollIntoView({block:rule?'center':'start'})
}
