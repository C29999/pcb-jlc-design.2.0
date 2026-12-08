'use strict';

// Presentation only: show the selected supplier code above each component.
// Detailed procurement conditions remain in the shared package registry.
const {JSDOM}=require('jsdom');
const NS='http://www.w3.org/2000/svg';
const css='.package-labels text{fill:#b51f2d;font-family:"Microsoft YaHei","Segoe UI",sans-serif;font-size:14px;font-weight:600;pointer-events:none}.package-labels text[data-package-code]{pointer-events:auto;cursor:pointer;user-select:none}.package-labels text[data-package-code]:focus{outline:none;paint-order:stroke;stroke:#ffd775;stroke-width:5;stroke-linejoin:round}';
const number=(el,name)=>Number(el.getAttribute(name)||0);
function offset(el){
 let x=0,y=0;
 for(let p=el;p&&p.tagName!=='svg';p=p.parentElement){
  const transform=p.getAttribute('transform');if(!transform)continue;
  const match=transform.match(/^translate\(\s*([-\d.]+)[,\s]+([-\d.]+)\s*\)$/);
  if(!match)throw Error('Unsupported package label parent transform '+transform);
  x+=Number(match[1]);y+=Number(match[2]);
 }
 return {x,y};
}
function precedingSymbol(ref){
 let symbol=ref.previousElementSibling;
 while(symbol&&symbol.tagName!=='g')symbol=symbol.previousElementSibling;
 const match=symbol?.getAttribute('transform')?.match(/^translate\(\s*([-\d.]+)[,\s]+([-\d.]+)\s*\)(?:\s+rotate\(90\))?$/);
 return match?{x:Number(match[1]),y:Number(match[2])}:null;
}
function position(ref,id){
 const x=number(ref,'x'),y=number(ref,'y'),size=number(ref,'font-size')||16;
 const parent=ref.parentElement,anchor=ref.getAttribute('text-anchor')||'start';
 // These five rows have only 30 px between wires. Keep the original ref/value
 // to the left of the resistor and its supplier code above the right shoulder,
 // clear of the preceding row's resistor outline.
 // Derive positions from the symbol so re-annotating the composed F4 is stable.
 if(/^R40[1-5]$/.test(id)){
  const symbol=precedingSymbol(ref);
  if(!symbol)throw Error('Missing PWM resistor symbol '+id);
  ref.setAttribute('x',symbol.x-40);ref.setAttribute('y',symbol.y-12);ref.setAttribute('text-anchor','end');
  return {x:symbol.x+50,y:symbol.y-13,anchor:'middle'};
 }
 // Closely spaced bus rows have room beside the ref/value above each symbol,
 // but not for a second line between this resistor and the preceding row.
 if(/^R50[12]$/.test(id)||/^R80[1-7]$/.test(id)||id==='R840'){
  const symbol=precedingSymbol(ref);
  if(!symbol)throw Error('Missing bus resistor symbol '+id);
  ref.setAttribute('x',symbol.x-30);ref.setAttribute('y',symbol.y-(id==='R807'?36:18));ref.setAttribute('text-anchor','end');
  return {x:symbol.x+(/^R50[12]$/.test(id)?10:55),y:symbol.y-18,anchor:'middle'};
 }
 // Connector/IC headings are inside their outline. Large MCU refs are centered
 // inside the body, so keep the supplier code with that central identification.
 const body=[...parent.children].find(e=>e.tagName==='rect'&&e.matches('.chip,.connector')&&number(e,'x')<=x&&number(e,'x')+number(e,'width')>=x&&number(e,'y')<=y&&number(e,'y')+number(e,'height')>=y);
 if(body){
  // Stacked connectors have no free line above the outline. Keep the code
  // in the top header row with the reference, above the model and pin labels.
  if(['J301','J302'].includes(id)){
   ref.setAttribute('x',number(body,'x')+20);ref.setAttribute('text-anchor','start');
   return {x:number(body,'x')+number(body,'width')-20,y:number(body,'y')+19,anchor:'end'};
  }
  // Compact transceivers sit immediately below a panel subtitle. Use the
  // existing header space inside the chip; pins and wires keep their positions.
  if(['U2','U3','U4','U601','U702'].includes(id)){
   const top=number(body,'y'),model=ref.nextElementSibling;
   ref.setAttribute('y',top+44);ref.setAttribute('font-size','18');
   if(!model?.matches('text.heading'))throw Error('Missing transceiver model '+id);
   model.setAttribute('y',top+69);model.setAttribute('font-size','18');
   return {x:number(body,'x')+number(body,'width')/2,y:top+20,anchor:'middle'};
  }
  if(id==='J401')return {x:number(body,'x')+number(body,'width')-8,y:number(body,'y')-6,anchor:'end'};
  if(size>=32)return {x,y:y-size-8,anchor};
  return {x:number(body,'x')+number(body,'width')/2,y:number(body,'y')-6,anchor:'middle'};
 }
 // Local clearances to nearby net names / capacitor values in dense modules.
 if(id==='C211')return {x:x-32,y:y-size-5,anchor:'end'};
 if(id==='C802')return {x,y:y-size-19,anchor};
 // The feedback upper resistor sits beside the output inductor. Put its code
 // above the right shoulder, clear of the coil and the horizontal supply wire.
 if(['R905','R922'].includes(id))return {x:x+40,y:y-size-22,anchor:'start'};
 // Leave clearance to the bent cathode stroke beside these vertical diodes.
 if(['D902','D903','D904'].includes(id))return {x:x+12,y:y-size-5,anchor};
 if(['R306','R821'].includes(id)){
  const symbol=precedingSymbol(ref);
  if(!symbol)throw Error('Missing vertical resistor symbol '+id);
  return {x:symbol.x+16,y:y-size-5,anchor:'start'};
 }
 // Horizontal symbols print the ref and value below the body, except explicitly
 // above-body captions such as the crystal and bus terminators.
 if(ref.classList.contains('value')){
  const symbol=precedingSymbol(ref);
  if(symbol&&Math.abs(symbol.x-x)<1&&Math.abs(symbol.y-y)<80){
   return {x:x+(['R407','R408'].includes(id)?12:0),y:Math.min(y-size-5,symbol.y-19),anchor};
  }
  // Manual horizontal resistor/jumper drawings use y+30 for their caption.
  return {x,y:y-49,anchor};
 }
 return {x,y:y-size-5,anchor};
}
function append(source,components,panels,{baseWidth=3600,baseHeight=2546}={}){
 const dom=new JSDOM(source,{contentType:'image/svg+xml'}),doc=dom.window.document,svg=doc.documentElement;
 // F4 can already be annotated when composed into the full board.
 svg.querySelectorAll('.package-labels,style[data-package-style]').forEach(e=>e.remove());
 const style=doc.createElementNS(NS,'style');style.setAttribute('data-package-style','inline');style.textContent=css;svg.append(style);
 const refs=[...svg.querySelectorAll('text.ref,text.value')],cards=[],groups=[];
 for(const c of components.filter(c=>c.kind==='physical')){
  const s=c.packageSelection;if(!s)throw Error('Missing package selection '+c.ref);
  if(s.selectionStatus==='不适用'&&!s.lcscCode)continue; // PCB test pads are not purchased parts.
  const matches=refs.filter(t=>t.textContent===c.ref||t.textContent.startsWith(c.ref+' · ')||t.textContent.startsWith(c.ref+' '));
  if(matches.length!==1)throw Error('Expected one circuit reference for '+c.ref+', found '+matches.length);
  const ref=matches[0],parent=ref.parentElement,panelId=ref.closest('[data-panel]')?.getAttribute('data-panel')||ref.closest('[data-wired-module]')?.getAttribute('data-wired-module');
  const panel=panelId?panels.find(p=>p.id===panelId):panels.find(p=>p.title===c.area&&(!c.sheet||!p.sheet||c.sheet===p.sheet));
  if(!panel)throw Error('Missing circuit panel for '+c.ref);
  const at=position(ref,c.ref),shift=offset(parent),label=s.lcscCode||'待选型';
  const group=doc.createElementNS(NS,'g');group.setAttribute('class','package-labels');group.setAttribute('id','package-'+c.ref);group.setAttribute('data-package-ref',c.ref);group.setAttribute('data-package-status',s.selectionStatus);
  if(c.assembly==='默认不装')group.setAttribute('data-package-dnp','true');
  const text=doc.createElementNS(NS,'text');text.setAttribute('x',at.x);text.setAttribute('y',at.y);text.setAttribute('text-anchor',at.anchor);text.textContent=label;
  if(typeof s.lcscCode==='string'&&/^C\d+$/.test(s.lcscCode)&&s.lcscCode.trim()===s.lcscCode&&['商品已核对','条件候选','不适用'].includes(s.selectionStatus)){
   text.setAttribute('data-package-code',s.lcscCode);text.setAttribute('title','单击选中 '+s.lcscCode+'，按 C 复制');
   text.setAttribute('role','button');text.setAttribute('tabindex','0');text.setAttribute('aria-label','商家编号 '+s.lcscCode+'，按 C 复制');
  }
  group.append(text);parent.append(group);
  // Conservative bounds for navigation, not a claim about browser font metrics.
  const w=[...label].reduce((n,ch)=>n+(/[\u0000-\u007f]/.test(ch)?9:14),0),x=at.x+shift.x-(at.anchor==='middle'?w/2:at.anchor==='end'?w:0),y=at.y+shift.y-14;
  cards.push({ref:c.ref,panel:panel.id,x,y,w,h:18,status:s.selectionStatus});
 }
 for(const p of panels){const own=cards.filter(c=>c.panel===p.id);if(own.length)groups.push({id:p.id,title:p.title,x:p.x,y:p.y,w:p.w,h:p.h,refs:own.map(c=>c.ref)});}
 svg.setAttribute('viewBox',`0 0 ${baseWidth} ${baseHeight}`);
 const result={svg:svg.outerHTML,width:baseWidth,height:baseHeight,packageAnnotations:{groups,cards,red:'#b51f2d',placement:'inline-above-component'}};dom.window.close();return result;
}
module.exports={append,css};
