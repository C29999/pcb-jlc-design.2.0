/* Generic form of the boat-controller single-sheet reader; no board-specific pins. */
(function(){
 'use strict';
 const $=id=>document.getElementById(id),data=JSON.parse($('schematic-data').textContent);
 const svg=$('svg-board'),view=$('view'),overlay=$('locate-overlay'),board=data.sheets[0];
 const parts=new Map(data.components.map(c=>[c.ref,c])),panels=new Map(data.panels.map(p=>[p.id,p]));
 const nets=new Map();
 for(const c of data.components)for(const [pin,p] of Object.entries(c.pins))if(p.net!==null){
  if(!nets.has(p.net))nets.set(p.net,[]);nets.get(p.net).push({ref:c.ref,pin,name:p.name||pin});
 }
 let scale=1,autofit=true,region=null,selection=null,dialogNet='',dialogPart=null,drag=null,copyRequest=0;
 function status(text){$('status').textContent=text;}
 function setScale(n){if(!Number.isFinite(n)||n<=0)return;scale=Math.max(.01,Math.min(4,n));svg.style.width=board.width*scale+'px';overlay.style.width=board.width*scale+'px';overlay.style.height=board.height*scale+'px';$('zoom-input').value=String(Math.round(scale*100));}
 function fit(){autofit=true;setScale(Math.min((view.clientWidth-32)/board.width,(view.clientHeight-32)/board.height));view.scrollTo(0,0);}
 function center(b){view.scrollTo(Math.max(0,(b.x+b.w/2)*scale-view.clientWidth/2+12),Math.max(0,(b.y+b.h/2)*scale-view.clientHeight/2+12));}
 function focusPanel(id,readable=false){
  region=panels.get(id)||null;overlay.replaceChildren();$('section').value=region?id:'';
  document.querySelectorAll('.toc [data-module]').forEach(a=>{const on=a.dataset.module===(region?id:'');a.classList.toggle('active',on);if(on)a.setAttribute('aria-current','location');else a.removeAttribute('aria-current');});
  if(!region){$('focus-status').textContent='整张原理图';fit();return;}
  autofit=false;setScale(readable?.75:Math.min(1.4,(view.clientWidth-40)/region.w,(view.clientHeight-40)/region.h));center(region);
  const r=document.createElementNS('http://www.w3.org/2000/svg','rect');
  for(const [k,v] of Object.entries({x:region.x-4,y:region.y-4,width:region.w+8,height:region.h+8,class:'locate-ring'}))r.setAttribute(k,v);
  overlay.append(r);overlay.classList.remove('locate-flash');void overlay.getBoundingClientRect();overlay.classList.add('locate-flash');$('focus-status').textContent=region.title;
 }
 function zoomBy(f,x=view.clientWidth/2,y=view.clientHeight/2){const px=(view.scrollLeft+x-12)/scale,py=(view.scrollTop+y-12)/scale;autofit=false;setScale(scale*f);view.scrollTo(px*scale-x+12,py*scale-y+12);}
 $('minus').onclick=()=>zoomBy(.8);$('plus').onclick=()=>zoomBy(1.25);$('fit').onclick=()=>focusPanel('');
 $('readable').onclick=()=>{if(region)focusPanel(region.id,true);else{autofit=false;setScale(.75);view.scrollTo(0,0);}};
 $('zoom-input').onchange=e=>{const n=Number(e.target.value);if(n>0)zoomBy(n/100/scale);else e.target.value=Math.round(scale*100);};
 view.addEventListener('wheel',e=>{if(!e.ctrlKey&&!e.metaKey)return;e.preventDefault();const b=view.getBoundingClientRect();zoomBy(Math.exp(-e.deltaY*.002),e.clientX-b.left,e.clientY-b.top);},{passive:false});
 view.addEventListener('pointerdown',e=>{if(e.button!==0||e.target.closest('[data-net],[data-wire],[data-ref],[data-package-code]'))return;drag={id:e.pointerId,x:e.clientX,y:e.clientY,left:view.scrollLeft,top:view.scrollTop};view.setPointerCapture?.(e.pointerId);view.classList.add('panning');});
 view.addEventListener('pointermove',e=>{if(drag?.id===e.pointerId)view.scrollTo(drag.left+drag.x-e.clientX,drag.top+drag.y-e.clientY);});
 for(const event of ['pointerup','pointercancel','lostpointercapture'])view.addEventListener(event,()=>{drag=null;view.classList.remove('panning');});
 function select(value,type){selection=value?{value,type}:null;$('copy-selection').disabled=!selection;}
 function highlight(net){
  svg.querySelectorAll('[data-net],[data-wire]').forEach(el=>el.classList.toggle('selected',!!net&&(el.dataset.net===net||el.dataset.wire===net)));
  svg.querySelectorAll('g.component.selected').forEach(el=>el.classList.remove('selected'));
  select(net,'net');status(net?nets.has(net)?net+' · '+nets.get(net).length+' 个端点':'未知网络':'点击网络同步高亮');
 }
 function show(id){const d=$(id);if(!d.open)d.showModal();}
 function close(id){$(id).close();}
 function endpointsText(n){return ['位号\t引脚\t脚名\t网络',...(nets.get(n)||[]).map(p=>[p.ref,p.pin,p.name,n].join('\t'))].join('\n');}
 function showNet(n){
  if(!nets.has(n))return;highlight(n);dialogNet=n;$('net-name').textContent=n;$('locations').replaceChildren();
  for(const p of nets.get(n)){
   const el=[...svg.querySelectorAll('[data-pin]')].find(e=>e.dataset.ref===p.ref&&e.dataset.pin===p.pin),panel=el?.closest('[data-panel]')?.dataset.panel;
   const b=document.createElement('button');b.textContent=p.ref+'.'+p.pin+' · '+p.name+' · '+(panels.get(panel)?.title||'未定位');
   b.onclick=()=>{close('net-dialog');focusPanel(panel);highlight(n);};$('locations').append(b);
  }show('net-dialog');
 }
 function partText(c){return [c.ref+'\t'+c.value, '引脚\t脚名\t网络/状态',...Object.entries(c.pins).map(([n,p])=>[n,p.name||n,p.net??p.state??'NC'].join('\t'))].join('\n');}
 function showPart(ref){
  const c=parts.get(ref);if(!c)return;dialogPart=c;select(c.ref,'ref');$('component-name').textContent=c.ref+' · '+c.value;$('component-note').textContent=[c.note,c.evidence,c.assembly,c.packageSelection?.selectionStatus].filter(Boolean).join(' · ');$('component-pins').replaceChildren();
  for(const [pin,p] of Object.entries(c.pins)){
   const tr=document.createElement('tr');for(const v of [pin,p.name||pin]){const td=document.createElement('td');td.textContent=v;tr.append(td);}
   const td=document.createElement('td');if(p.net!==null){const b=document.createElement('button');b.textContent=p.net;b.onclick=()=>{close('component-dialog');showNet(p.net);};td.append(b);}else td.textContent=p.state==='pending'?'待确认':'NC（独立不接）';tr.append(td);$('component-pins').append(tr);
  }
  $('copy-code').hidden=!/^C\d+$/.test(c.packageSelection?.lcscCode||'');show('component-dialog');
 }
 function fallbackCopy(text){
  const active=document.activeElement,host=document.querySelector('dialog[open]')||document.body,field=document.createElement('textarea');field.value=text;field.style.cssText='position:fixed;opacity:0;top:0;left:0';host.append(field);
  let ok=false;try{field.focus();field.select();ok=document.execCommand?.('copy')===true;}catch(_){}finally{field.remove();active?.focus({preventScroll:true});}return ok;
 }
 async function copy(text){
  const id=++copyRequest;let ok=false;
  try{if(navigator.clipboard?.writeText){await navigator.clipboard.writeText(text);ok=true;}}catch(_){}
  if(id!==copyRequest)return;if(!ok)ok=fallbackCopy(text);
  const box=$('copy-feedback');(document.querySelector('dialog[open]')||document.body).append(box);box.hidden=false;$('copy-message').textContent=ok?'已复制：'+text.split('\n')[0]:'未能自动复制，请手动复制下方文本';$('copy-manual').hidden=ok;$('copy-manual').value=text;
  if(!ok){$('copy-manual').focus();$('copy-manual').select();}
 }
 svg.addEventListener('click',e=>{
  const code=e.target.closest('[data-package-code]');if(code){const c=parts.get(code.dataset.ref),value=c?.packageSelection?.lcscCode;if(value&&value===code.dataset.packageCode){select(value,'code');code.focus({preventScroll:true});status('已选择 '+value+' · 按 C 或点击“复制所选”');}return;}
  const target=e.target.closest('[data-net],[data-wire]'),net=target?.dataset.net||target?.dataset.wire;if(net){highlight(net);target.focus?.({preventScroll:true});return;}
  const ref=e.target.closest('[data-ref]')?.dataset.ref;if(ref)showPart(ref);
 });
 svg.addEventListener('dblclick',e=>{const el=e.target.closest('[data-net],[data-wire]'),n=el?.dataset.net||el?.dataset.wire;if(n)showNet(n);});
 svg.querySelectorAll('[data-net],[data-wire],[data-package-code],g.component').forEach(el=>{el.setAttribute('tabindex','0');if(!el.getAttribute('aria-label'))el.setAttribute('aria-label',el.dataset.packageCode||el.dataset.net||el.dataset.wire||el.dataset.ref||'器件');});
 svg.addEventListener('keydown',e=>{if(e.key!=='Enter'&&e.key!==' ')return;e.preventDefault();const el=e.target,n=el.dataset.net||el.dataset.wire;if(n)showNet(n);else if(el.dataset.packageCode){select(el.dataset.packageCode,'code');copy(selection.value);}else if(el.dataset.ref)showPart(el.dataset.ref);});
 document.addEventListener('keydown',e=>{if(e.key.toLowerCase()!=='c'||e.ctrlKey||e.metaKey||e.altKey||e.isComposing||e.repeat||e.target.closest('input,textarea,select,[contenteditable="true"]'))return;if(selection){e.preventDefault();copy(selection.value);}});
 $('copy-selection').onclick=()=>selection&&copy(selection.value);$('copy-net').onclick=()=>copy(dialogNet);$('copy-endpoints').onclick=()=>copy(endpointsText(dialogNet));$('copy-component').onclick=()=>dialogPart&&copy(partText(dialogPart));$('copy-code').onclick=()=>dialogPart&&copy(dialogPart.packageSelection.lcscCode);
 $('clear').onclick=()=>{highlight('');overlay.replaceChildren();$('copy-feedback').hidden=true;$('net-search').value='';};
 function search(){const q=$('net-search').value.trim();if(!q){highlight('');return;}if(nets.has(q)){showNet(q);return;}const ref=[...parts.keys()].find(r=>r.toLowerCase()===q.toLowerCase());if(ref){const el=[...svg.querySelectorAll('g.component[data-ref]')].find(e=>e.dataset.ref===ref);focusPanel(el?.closest('[data-panel]')?.dataset.panel);showPart(ref);return;}highlight('');status('没有完整匹配；请输入完整位号或网名，避免混淆相似网络');}
 $('find').onclick=search;$('net-search').onkeydown=e=>{if(e.key==='Enter')search();};
 document.querySelectorAll('[data-close]').forEach(b=>b.onclick=()=>close(b.dataset.close));$('source-btn').onclick=()=>show('source-dialog');
 document.querySelectorAll('.toc [data-module]').forEach(a=>a.onclick=e=>{e.preventDefault();focusPanel(a.dataset.module);});$('section').onchange=e=>focusPanel(e.target.value);
 $('module-search').oninput=e=>{const q=e.target.value.toLowerCase();let count=0;document.querySelectorAll('.toc a').forEach(a=>{a.hidden=!a.textContent.toLowerCase().includes(q);if(!a.hidden)count++;});$('no-matches').hidden=count>0;};
 function collapse(on){document.body.classList.toggle('sidebar-collapsed',on);$('sidebar-toggle').setAttribute('aria-expanded',String(!on));}if(innerWidth<=900)collapse(true);$('sidebar-toggle').onclick=()=>collapse(!document.body.classList.contains('sidebar-collapsed'));
 $('fullscreen').onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen();}catch(_){status('当前环境不能全屏，可收起左侧目录');}};$('print').onclick=()=>window.print();
 function download(name,body,type){const u=URL.createObjectURL(new Blob([body],{type})),a=document.createElement('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);$('export-menu').open=false;}
 $('svg-download').onclick=()=>{const s=svg.cloneNode(true);s.removeAttribute('style');s.querySelectorAll('.selected').forEach(e=>e.classList.remove('selected'));download('schematic.svg',new XMLSerializer().serializeToString(s),'image/svg+xml');};
 $('netlist').onclick=()=>download('connections.json',JSON.stringify(data,null,2),'application/json');
 $('bom').onclick=()=>{const rows=[['位号','值/型号','装配','C编号','选型状态'],...data.components.map(c=>[c.ref,c.value,c.assembly||'',c.packageSelection?.lcscCode||'',c.packageSelection?.selectionStatus||'待选型'])];download('bom.csv','\uFEFF'+rows.map(r=>r.map(v=>'"'+String(v).replace(/"/g,'""')+'"').join(',')).join('\r\n'),'text/csv;charset=utf-8');};
 if('ResizeObserver'in window)new ResizeObserver(()=>{if(autofit)fit();}).observe(view);focusPanel('');
})();
