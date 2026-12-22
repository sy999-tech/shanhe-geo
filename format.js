'use strict'

// Formatting is plain text plus a two-bit style per run. Never render stored HTML.
const richPrefix='⟦SH1⟧'
function textRuns(value){
 const s=String(value??'')
 if(s.startsWith(richPrefix)){
  try{
   const runs=JSON.parse(s.slice(richPrefix.length))
   if(Array.isArray(runs)&&runs.every(r=>Array.isArray(r)&&r.length===2&&[0,1,2,3].includes(r[0])&&typeof r[1]==='string'))return runs
  }catch{}
 }
 return [[0,s]]
}
function plainText(value){return textRuns(value).map(r=>r[1]).join('')}
function richText(value,limit=Infinity){
 return textRuns(value).map(([mask,text])=>{
  if(limit<=0)return ''
  const part=text.slice(0,limit)
  limit-=part.length
  const escaped=esc(part)
  const body=mask&1?'<strong class="ink-bold">'+escaped+'</strong>':escaped
  return mask&2?'<span class="ink-red">'+body+'</span>':body
 }).join('')
}
function writing(label,name,value='',max=1200,required=false,placeholder='',rows=3,visible=true){
 const runs=textRuns(value),plain=runs.map(r=>r[1]).join('')
 const marks=runs.map(([style,t])=>String(style).repeat(t.length)).join('')
 const styled=/[123]/.test(marks)
 return `<div class="writing">${visible?'<b>'+esc(label)+'</b>':''}
 <div class="pen-tools" role="group" aria-label="选中文字设置格式">
 <button type="button" data-ink="1" aria-pressed="false" title="选中文字加粗或取消加粗"><b>B</b> 加粗</button>
 <button type="button" data-ink="2" aria-pressed="false" title="选中文字标红或取消标红"><b>A</b> 标红</button>
 <button type="button" data-ink="0" title="清除所选文字的格式">清除格式</button></div>
 <textarea aria-label="${esc(label)}" name="${esc(name)}" rows="${rows}" maxlength="${max}" ${required?'required':''}
 placeholder="${esc(placeholder)}" data-marks="${marks}">${esc(plain)}</textarea>
 <div class="ink-preview" ${styled?'':'hidden'}><small>效果预览</small><p>${styled?richText(value):''}</p></div></div>`
}
const pens=new WeakMap()
function pen(input){
 let state=pens.get(input)
 if(!state){
  state={text:input.defaultValue,marks:input.dataset.marks||''}
  pens.set(input,state)
 }
 const next=input.value,prev=state.text
 if(next!==prev){
  let a=0,b=0
  const end=Math.min(next.length,prev.length)
  while(a<end&&next[a]===prev[a])a++
  while(b<end-a&&next[ next.length-1-b ]===prev[prev.length-1-b])b++
  const inherit=a&&b&&state.marks[a-1]===state.marks[prev.length-b]?state.marks[a-1]:'0'
  state.marks=state.marks.slice(0,a)+inherit.repeat(next.length-a-b)+state.marks.slice(prev.length-b)
  state.text=next
 }
 return state
}
function encodedText(input){
 const {text,marks}=pen(input)
 if(!/[123]/.test(marks)&&!text.startsWith(richPrefix))return text
 const runs=[]
 for(let i=0;i<text.length;){
  const mask=Number(marks[i]||0)
  let j=i+1
  while(j<text.length&&marks[j]===marks[i])j++
  runs.push([mask,text.slice(i,j)])
  i=j
 }
 return richPrefix+JSON.stringify(runs)
}
function paintPreview(input){
 const preview=input.closest('.writing').querySelector('.ink-preview')
 preview.hidden=!/[123]/.test(pen(input).marks)
 preview.querySelector('p').innerHTML=preview.hidden?'':richText(encodedText(input))
}
function indicateInk(input){
 const selected=pen(input).marks.slice(input.selectionStart,input.selectionEnd)
 input.closest('.writing').querySelectorAll('[aria-pressed]').forEach(b=>{
  b.setAttribute('aria-pressed',String(!!selected&&[...selected].every(n=>Number(n)&Number(b.dataset.ink))))
 })
}
function styleText(input,mask){
 if(input.readOnly||input.disabled)return
 const a=input.selectionStart,b=input.selectionEnd
 if(a===b){input.focus();toast('请先选中要设置格式的文字');return}
 const state=pen(input),selected=state.marks.slice(a,b)
 const remove=[...selected].every(n=>Number(n)&mask)
 const revised=[...selected].map(n=>!mask?0:remove?Number(n)&(3^mask):Number(n)|mask).join('')
 state.marks=state.marks.slice(0,a)+revised+state.marks.slice(b)
 input.focus({preventScroll:true});input.setSelectionRange(a,b)
 input.dispatchEvent(new Event('input',{bubbles:true}))
 indicateInk(input)
}
document.addEventListener('mousedown',e=>{if(e.target.closest('[data-ink]'))e.preventDefault()})
document.addEventListener('click',e=>{
 const b=e.target.closest('[data-ink]')
 if(b)styleText(b.closest('.writing').querySelector('textarea'),Number(b.dataset.ink))
})
document.addEventListener('keydown',e=>{
 if(e.target.matches('.writing textarea')&&(e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='b'){
  e.preventDefault();styleText(e.target,1)
 }
})
document.addEventListener('selectionchange',()=>{
 const el=document.activeElement
 if(el?.matches('.writing textarea'))indicateInk(el)
})
document.addEventListener('input',e=>{
 if(e.target.matches('.writing textarea'))paintPreview(e.target)
},true)
document.addEventListener('formdata',e=>{
 for(const input of e.target.querySelectorAll('.writing textarea[name]')){
  if(e.formData.has(input.name))e.formData.set(input.name,encodedText(input))
 }
},true)
