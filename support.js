const sole='目前网站由作者一人运营，回复可能不及时，敬请谅解。'
async function helpdesk(){
 const result=await api('tickets')
 dialog('客服与问题反馈',`<p>${sole}</p><small>仅你和开发者可见。请勿填写密码、付款码等敏感信息。</small>
 <form data-form="tickets">${area('反馈内容','body','',1500,true)}${submit('发送反馈')}</form>
 <hr><h3>${S.user.admin?'全部反馈':'我的反馈'}</h3>
 ${result.list.map(x=>`<div class="comment"><small>${esc(x.alias)} · ${day(x.created)} · ${x.reply?'已回复':'待回复'}</small><p>${richText(x.body)}</p>
 ${x.reply?'<div class="notice">开发者回复<br>'+richText(x.reply)+'</div>':''}
 ${S.user.admin?`<form data-form="reply" data-id="${x.id}">${area('回复','reply',x.reply,1500,true)}${submit('发送回复')}</form>`:''}</div>`).join('')||'<small>暂无反馈</small>'}`)
}
async function tip(){
 if(S.user.guest){
  dialog('支持山河集','<p>感谢你支持资料整理与网站维护。登录后即可查看开发者的微信收款码，打赏完全自愿。</p>'+btn('logout','前往登录','','primary'))
  return
 }
 const {ready}=await api('tip')
 dialog('打赏开发者',`<p>感谢支持山河集的运营与维护。打赏完全自愿，不影响账号权限或资料获取。</p>
 <div class="access">${ready?'<img class="qr" src="/tip.png" alt="开发者微信收款码"><small>微信扫码，自选金额，请先核对收款人。</small>':'开发者尚未设置打赏收款码。'}</div>
 ${S.user.admin?`<form data-form="tip"><label>开发者微信收款码 · 限 5 MB<input type="file" required name="qr" accept="image/png,image/jpeg,image/webp"></label>${submit(ready?'替换收款码':'设置收款码')}</form>${ready?btn('clearTip','撤下收款码','','link'):''}`:''}`)
}
function sendBack(i){
 dialog('退回修改',`<h3>${esc(it(i).title)}</h3><p>退回后，作者可根据原因修改再发布，已解锁的用户仍可访问。</p>
 <form data-form="return" data-id="${i}"><label>常用原因<select id="reasonChoice">${opt(['自定义','分区不合适，请修改资料目录。','定价过高，请降低金额。','请补全资料说明和作者信息。','链接已失效，请更新。'])}</select></label>
 ${area('退回原因（仅作者与开发者可见）','reason','',600,true)}${submit('确认退回')}</form>`)
 $('#reasonChoice').onchange=e=>{$('[name=reason]').value=e.target.selectedIndex?e.target.value:''}
}
function folderPicker(f,initial={}){
 const wrap=$('#folderPicker')
 if(!wrap)return
 const selected=(f||'').split('/')
 wrap.innerHTML=''
 let prefix=roots.includes(selected[0])?selected[0]:''
 for(const radio of document.querySelectorAll('#uploadRoots input')){
  radio.checked=radio.value===prefix
  radio.onchange=()=>folderPicker(radio.value,initial)
 }
 for(let i=1;prefix&&i<7;i++){
  const choices=children(prefix)
  if(!choices.length)break
  const sel=document.createElement('select')
  const labels=selected[0]==='学科课程'?(selected[1]==='拓展与补充'?['栏目','补充方向','课程','资料类型']:['栏目','课程大类','课程类别','具体课程','资料类型']):selected[1]==='培养方案'?['栏目','教务分类','入学年级','培养方向']:['栏目',selected[0]==='教学资源'?'教学分类':'教务分类','子分类']
  const label=document.createElement('label')
  label.textContent=labels[i]||'子分类'
  sel.setAttribute('aria-label',label.textContent)
  sel.required=true
  const choice=choices.includes(selected[i])?selected[i]:''
  sel.innerHTML='<option value="">请选择</option>'+opt(choices,choice)
  sel.value=choice
  const parent=prefix
  sel.onchange=()=>folderPicker(sel.value?(parent?parent+'/':'')+sel.value:parent,initial)
  label.append(sel);wrap.append(label)
  if(!choice)break
  prefix+=(prefix?'/':'')+choice
 }
 const complete=!!prefix&&S.folders.includes(prefix)&&!children(prefix).length
 $('#folderValue').value=complete?prefix:''
 for(const id of ['nameFields','stageFields','resourceContent']){
  const field=$('#'+id)
  field.disabled=!complete
  field.hidden=!complete
 }
 $('#chooseFirst').hidden=complete
 $('.sample-name').hidden=!complete
 const audience=$('#audienceField select')
 const root=selected[0]
 if(audience.dataset.root!==root){
  audience.dataset.root=root
  audience.innerHTML=opt(S.audiences[root]||[],initial.audience)
 }
 schoolForm(prefix,initial)
 const isPlan=prefix.startsWith('教务资料/培养方案')||inSchool(prefix)
 $('#academicRange').hidden=audience.disabled=isPlan
 $('#planRange').hidden=!isPlan||inSchool(prefix)
 $('#planRange').textContent='本科 · '+(selected[2]||'通用')
 $('#yrField').hidden=isPlan
 $('[name=cohort]').disabled=isPlan
 const zipGuide=$('#zipGuide')
 const zip=complete&&(prefix.endsWith('/数据')||(prefix.startsWith('学科课程/')&&prefix.endsWith('/PPT')))
 zipGuide.hidden=!zip
 zipGuide.textContent=prefix.endsWith('/数据')?'同组数据及配套文件请合成一个 ZIP 上传。':'每门课程请上传一个 ZIP，内含 PPT、PPTX 或 PDF。'
 const file=$('[name=file]')
 if(file){
   if(!file.dataset.formats)file.dataset.formats=file.accept
   file.accept=zip?'.zip':file.dataset.formats
   if(zip&&file.files[0]&&!file.files[0].name.toLowerCase().endsWith('.zip'))file.value=''
 }
 const exam=complete&&prefix.endsWith('/期末资料')
 $('#examGrade').hidden=!exam
 $('[name=grade]').disabled=!exam
 if(!exam)$('[name=grade]').value=''
 const trail=$('#folderTrail')
 const custom=$('[name=custom]')
 const syncTrail=()=>{const names=prefix.split('/');if(!custom.disabled&&custom.value.trim())names[names.length-1]=custom.value.trim();trail.textContent=complete?names.join(' › '):prefix?'请继续选择具体分类':'请先选择栏目'}
 custom.oninput=syncTrail
 const other=complete&&prefix.endsWith('/其他资料')
 $('#customWrap').hidden=!other
 custom.disabled=!other
 syncTrail()
 updateNameSample()
}

async function showContact(){
 const {contact}=await api('contact')
 dialog('开发者信息',`<p>${richText(contact)||'暂未设置联系方式'}</p><p class="notice">${sole}</p>${btn('support','提交问题反馈','','link')}
 ${S.user.admin?`<form data-form="contact">${area('编辑联系信息（仅登录后可见）','contact',contact,350)}${submit('保存')}</form>`:''}`)
}
