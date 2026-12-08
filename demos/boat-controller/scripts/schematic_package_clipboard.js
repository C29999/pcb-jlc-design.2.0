(function(){
 'use strict';
 const source=document.getElementById('schematic-data');if(!source)return;
 const data=JSON.parse(source.textContent),codes=new Map();
 for(const c of data.components||[]){
  const s=c.packageSelection;
  if(c.kind==='physical'&&s&&typeof s.lcscCode==='string'&&/^C\d+$/.test(s.lcscCode)&&s.lcscCode.trim()===s.lcscCode&&['商品已核对','条件候选','不适用'].includes(s.selectionStatus))codes.set(c.ref,s.lcscCode);
 }
 const feedback=document.createElement('div');feedback.id='package-copy-feedback';feedback.hidden=true;
 feedback.style.cssText='position:fixed;right:16px;bottom:16px;z-index:1000;max-width:calc(100vw - 32px);padding:12px 16px;background:#fff;border:2px solid #b51f2d;border-radius:8px;color:#183448;box-shadow:0 3px 16px #18344830;font:14px/1.6 system-ui,sans-serif';
 const message=document.createElement('span');message.setAttribute('role','status');message.setAttribute('aria-live','polite');
 const manual=document.createElement('input');manual.type='text';manual.readOnly=true;manual.hidden=true;manual.setAttribute('aria-label','复制失败，请选择此文本手动复制');manual.style.cssText='width:240px;max-width:100%;margin-left:8px;font:16px monospace;user-select:text';
 manual.addEventListener('click',()=>manual.select());feedback.append(message,manual);document.body.append(feedback);
 let request=0;
 const feedbackHost=()=>document.querySelector('dialog[open]')||document.body;
 function report(code,ok,id){
  if(id!==request)return;
  // Modal dialogs use the top layer; feedback and manual copy must be inside it.
  feedbackHost().append(feedback);
  feedback.hidden=false;message.textContent=ok?'已复制 '+code:'复制失败，请手动复制：'+code;
  manual.hidden=ok;manual.value=code;
  if(!ok){manual.focus({preventScroll:true});manual.select();}
 }
 function fallback(code){
  const active=document.activeElement,selection=window.getSelection(),ranges=[];
  if(selection)for(let i=0;i<selection.rangeCount;i++)ranges.push(selection.getRangeAt(i).cloneRange());
  const start=active?.selectionStart,end=active?.selectionEnd;
  const field=document.createElement('textarea');field.value=code;field.setAttribute('aria-hidden','true');field.style.cssText='position:fixed;left:0;top:0;opacity:0;pointer-events:none';feedbackHost().append(field);
  let ok=false;
  try{field.focus({preventScroll:true});field.select();ok=typeof document.execCommand==='function'&&document.execCommand('copy')===true;}catch(_){}
  finally{
   field.remove();
   try{active?.focus({preventScroll:true});if(typeof start==='number'&&typeof end==='number')active.setSelectionRange(start,end);if(selection){selection.removeAllRanges();for(const range of ranges)selection.addRange(range);}}catch(_){}
  }
  return ok;
 }
 function copy(code){
  const id=++request;
  // Keep the legacy path in the gesture when Clipboard API is absent (file://).
  try{
   if(navigator.clipboard&&typeof navigator.clipboard.writeText==='function'){
    Promise.resolve(navigator.clipboard.writeText(code)).then(()=>report(code,true,id),()=>{if(id===request)report(code,fallback(code),id);});return;
   }
  }catch(_){}
  report(code,fallback(code),id);
 }
 function bindCopyLabel(label,value,{isolate=false}={}){
  if(isolate)label.addEventListener('pointerdown',event=>event.stopPropagation());
  label.addEventListener('click',event=>{
   if(event.button!==0)return;
   if(isolate)event.stopPropagation();
   label.focus({preventScroll:true});
  });
  label.addEventListener('keydown',event=>{
   if(event.key?.toLowerCase()!=='c'||event.ctrlKey||event.metaKey||event.altKey||event.isComposing||event.repeat)return;
   if(document.activeElement!==label)return;
   event.preventDefault();
   event.stopPropagation();
   copy(value);
  });
 }
 for(const label of document.querySelectorAll('.package-labels text[data-package-code]')){
  const ref=label.closest('[data-package-ref]')?.dataset.packageRef,code=codes.get(ref);
  // Copy the registry-derived value, never the rendered label or HTML.
  if(!code||label.dataset.packageCode!==code)continue;
  bindCopyLabel(label,code,{isolate:true});
 }
 for(const label of document.querySelectorAll('svg text[data-net]')){
  const name=label.dataset.net;
  if(name)bindCopyLabel(label,name);
 }
})();
