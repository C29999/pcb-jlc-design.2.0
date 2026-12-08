(function(){
 'use strict';
 const $=id=>document.getElementById(id);
 const data=JSON.parse($('schematic-data').textContent);
 const sheet=$('sheet'),view=$('view'),sidebarToggle=$('sidebar-toggle');
 const moduleLinks=[...$('module-nav').querySelectorAll('[data-module]')];
 const netLabels=sheet.querySelectorAll('[data-net]'),netWires=sheet.querySelectorAll('[data-wire]');
 let scale=1,current='',autoFit=false;

 function zoom(value){
  scale=Math.max(.025,Math.min(2.5,value));
  sheet.style.width=data.width*scale+'px';
  $('zoom').textContent=Math.round(scale*100)+'%';
 }
 function fit(){
  autoFit=true;
  zoom(Math.min((view.clientWidth-32)/data.width,(view.clientHeight-32)/data.height));
  view.scrollTo(0,0);
 }
 function gotoBox(box,readable=false){
  autoFit=false;
  zoom(readable?.75:Math.max(.25,Math.min(1.4,(view.clientWidth-45)/box.w,(view.clientHeight-40)/box.h)));
  view.scrollTo({
   left:Math.max(0,(box.x+box.w/2)*scale-view.clientWidth/2+16),
   top:Math.max(0,(box.y+box.h/2)*scale-view.clientHeight/2+16),
   behavior:'auto'
  });
 }
 function stepZoom(factor){
  autoFit=false;
  const viewRect=view.getBoundingClientRect(),sheetRect=sheet.getBoundingClientRect();
  const centerX=(viewRect.left+view.clientWidth/2-sheetRect.left)/scale;
  const centerY=(viewRect.top+view.clientHeight/2-sheetRect.top)/scale;
  zoom(scale*factor);
  const nextRect=sheet.getBoundingClientRect();
  view.scrollTo({
   left:view.scrollLeft+nextRect.left+centerX*scale-viewRect.left-view.clientWidth/2,
   top:view.scrollTop+nextRect.top+centerY*scale-viewRect.top-view.clientHeight/2
  });
 }
 $('plus').onclick=()=>stepZoom(1.25);
 $('minus').onclick=()=>stepZoom(1/1.25);

 function markPanel(id){
  current=id;
  $('fit').setAttribute('aria-pressed',String(!id));
  for(const link of moduleLinks){
   if(link.dataset.module===id)link.setAttribute('aria-current','location');
   else link.removeAttribute('aria-current');
  }
 }
 function selectPanel(id,updateURL=true){
  const panel=data.panels.find(p=>p.id===id);
  markPanel(panel?.id||'');
  if(updateURL){
   const url=new URL(location.href);
   if(panel)url.searchParams.set('module',panel.id);
   else url.searchParams.delete('module');
   history.replaceState(null,'',url);
  }
  if(panel)gotoBox(panel.id==='mcu'?{x:1230,y:420,w:1120,h:1130}:panel);
  else fit();
 }
 function collapse(on){
  document.body.classList.toggle('sidebar-collapsed',on);
  sidebarToggle.setAttribute('aria-expanded',String(!on));
  const label=on?'展开导航':'收起导航';
  sidebarToggle.setAttribute('aria-label',label);
  sidebarToggle.title=label;
 }
 function closeNarrowSidebar(){
  if(window.innerWidth<=800){
   collapse(true);
   sidebarToggle.focus({preventScroll:true});
  }
 }
 collapse(window.innerWidth<=800);
 sidebarToggle.onclick=()=>collapse(!document.body.classList.contains('sidebar-collapsed'));
 $('fit').onclick=()=>{closeNarrowSidebar();selectPanel('');};
 for(const link of moduleLinks)link.addEventListener('click',event=>{
  if(event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
  event.preventDefault();
  closeNarrowSidebar();
  selectPanel(link.dataset.module);
 });

 function selectPackage(ref){
  const card=data.packageAnnotations.cards.find(c=>c.ref===ref);
  if(!card)return;
  markPanel(card.panel);
  $('package-ref').value=ref;
  gotoBox(card,true);
  $('status').textContent=ref+' · 商家 C 编号';
 }
 $('package-ref').onchange=event=>selectPackage(event.target.value);
 $('package-current').onclick=()=>{
  const group=data.packageAnnotations.groups.find(g=>g.id===current);
  if(group)selectPackage(group.refs[0]);
  else $('status').textContent='先选择模块，或使用位号下拉框。';
 };

 function highlight(name){
  for(const e of netLabels)e.classList.toggle('selected',e.dataset.net===name);
  for(const e of netWires)e.classList.toggle('selected',e.dataset.wire===name);
  $('status').textContent=name?name+' · '+(data.nets[name]?.length||0)+' 端点':'点击网络高亮';
 }
 function details(name){
  highlight(name);
  $('net-name').textContent=name;
  $('endpoints').textContent=(data.nets[name]||[]).map(e=>e.ref+'.'+e.pin+' '+e.name).join(' · ');
  const list=$('locations'),dialog=$('net-dialog');
  list.replaceChildren();
  for(const label of netLabels){
   if(label.dataset.net!==name)continue;
   const rect=label.getBoundingClientRect(),drawing=sheet.getBoundingClientRect();
   const x=(rect.left-drawing.left)/scale,y=(rect.top-drawing.top)/scale;
   const cx=x+rect.width/scale/2,cy=y+rect.height/scale/2;
   const button=document.createElement('button');
   button.textContent=label.dataset.area+' / X'+Math.round(x)+' Y'+Math.round(y);
   button.onclick=()=>{dialog.close();gotoBox({x:cx-300,y:cy-150,w:600,h:300});};
   list.append(button);
  }
  dialog.showModal();
 }
 sheet.onclick=event=>{if(event.target.dataset.net)highlight(event.target.dataset.net);};
 sheet.ondblclick=event=>{if(event.target.dataset.net)details(event.target.dataset.net);};
 sheet.onkeydown=event=>{
  if(!event.target.dataset.net||(event.key!=='Enter'&&event.key!==' '))return;
  event.preventDefault();
  details(event.target.dataset.net);
 };
 $('clear').onclick=()=>highlight('');
 $('close-net').onclick=()=>$('net-dialog').close();
 $('source-btn').onclick=()=>$('source-dialog').showModal();
 $('close-source').onclick=()=>$('source-dialog').close();
 $('print').onclick=()=>window.print();

 function download(name,content,type){
  const url=URL.createObjectURL(new Blob([content],{type}));
  const a=document.createElement('a');a.href=url;a.download=name;a.click();
  setTimeout(()=>URL.revokeObjectURL(url),1500);
 }
 function csv(rows){
  return '\uFEFF'+rows.map(row=>row.map(value=>'"'+String(value??'').replace(/"/g,'""')+'"').join(',')).join('\r\n');
 }
 $('bom').onclick=()=>download('STM32F4_RevF_BOM.csv',csv([data.bom.columns,...data.bom.rows]),'text/csv;charset=utf-8');
 $('netlist').onclick=()=>download('STM32F4_RevF_连接表.json',JSON.stringify(data,null,2),'application/json');
 $('svg-download').onclick=()=>{
  const copy=sheet.cloneNode(true);copy.removeAttribute('style');
  copy.querySelectorAll('.selected').forEach(e=>e.classList.remove('selected'));
  download('STM32F4_RevF_原理图.svg',new XMLSerializer().serializeToString(copy),'image/svg+xml');
 };
 selectPanel(new URLSearchParams(location.search).get('module'),false);
 if('ResizeObserver'in window)new ResizeObserver(()=>{if(autoFit)fit();}).observe(view);
})();
