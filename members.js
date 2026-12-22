'use strict'
const memberFilters={all:'全部账号',member:'普通成员',today:'今日新增',week:'近 7 日登录',authors:'有上传',normal:'正常',suspended:'已停用',admin:'开发者'}
const memberActions={suspend:'停用账号',restore:'恢复账号',logout:'退出所有设备'}
const memberDate=stamp=>stamp?new Date(stamp*1000).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}):'未记录'
let memberQuery,memberRequest=0
function memberSummaryBar(){
 return `<section id="people" aria-label="用户管理">
 <div class="flex between"><h2>用户管理</h2>${btn('members','查看全部用户'+ic('arrow',16),'all','link')}</div>
 <div id="peopleStats" class="people-stats">正在获取注册人数…</div></section>`
}
function displayMemberStats(d){
 const box=$('#peopleStats')
 if(!box||!S?.user?.admin)return
 box.innerHTML=[['all','注册账号',d.total,'其中普通成员 '+d.members+' 人'],['today','今日新增',d.today,'北京时间'],['week','近 7 日登录',d.week,'按账号去重'],['authors','上传者',d.authors,'不含资料库导入'],['suspended','已停用',d.suspended,'可恢复']].map(([k,label,count,hint])=>btn('members',`<span>${label}</span><b>${count}</b><small>${hint}</small>`,k,'people-stat')).join('')
}
async function refreshMemberStats(){
 const box=$('#peopleStats')
 if(!box||!S?.user?.admin)return
 try{
  const data=await api('members',{view:'summary'})
  if(box.isConnected)displayMemberStats(data.summary)
 }catch(err){if(box.isConnected)box.textContent=err.message}
}
setInterval(()=>{if(!document.hidden&&!modal.open&&$('#peopleStats'))refreshMemberStats()},60000)
function openMembers(filter){
 if(!S?.user?.admin)return
 if(filter||!memberQuery)memberQuery={filter:filter||'all',sort:'new',q:'',page:1}
 const {q,sort}=memberQuery
 const choices=(obj,v)=>Object.entries(obj).map(([key,name])=>`<option value="${key}" ${v===key?'selected':''}>${name}</option>`).join('')
 dialog('用户管理',`<section id="directory">
 <form id="memberSearch" autocomplete="off">
 <input type="search" aria-label="查找用户" placeholder="姓名、学号或昵称" maxlength="64" value="${esc(q)}" name="keyword">
 <select name="scope" aria-label="用户筛选">${choices(memberFilters,memberQuery.filter)}</select>
 <select name="ordering" aria-label="排序">${choices({new:'注册顺序倒序',login:'最近登录优先',uploads:'上传最多优先'},sort)}</select>
 ${submit('搜索')}</form>
 <div id="memberRows" aria-live="polite"></div>
 <small>注册账号含开发者，游客不计入。时间按北京时间显示。旧账号的注册日期未记录，登录统计从本次更新开始。姓名与学号由用户自行填写。</small>
 </section>`)
 const form=$('#memberSearch')
 const search=()=>{
  memberQuery={filter:form.elements.scope.value,sort:form.elements.ordering.value,q:form.elements.keyword.value.trim(),page:1}
  fetchMembers()
 }
 form.onsubmit=e=>{e.preventDefault();e.stopPropagation();search()}
 form.onchange=e=>{if(e.target.tagName==='SELECT')search()}
 form.elements.keyword.onsearch=search
 fetchMembers()
}
async function fetchMembers(page=memberQuery.page){
 const box=$('#memberRows'),req=++memberRequest
 if(!box)return
 box.textContent='加载中…'
 try{
  const d=await api('members',{...memberQuery,page})
  if(!box.isConnected||req!==memberRequest)return
  memberQuery.page=d.page
  displayMemberStats(d.summary)
  box.innerHTML=`<div class="people-caption flex between"><b>共 ${d.count} 个账号</b>${btn('memberPage','刷新',d.page,'link')}</div>
  <div class="people-grid people-head"><span>昵称 / 学号</span><span>注册时间</span><span>最近登录</span><span>上传</span><span>状态</span><span></span></div>
  ${d.users.map(u=>`<button type="button" data-act="member" data-v="${u.id}" class="people-grid person">
   <span><b>${esc(u.alias)}</b><small>${esc(u.student)}</small></span>
   <span><i>注册 </i>${memberDate(u.joined)}</span><span><i>登录 </i>${memberDate(u.last_login)}</span>
   <span><i>上传 </i>${u.uploads}</span><span class="person-badge ${u.suspended?'off':''}">${u.admin?'开发者':u.suspended?'已停用':'正常'}</span>${ic('more',16)}
  </button>`).join('')||empty('没有找到符合条件的用户')}
  <div class="people-pages flex between">${d.page>1?btn('memberPage','上一页',d.page-1,'link'):'<span></span>'}<small>第 ${d.page} / ${d.pages} 页</small>${d.page<d.pages?btn('memberPage','下一页',d.page+1,'link'):'<span></span>'}</div>`
  modal.scrollTop=0
 }catch(e){if(box.isConnected&&req===memberRequest)box.textContent=e.message}
}
async function openMember(id){
 const current=modal.firstElementChild
 const {user:u,counts:c,history}=await api('member',{id})
 if(!modal.open||current!==modal.firstElementChild||!S?.user?.admin)return
 const cards=[['注册时间',memberDate(u.joined)],['最近登录',memberDate(u.last_login)],['上传资料',u.uploads+' 份'],['待核实收款',c.pending+' 笔'],['社区需求',c.posts+' 条'],['评论与回复',c.comments+' 条']]
 dialog('账号详情',`<div id="memberProfile">
 ${btn('members','‹ 返回用户列表','','link')}
 <div class="person-title"><h2>${esc(u.alias)}</h2><span class="person-badge ${u.suspended?'off':''}">${u.admin?'开发者':u.suspended?'已停用':'正常'}</span></div>
 <p>${esc(u.name)}　${esc(u.student)}</p>
 <dl class="person-facts">${cards.map(([name,val])=>`<div><dt>${name}</dt><dd>${val}</dd></div>`).join('')}</dl>
 ${u.admin?'<small>开发者账号受保护，无法在这里停用或强制退出。</small>':`<div class="flex">${(u.suspended?['restore']:['logout','suspend']).map(a=>btn('memberAction',memberActions[a],a,a==='suspend'?'light caution':'light')).join('')}</div>
 <form id="memberActionForm" hidden><p class="notice"></p>${area('操作原因（仅开发者可见）','reason','',200,true)}<div class="flex">${submit('确认操作')}${btn('memberCancel','取消','','link')}</div></form>`}
 ${history.length?'<h3>最近操作</h3>'+history.map(e=>`<div class="person-log"><b>${memberActions[e.action]}</b><small>${memberDate(e.created)}</small><p>${richText(e.reason)}</p></div>`).join(''):''}
 </div>`)
 const form=$('#memberActionForm')
 if(!form)return
 form.onsubmit=async e=>{
  e.preventDefault();e.stopPropagation()
  const b=form.querySelector('[type=submit]'),action=form.dataset.operation
  if(!action||b.disabled)return
  b.disabled=true
  try{
   await api('member-action',{id:u.id,action,version:u.version,reason:encodedText(form.elements.reason)})
   refreshMemberStats()
   if(modal.open&&form.isConnected)await openMember(u.id)
   toast('已完成操作并记录原因')
  }catch(err){toast(err.message)}finally{b.disabled=false}
 }
 form.dataset.pending=c.pending
}
function memberAction(operation){
 const form=$('#memberActionForm')
 form.hidden=!operation
 form.dataset.operation=operation
 form.reset()
 if(!operation)return
 const pending=Number(form.dataset.pending)
 const note={suspend:'将立即退出此账号的所有设备，暂停登录和新收款。已有资料与订单保留。'+(pending?'该账号有 '+pending+' 笔待核实收款，停用后将无法处理。':''),restore:'恢复后，用户可用原密码重新登录。',logout:'此账号所有设备将退出，用户可以重新登录。'}
 form.querySelector('p').textContent=note[operation]
 form.querySelector('[type=submit]').textContent='确认'+memberActions[operation]
 form.elements.reason.focus()
}
