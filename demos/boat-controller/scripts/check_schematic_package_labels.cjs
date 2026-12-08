'use strict';

// Check delivered artifacts and navigation, independently of the label renderer.
const fs=require('fs'),path=require('path'),assert=require('assert/strict');
const {JSDOM,VirtualConsole}=require('jsdom');
const root=path.resolve(__dirname,'../design'),read=f=>fs.readFileSync(path.join(root,f),'utf8');
const full=JSON.parse(read('无人船_整板_原理图连接表.json'));
const f4=JSON.parse(read('无人船_STM32F4_原理图连接表.json'));
const checks=[];
const flushClipboard=()=>new Promise(resolve=>setImmediate(resolve));
const mouse=(w,label,type='click',options={})=>label.dispatchEvent(new w.MouseEvent(type,{bubbles:true,cancelable:true,button:0,...options}));
const keydown=(w,label,options={})=>label.dispatchEvent(new w.KeyboardEvent('keydown',{bubbles:true,cancelable:true,key:'c',...options}));
function check(name,fn){try{fn();checks.push({name,passed:true});}catch(e){checks.push({name,passed:false,error:e.message});}}
const purchased=c=>c.kind==='physical'&&(c.packageSelection.selectionStatus!=='不适用'||Boolean(c.packageSelection.lcscCode));
function labelContent(scope,c){
 const labels=scope.querySelectorAll('[data-package-ref="'+c.ref+'"]');assert.equal(labels.length,1,c.ref+' exactly once');const label=labels[0];
 assert.equal(label.dataset.packageStatus,c.packageSelection.selectionStatus,c.ref+' status');
 assert.equal(label.hasAttribute('data-package-dnp'),c.assembly==='默认不装',c.ref+' DNP');
 assert.equal(label.children.length,1,c.ref+' one child');
 const text=label.querySelector('text');assert.ok(text,c.ref+' text');assert.equal(text.children.length,0,c.ref+' single line');
 assert.equal(text.textContent,c.packageSelection.lcscCode||'待选型',c.ref+' exact supplier code');
 const copyable=typeof c.packageSelection.lcscCode==='string'&&/^C\d+$/.test(c.packageSelection.lcscCode)&&c.packageSelection.lcscCode.trim()===c.packageSelection.lcscCode&&['商品已核对','条件候选','不适用'].includes(c.packageSelection.selectionStatus);
 assert.equal(text.hasAttribute('data-package-code'),copyable,c.ref+' copy eligibility');
 if(copyable){assert.equal(text.dataset.packageCode,c.packageSelection.lcscCode);assert.equal(text.getAttribute('role'),'button');assert.equal(text.getAttribute('tabindex'),'0');assert.match(text.getAttribute('title'),/按 C 复制/);}
 else {assert.equal(text.hasAttribute('tabindex'),false);assert.equal(text.hasAttribute('role'),false);}
 assert.equal(label.querySelectorAll('rect,a,[data-package-return]').length,0,c.ref+' no card or return link');
 return label;
}
function inspectSvg(name,svg,data){
 const included=data.components.filter(purchased),excluded=data.components.filter(c=>!purchased(c));
 check(name+' single supplier code on every purchased part; excludes test pads and virtual ports',()=>{
  assert.equal(svg.querySelectorAll('[data-package-ref]').length,included.length);
  for(const c of included)labelContent(svg,c);
  for(const c of excluded)assert.equal(svg.querySelectorAll('[data-package-ref="'+c.ref+'"]').length,0);
 });
 check(name+' red inline labels remain part of exportable drawing',()=>{
  assert.match(svg.querySelector('style[data-package-style]').textContent,/\.package-labels text\{fill:#b51f2d/);
  assert.equal(svg.querySelectorAll('.package-labels').length,included.length);
  assert.equal(svg.querySelectorAll('[data-package-panel],[data-package-return]').length,0);
  assert.equal(data.packageAnnotations.placement,'inline-above-component');
  assert.match(svg.querySelector('style').textContent,/\.wire/,'circuit style remains the first style');
  const expected=name==='无人船_整板'?'0 0 7240 8240':'0 0 3600 2546';assert.equal(svg.getAttribute('viewBox'),expected,'no extra annotation canvas');
 });
 check(name+' inline navigation bounds remain inside component panels without label overlap',()=>{
  const inside=(a,b)=>a.x>=b.x&&a.y>=b.y&&a.x+a.w<=b.x+b.w&&a.y+a.h<=b.y+b.h;
  const overlaps=(a,b)=>a.x<b.x+b.w&&b.x<a.x+a.w&&a.y<b.y+b.h&&b.y<a.y+a.h;
  const all=data.packageAnnotations;assert.equal(all.cards.length,included.length);
  for(const c of all.cards){
   const g=all.groups.find(g=>g.id===c.panel);assert.ok(g,c.ref+' panel');assert.ok(inside(c,g),c.ref+' label fits its circuit panel');
   assert.ok(g.refs.includes(c.ref),c.ref+' navigation group');
  }
  for(let i=0;i<all.cards.length;i++)for(let j=i+1;j<all.cards.length;j++)assert.equal(overlaps(all.cards[i],all.cards[j]),false,all.cards[i].ref+'/'+all.cards[j].ref+' label overlap');
 });
}
function setup(file,source,fullPage){
 const errors=[],downloads=[],copied=[],objects=new Map(),vc=new VirtualConsole();vc.on('jsdomError',e=>errors.push(e.message));
 const dom=new JSDOM(read(file),{url:'https://labels.test/'+encodeURI(file),runScripts:'outside-only',virtualConsole:vc}),w=dom.window,d=w.document,view=d.getElementById('view');
 Object.defineProperty(view,'clientWidth',{value:1200});Object.defineProperty(view,'clientHeight',{value:800});
 w.Element.prototype.scrollTo=function(a,b){this.scrollLeft=typeof a==='object'?a.left:a;this.scrollTop=typeof a==='object'?a.top:b;};w.Element.prototype.scrollIntoView=function(){};
 w.HTMLDialogElement.prototype.showModal=function(){this.open=true;};w.HTMLDialogElement.prototype.close=function(){this.open=false;};w.ResizeObserver=class{observe(){}};
 w.URL.createObjectURL=blob=>{const id='blob:labels-'+objects.size;objects.set(id,blob);return id;};w.URL.revokeObjectURL=()=>{};
 w.HTMLAnchorElement.prototype.click=function(){if(this.download)downloads.push({name:this.download,blob:objects.get(this.href)});else mouse(w,this);};
 const svg=d.getElementById(fullPage?'svg-board':'sheet'),initial=svg.outerHTML,inline=[...d.scripts].find(s=>s.type!=='application/json'&&s.textContent.includes(fullPage?'function selectModule':'function selectPanel'));
 assert.ok(inline,'delivered script');assert.equal(inline.textContent.replace(/\r\n/g,'\n'),read('../scripts/'+source).replace(/\r\n/g,'\n'));
 const clipboard=d.getElementById('package-clipboard-ui');assert.ok(clipboard,'delivered clipboard helper');assert.equal(clipboard.textContent.replace(/\r\n/g,'\n'),read('../scripts/schematic_package_clipboard.js').replace(/\r\n/g,'\n'));w.eval(clipboard.textContent);w.eval(inline.textContent);
 Object.defineProperty(w.navigator,'clipboard',{value:{writeText:code=>{copied.push(code);return Promise.resolve();}}});
 return {dom,w,d,view,svg,initial,errors,downloads,copied,$:id=>d.getElementById(id)};
}
async function exercise(file,source,data,isFull){
 const env=setup(file,source,isFull),{dom,w,d,view,svg,initial,errors,downloads,copied,$}=env;
 try{
  const change=(id,value)=>{$(id).value=value;$(id).dispatchEvent(new w.Event('change',{bubbles:true}));};
  const moduleLink=id=>d.querySelector(`#module-nav [data-module="${id}"]`);
  if(!isFull)check(file+' provides a complete module sidebar and a link to the whole board',()=>{
   assert.equal($('section'),null);
   assert.equal($('fit').getAttribute('aria-pressed'),'true');
   assert.ok(d.querySelector('#f4-sidebar a[href="原理图设计.html"]'));
   assert.equal(d.querySelectorAll('#module-nav [data-module]').length,data.panels.length);
   const link=moduleLink(data.panels[0].id);link.click();
   assert.equal(link.getAttribute('aria-current'),'location');
   $('fit').click();assert.equal($('fit').getAttribute('aria-pressed'),'true');
   assert.equal(link.hasAttribute('aria-current'),false);
  });
  check(file+' all purchased parts locate their inline code at readable 75%',()=>{
   assert.equal($('package-ref').options.length,data.components.filter(purchased).length+1);
   for(const card of data.packageAnnotations.cards){change('package-ref',card.ref);assert.equal(parseFloat(svg.style.width),(isFull?data.sheets[0].width:data.width)*.75);assert.ok(view.scrollLeft>=0);assert.ok(view.scrollTop>=0);assert.equal($('package-ref').value,card.ref);if(isFull)assert.equal($('locate-overlay').dataset.module,'package:'+card.ref);}
  });
  check(file+' current module button locates its component code',()=>{
   for(const g of data.packageAnnotations.groups){
    if(isFull)change('section',g.id);
    else {const link=moduleLink(g.id);assert.ok(link,g.id);link.click();assert.equal(link.getAttribute('aria-current'),'location');}
    $('package-current').click();assert.equal($('package-ref').value,g.refs[0]);
    if(isFull)assert.equal($('locate-overlay').dataset.module,'package:'+g.refs[0]);
   }
   if(isFull){change('section','p4-boundaries');$('package-current').click();assert.match($('focus-note').textContent,/没有实体器件/);change('section','flash-c5');$('package-current').click();assert.equal($('package-ref').value,data.packageAnnotations.groups.find(g=>g.id==='c5-download').refs[0]);}
  });
  const label=svg.querySelector('.package-labels text[data-package-code]'),ref=label.closest('[data-package-ref]').dataset.packageRef,code=data.components.find(c=>c.ref===ref).packageSelection.lcscCode;
  const priorScroll=[view.scrollLeft,view.scrollTop],priorSelected=[...svg.querySelectorAll('.selected')];
  for(const type of ['pointerdown','click','dblclick'])mouse(w,label,type,{clientX:100,clientY:100});
  view.dispatchEvent(new w.MouseEvent('pointermove',{bubbles:true,clientX:180,clientY:180}));await flushClipboard();
  check(file+' mouse selection focuses the supplier code without copying or panning',()=>{assert.equal(d.activeElement,label);assert.deepEqual(copied,[]);assert.equal(view.classList.contains('panning'),false);assert.deepEqual([view.scrollLeft,view.scrollTop],priorScroll);assert.equal($('net-dialog').open,false);assert.deepEqual([...svg.querySelectorAll('.selected')],priorSelected);});
  keydown(w,label);await flushClipboard();
  check(file+' C copies the canonical supplier value',()=>{assert.deepEqual(copied,[code]);assert.equal($('package-copy-feedback').querySelector('[role="status"]').textContent,'已复制 '+code);});
  check(file+' navigation preserves delivered SVG and source pin data',()=>{
   const copy=svg.cloneNode(true);copy.removeAttribute('style');assert.equal(copy.outerHTML,initial);assert.deepEqual(JSON.parse($('schematic-data').textContent).components,data.components);assert.deepEqual(errors,[]);
  });
  const netLabel=svg.querySelector('text[data-net="CAN_H"]');
  assert.ok(netLabel,file+' delivered CAN_H label');
  mouse(w,netLabel);await flushClipboard();
  check(file+' left-click selects and highlights without copying the network',()=>{
   assert.deepEqual(copied,[code]);assert.equal(d.activeElement,netLabel);assert.equal($('net-dialog').open,false);assert.ok(svg.querySelectorAll('.selected').length);
  });
  keydown(w,netLabel,{key:'C',shiftKey:true});await flushClipboard();
  check(file+' C copies the pure network name',()=>{
   assert.deepEqual(copied,[code,'CAN_H']);
   assert.equal($('package-copy-feedback').querySelector('[role="status"]').textContent,'已复制 CAN_H');
  });
  mouse(w,netLabel,'dblclick',{detail:2});await flushClipboard();
  check(file+' double-click retains endpoint tracing without copying',()=>{
   assert.deepEqual(copied,[code,'CAN_H']);assert.equal($('net-dialog').open,true);assert.equal($('net-name').textContent,'CAN_H');
   assert.match($('endpoints').textContent,/U2\.7/);assert.ok(svg.querySelectorAll('.selected').length);
   assert.ok($('locations').childElementCount);$('locations').firstElementChild.click();assert.equal($('net-dialog').open,false);$('clear').click();assert.equal(svg.querySelectorAll('.selected').length,0);
   const copy=svg.cloneNode(true);copy.removeAttribute('style');assert.equal(copy.outerHTML,initial);assert.deepEqual(errors,[]);
  });
  $('bom').click();const bytes=await new Promise((resolve,reject)=>{const reader=new w.FileReader();reader.onload=()=>resolve(new Uint8Array(reader.result));reader.onerror=reject;reader.readAsArrayBuffer(downloads.at(-1).blob);});
  check(file+' BOM download keeps Unicode BOM and real CRLF',()=>{assert.deepEqual(Array.from(bytes.slice(0,3)),[239,187,191]);assert.ok(Buffer.from(bytes).toString('utf8').includes('\r\n'));});
 }finally{dom.window.close();}
}
async function clipboardSourceChecks(){
 const components=[
  ['R1','C123','商品已核对'],['R2',null,'待选型'],['R3','C12 extra','商品已核对'],
  ['R4','C007','条件候选'],['R5','C991','待选型'],['R6','C9\n','商品已核对'],['F1','C88','不适用']
 ].map(([ref,lcscCode,selectionStatus])=>({ref,kind:'physical',packageSelection:{lcscCode,selectionStatus}}));
 const source='<svg xmlns="http://www.w3.org/2000/svg"><style>.wire{stroke:black}</style><g data-panel="fixture">'+components.map((c,i)=>`<g><text class="ref" x="${100+i*220}" y="100">${c.ref}</text></g>`).join('')+'</g></svg>';
 const rendered=require('./schematic_package_labels.cjs').append(source,components,[{id:'fixture',title:'fixture',x:0,y:0,w:2000,h:400}]);
 function fixture({modern,legacy=true}={}){
  const networkSvg=rendered.svg.replace('</svg>','<text tabindex="0" data-net="CAN_H">CAN_H · rendered description</text></svg>');
  const dom=new JSDOM('<!doctype html><body><input id="filter"><div id="view">'+networkSvg+'</div><script id="schematic-data" type="application/json"></script></body>',{url:'file:///clipboard-fixture.html',runScripts:'outside-only'}),w=dom.window,d=w.document,copied=[],fallback=[],bubbled=[];
  d.getElementById('schematic-data').textContent=JSON.stringify({components});
  if(modern)Object.defineProperty(w.navigator,'clipboard',{value:{writeText:code=>{copied.push(code);return modern(code);}}});
  d.execCommand=command=>{fallback.push({command,value:d.activeElement.value,selection:d.activeElement.value.slice(d.activeElement.selectionStart,d.activeElement.selectionEnd)});if(legacy==='throw')throw Error('copy denied');return legacy;};
  const view=d.getElementById('view');for(const type of ['pointerdown','click','dblclick','keydown','wheel'])view.addEventListener(type,()=>bubbled.push(type));
  w.eval(read('../scripts/schematic_package_clipboard.js'));
  const label=ref=>d.querySelector('[data-package-ref="'+ref+'"] text');
  const copy=el=>{mouse(w,el);return keydown(w,el);};
  return {dom,w,d,copied,fallback,bubbled,label,copy,network:view.querySelector('text[data-net]'),feedback:()=>d.getElementById('package-copy-feedback')};
 }
 async function run(name,fn){try{await fn();checks.push({name:'Clipboard source: '+name,passed:true});}catch(e){checks.push({name:'Clipboard source: '+name,passed:false,error:e.message});}}
 await run('C copies the registry code when visible text or attributes change later',async()=>{
  const t=fixture({modern:()=>Promise.resolve()});try{
   const label=t.label('R1');label.textContent='R1 · C999 wrong';label.dataset.packageCode='C999';t.copy(label);
   await flushClipboard();assert.deepEqual(t.copied,['C123']);assert.equal(t.fallback.length,0);
   assert.match(t.feedback().textContent,/已复制 C123/);assert.equal(t.feedback().querySelector('input').hidden,true);
  }finally{t.dom.window.close();}
 });
 for(const [name,modern]of [['missing API',undefined],['rejected API',()=>Promise.reject(Error('denied'))],['throwing API',()=>{throw Error('denied');}]])await run(name+' falls back to the pure value and returns focus',async()=>{
  const t=fixture({modern});try{
   const label=name==='rejected API'?t.network:t.label('R1');const value=label===t.network?'CAN_H':'C123';t.copy(label);
   await flushClipboard();assert.deepEqual(t.fallback,[{command:'copy',value,selection:value}]);
   assert.match(t.feedback().textContent,new RegExp('已复制 '+value));assert.equal(t.d.activeElement,label);assert.equal(t.d.querySelector('textarea'),null);
  }finally{t.dom.window.close();}
 });
 for(const legacy of [false,'throw'])await run('legacy '+legacy+' exposes the exact value for manual copying',async()=>{
  const t=fixture({modern:()=>Promise.reject(Error('denied')),legacy});try{
   t.copy(t.network);await flushClipboard();assert.match(t.feedback().textContent,/复制失败/);
   const manual=t.feedback().querySelector('input');assert.equal(manual.hidden,false);
   assert.equal(manual.value,'CAN_H');assert.equal(t.d.activeElement,manual);
   assert.equal(manual.value.slice(manual.selectionStart,manual.selectionEnd),'CAN_H');assert.equal(t.d.querySelector('textarea'),null);
  }finally{t.dom.window.close();}
 });
 await run('forged, absent, invalid and pending codes never copy',()=>{
  const t=fixture();try{
   for(const ref of ['R2','R3','R5','R6']){const label=t.label(ref);label.dataset.packageCode='C123';label.setAttribute('tabindex','0');t.copy(label);}
   assert.equal(t.fallback.length,0);assert.equal(t.feedback().hidden,true);
  }finally{t.dom.window.close();}
  const dom=new JSDOM('<svg><g class="package-labels" data-package-ref="UNKNOWN"><text tabindex="0" data-package-code="C123">C123</text></g><g class="package-labels" data-package-ref="R1"><text tabindex="0" data-package-code="C999">C999</text></g></svg><script id="schematic-data" type="application/json"></script>',{runScripts:'outside-only'});
  try{
   const {window:w}=dom,d=w.document;d.getElementById('schematic-data').textContent=JSON.stringify({components});
   let calls=0;d.execCommand=()=>{calls++;return true;};w.eval(read('../scripts/schematic_package_clipboard.js'));
   for(const label of d.querySelectorAll('text')){mouse(w,label);label.focus();keydown(w,label);}
   assert.equal(calls,0);
  }finally{dom.window.close();}
 });
 await run('only unmodified non-repeating C on the focused label copies',async()=>{
  const t=fixture({modern:()=>Promise.resolve()});try{
   const {w,d,network}=t,filter=d.getElementById('filter');
   filter.focus();keydown(w,filter);keydown(w,network);
   assert.equal(mouse(w,network,'contextmenu',{button:2}),true);
   mouse(w,network);mouse(w,network,'dblclick');
   for(const options of [{ctrlKey:true},{metaKey:true},{altKey:true},{repeat:true},{isComposing:true},{key:'Enter'}])assert.equal(keydown(w,network,options),true);
   assert.deepEqual(t.copied,[]);assert.equal(keydown(w,network,{key:'C',shiftKey:true}),false);
   await flushClipboard();assert.deepEqual(t.copied,['CAN_H']);assert.match(t.feedback().textContent,/已复制 CAN_H/);
  }finally{t.dom.window.close();}
 });
 await run('supplier selection avoids starting drawing gestures and network clicks still bubble',()=>{
  const t=fixture();try{
   const label=t.label('R1'),{w,network}=t;mouse(w,label,'pointerdown');mouse(w,label);keydown(w,label);
   assert.deepEqual(t.bubbled,[]);mouse(w,label,'wheel');mouse(w,network);mouse(w,network,'dblclick');
   assert.deepEqual(t.bubbled,['wheel','click','dblclick']);assert.deepEqual(t.fallback.map(f=>f.value),['C123']);
  }finally{t.dom.window.close();}
 });
 await run('stale modern rejection cannot overwrite the newer copy through fallback',async()=>{
  let rejectOld;const t=fixture({modern:code=>code==='C123'?new Promise((_,reject)=>{rejectOld=reject;}):Promise.resolve()});try{
   t.copy(t.label('R1'));t.copy(t.label('R4'));await flushClipboard();rejectOld(Error('late denial'));await flushClipboard();
   assert.deepEqual(t.copied,['C123','C007']);assert.equal(t.fallback.length,0);assert.match(t.feedback().textContent,/已复制 C007/);
  }finally{t.dom.window.close();}
 });
}
async function main(){
 await clipboardSourceChecks();
 if(process.argv.includes('--clipboard-only')){const report={passed:checks.filter(c=>c.passed).length,failed:checks.filter(c=>!c.passed).length,checks};console.log(JSON.stringify(report,null,2));if(report.failed)process.exitCode=1;return;}
 check('RevF expected selection and assembly coverage',()=>{const p=full.components.filter(c=>c.kind==='physical');assert.equal(p.length,236);assert.equal(full.components.length-p.length,7);assert.equal(p.filter(c=>c.packageSelection.lcscCode).length,183);assert.equal(new Set(p.map(c=>c.packageSelection.lcscCode).filter(Boolean)).size,40);assert.equal(p.filter(c=>c.assembly==='默认不装').length,26);});
 for(const [stem,data]of [['无人船_整板',full],['无人船_STM32F4',f4]]){
  const dom=new JSDOM(read(stem+'_原理图.svg'),{contentType:'image/svg+xml'});inspectSvg(stem,dom.window.document.documentElement,data);dom.window.close();
 }
 check('F4 standalone and full annotations carry identical selection data',()=>{for(const c of f4.components.filter(c=>c.kind==='physical')){const other=full.components.find(v=>v.ref===c.ref);assert.deepEqual(c.packageSelection,other.packageSelection,c.ref);assert.deepEqual(c.pins,other.pins,c.ref+' pins');}});
 for(const [file,ids]of [['DCDC电源原理图.html',['power-buck5','power-servo5','power-buck33']],['电池电压采样原理图.html',['battery-sense']]]){
  const dom=new JSDOM(read(file),{url:'file:///focused-copy.html',runScripts:'outside-only'}),doc=dom.window.document;
  check(file+' focused views keep codes within corresponding circuit SVGs',()=>{
   const groups=full.packageAnnotations.groups.filter(g=>ids.includes(g.id)),refs=groups.flatMap(g=>g.refs);assert.equal(doc.querySelectorAll('[data-package-ref]').length,refs.length);
   for(const ref of refs){const label=labelContent(doc,full.components.find(c=>c.ref===ref));const panel=full.packageAnnotations.cards.find(c=>c.ref===ref).panel;assert.equal(label.closest('[data-panel]').dataset.panel,panel);}
   assert.equal(doc.querySelectorAll('svg').length,ids.length);assert.equal(doc.querySelectorAll('[data-package-panel],[data-package-return]').length,0);assert.match(doc.querySelector('style').textContent,/\.package-labels text\{fill:#b51f2d/);
  });
  const copied=[],clipboard=doc.getElementById('package-clipboard-ui');
  check(file+' delivers canonical copy data and shared helper inside its body',()=>{assert.ok(clipboard);assert.equal(clipboard.parentElement,doc.body);assert.equal(clipboard.textContent.replace(/\r\n/g,'\n'),read('../scripts/schematic_package_clipboard.js').replace(/\r\n/g,'\n'));const supplied=JSON.parse(doc.getElementById('schematic-data').textContent);for(const c of supplied.components)assert.deepEqual(c.packageSelection,{lcscCode:full.components.find(f=>f.ref===c.ref).packageSelection.lcscCode,selectionStatus:full.components.find(f=>f.ref===c.ref).packageSelection.selectionStatus});});
  if(clipboard){Object.defineProperty(dom.window.navigator,'clipboard',{value:{writeText:code=>{copied.push(code);return Promise.resolve();}}});dom.window.eval(clipboard.textContent);
   const labels=[...doc.querySelectorAll('svg')].map(svg=>svg.querySelector('.package-labels text[data-package-code]')).filter(Boolean);
   for(const label of labels){mouse(dom.window,label);keydown(dom.window,label);}
   await flushClipboard();
   check(file+' every focused circuit supports selecting and copying its registry code with C',()=>{const expected=labels.map(label=>full.components.find(c=>c.ref===label.closest('[data-package-ref]').dataset.packageRef).packageSelection.lcscCode);assert.equal(labels.length,ids.length);assert.deepEqual(copied,expected);assert.equal(doc.getElementById('package-copy-feedback').querySelector('[role="status"]').textContent,'已复制 '+expected.at(-1));});
   const networks=[...doc.querySelectorAll('svg')].map(svg=>svg.querySelector('text[data-net]')).filter(Boolean),priorCopies=copied.length;
   const selected=[];
   for(const label of networks){mouse(dom.window,label);selected.push(doc.activeElement);keydown(dom.window,label);}
   await flushClipboard();
   check(file+' every focused circuit supports selecting and copying its pure network name with C',()=>{
    const expected=networks.map(label=>label.dataset.net);assert.equal(networks.length,ids.length);assert.deepEqual(selected,networks);
    assert.deepEqual(copied.slice(priorCopies),expected);assert.equal(doc.getElementById('package-copy-feedback').querySelector('[role="status"]').textContent,'已复制 '+expected.at(-1));
   });
  }dom.window.close();
 }
 await exercise('原理图设计.html','full_schematic_ui.js',full,true);
 await exercise('无人船_STM32F4_原理图.html','f4_schematic_ui.js',f4,false);
 const report={method:'Delivered inline SVG/data consistency, conservative navigation bounds and jsdom interactions; browser text/geometry QA reported separately; no EDA footprint binding or electrical validation',physicalRefs:236,inlineLabels:224,pendingLabels:41,excludedTestPads:12,withLcscCode:183,uniqueLcscCodes:40,passed:checks.filter(c=>c.passed).length,failed:checks.filter(c=>!c.passed).length,checks};
 fs.writeFileSync(path.resolve(__dirname,'../reports/schematic-package-labels-check.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report,null,2));if(report.failed)process.exitCode=1;
}
main().catch(e=>{console.error(e);process.exitCode=1;});
