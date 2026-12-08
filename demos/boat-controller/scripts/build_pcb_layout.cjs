#!/usr/bin/env node
'use strict';
// Position-only concept; this file deliberately does not create EDA pads or nets.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const root = path.resolve(__dirname, '..');
const inputPath = path.join(root, 'design/无人船_整板_原理图连接表.json');
const sourcePath = path.join(root, 'scripts/data/revf-pcb-layout.json');
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const round = n => Math.round(n * 1000) / 1000;

// Body sizes follow common nominal package names, not a production land pattern.
// Gray/gold rectangles are illustrative terminals with no logical pin assignment.
const catalog = {
  '0603': {type:'passive',w:1.6,h:0.8,ew:2.3,eh:0.8},
  '0805': {type:'passive',w:2,h:1.25,ew:2.8,eh:1.25},
  '1210': {type:'passive',w:3.2,h:2.5,ew:4.1,eh:2.5},
  'SOIC-8': {type:'dual',w:4.9,h:3.9,ew:4.9,eh:6.2,pins:8},
  'ESOP-8': {type:'dual',w:4.9,h:3.9,ew:4.9,eh:6.2,pins:8},
  'TSSOP-14': {type:'dual',w:5,h:4.4,ew:5,eh:6.4,pins:14},
  'TSSOP-16': {type:'dual',w:5,h:4.4,ew:5,eh:6.4,pins:16},
  'SOT-23-3': {type:'sot',w:2.9,h:1.3,ew:2.9,eh:3,pins:3},
  'SOT-23-5': {type:'sot',w:2.9,h:1.3,ew:2.9,eh:3,pins:5},
  'VQFN-16-EP(3x3)': {type:'quad',w:3,h:3,ew:3.4,eh:3.4,pins:16},
  'LQFP-100(14x14)': {type:'quad',w:14,h:14,ew:16,eh:16,pins:100},
  'SMC(DO-214AB)': {type:'passive',w:6.9,h:5.9,ew:8.2,eh:5.9},
  'SMD,4x3mm': {type:'switch',w:3.9,h:3,ew:5.5,eh:3},
};

function geometry(c, p) {
  const s = c.packageSelection;
  if (s.targetPackage === 'SOD-323') return {type:'passive',w:1.7,h:1.3,ew:2.5,eh:1.3,targetOnly:true,dimensionStatus:'SOD-323机械名义尺寸；器件型号、额定值、端子公差和EDA焊盘待核'};
  // J601 2×4 is pending: use placement reserve dimensions, never a catalog footprint.
  if (s.selectionStatus === '待选型') {
    if (!p[3] || !p[4]) throw new Error(`${c.ref}: 未选型必须明确占位宽高`);
    return {type:'placeholder',w:p[3],h:p[4],ew:p[3],eh:p[4],dimensionStatus:'预留空间假设；不是实物尺寸'};
  }
  if (c.ref.startsWith('TP')) return {type:'testpad',w:1.6,h:1.6,ew:1.6,eh:1.6,dimensionStatus:'测试焊盘直径1.6mm为布局假设，夹具/阻焊待确认'};
  if (s.supplierPackage === 'Through Hole,P=2.54mm') {
    const count = Object.keys(c.pins).length;
    return {type:'header',w:2.54*count,h:2.54,ew:2.54*count,eh:2.54,pins:count,dimensionStatus:'2.54mm针距；本体外包框为名义示意，钻孔/庭院未定义'};
  }
  const g = catalog[s.supplierPackage];
  if (!g) throw new Error(`${c.ref}: 无封装尺寸示意 ${s.supplierPackage}`);
  if (g.type === 'header' && g.pitch) {
    const count = Object.keys(c.pins).length;
    if (count !== g.pins) throw new Error(`${c.ref}: 针数与封装示意不一致`);
    return {...g,w:g.pitch*count,ew:g.pitch*count,h:g.pitch,eh:g.pitch,
      dimensionStatus:`${g.pitch}mm 针距名义示意；焊盘、1 脚定位、线束方向与 EDA 封装待核`};
  }
  return {...g,dimensionStatus:s.supplierPackage==='SMD,4x3mm'?'3.9×3mm本体依据现有机械资料；端子示意，未绑定EDA库':'封装名义尺寸示意；具体公差、端子和EDA焊盘待核'};
}

function createModel() {
  const board = JSON.parse(fs.readFileSync(inputPath, 'utf8'));
  const source = JSON.parse(fs.readFileSync(sourcePath, 'utf8'));
  const physical = board.components.filter(c => c.kind === 'physical');
  const physicalRefs = new Set(physical.map(c => c.ref));
  for (const ref of Object.keys(source.placements)) if (!physicalRefs.has(ref)) throw new Error(`多余位号 ${ref}`);
  const components = physical.map(c => {
    const p = source.placements[c.ref];
    if (!p) throw new Error(`遗漏位号 ${c.ref}`);
    const g = geometry(c,p), rotationDeg=p[2]||0;
    if (![0,90,180,270].includes(rotationDeg)) throw new Error(`仅支持直角旋转 ${c.ref}`);
    const w = rotationDeg%180?g.eh:g.ew, h = rotationDeg%180?g.ew:g.eh;
    const s = c.packageSelection;
    return {
      ref:c.ref,value:c.value,domain:c.domain,area:c.area,assembly:c.assembly,
      isDnp:c.assembly==='默认不装',selectionStatus:s.selectionStatus,
      manufacturer:s.manufacturer,mpn:s.mpn,lcscCode:s.lcscCode,
      supplierPackage:s.supplierPackage,targetPackage:s.targetPackage||null,targetPitchMm:s.targetPitchMm||null,targetOnly:Boolean(g.targetOnly),edaBindingStatus:s.edaBindingStatus,
      conditions:s.conditions||[],evidence:s.evidence||[],
      xMm:p[0],yMm:p[1],rotationDeg,side:'Top',geometry:g,
      bbox:{x:round(p[0]-w/2),y:round(p[1]-h/2),width:round(w),height:round(h)},
      placeholder:g.type==='placeholder',padNumberMapping:null
    };
  });
  return {
    schemaVersion:1,revision:source.revision,title:source.title,generatedBy:'scripts/build_pcb_layout.cjs',
    sourceFiles:['design/无人船_整板_原理图连接表.json','scripts/data/revf-pcb-layout.json'],
    sourceHashes:{connectionTable:crypto.createHash('sha256').update(fs.readFileSync(inputPath)).digest('hex'),placements:crypto.createHash('sha256').update(fs.readFileSync(sourcePath)).digest('hex')},
    board:source.board,zones:source.zones,boundaries:source.boundaries,
    routing:{traces:[],vias:[],copper:[],ratsnest:[],status:'未布线'},
    counts:{physical:components.length,selected:components.filter(c=>c.lcscCode).length,pending:components.filter(c=>c.selectionStatus==='待选型').length,testpads:components.filter(c=>c.geometry.type==='testpad').length,dnp:components.filter(c=>c.isDnp).length,virtualExcluded:board.components.filter(c=>c.kind!=='physical').length},
    components
  };
}

function drawComponent(c) {
  const g=c.geometry;
  const rect=(x,y,w,h,cls,extra='')=>`<rect x="${round(x)}" y="${round(y)}" width="${round(w)}" height="${round(h)}" class="${cls}" ${extra}/>`;
  let shapes='';
  if (g.type==='placeholder') {
    shapes=rect(-g.w/2,-g.h/2,g.w,g.h,'unselected','rx="0.5"');
  } else if (g.type==='testpad') {
    shapes='<circle r="0.8" class="testpad"/><circle r="0.23" class="testpad-center"/>';
  } else {
    if (g.type==='passive'||g.type==='switch') {
      const tw=(g.ew-g.w)/2+0.4, th=g.type==='switch'?2:g.h;
      shapes+=rect(-g.ew/2,-th/2,tw,th,'terminal')+rect(g.ew/2-tw,-th/2,tw,th,'terminal');
    }
    if (['dual','quad'].includes(g.type)) {
      const n=g.pins/(g.type==='quad'?4:2), pitch=(g.w-0.8)/n, tw=Math.min(0.4,pitch*.6), th=(g.eh-g.h)/2+0.2;
      for(let i=0;i<n;i++){
        const x=(i-(n-1)/2)*pitch;
        shapes+=rect(x-tw/2,-g.eh/2,tw,th,'terminal')+rect(x-tw/2,g.eh/2-th,tw,th,'terminal');
        if(g.type==='quad') shapes+=rect(-g.ew/2,x-tw/2,th,tw,'terminal')+rect(g.ew/2-th,x-tw/2,th,tw,'terminal');
      }
    }
    if(g.type==='sot') {
      for(const x of [-0.95,0.95]) shapes+=rect(x-.25,g.h/2-.1,.5,(g.eh-g.h)/2+.1,'terminal');
      for(const x of (g.pins===3?[0]:[-.95,0,.95])) shapes+=rect(x-.25,-g.eh/2,.5,(g.eh-g.h)/2+.1,'terminal');
    }
    shapes+=rect(-g.w/2,-g.h/2,g.w,g.h,c.ref.startsWith('C')?'body capacitor':c.ref.startsWith('R')?'body resistor':'body','rx="0.12"');
    if(g.type==='header'){const pitch=g.pitch||2.54;for(let i=0;i<g.pins;i++) shapes+=rect((i-(g.pins-1)/2)*pitch-.32,-.32,.64,.64,'header-pin');}
    if(g.type==='switch') shapes+='<circle r="0.8" class="actuator"/>';
  }
  if(c.targetOnly) shapes+=rect(-g.ew/2,-g.eh/2,g.ew,g.eh,'target-outline');
  if(c.isDnp) shapes+=`<path d="M ${-g.ew/2} ${-g.eh/2} L ${g.ew/2} ${g.eh/2} M ${-g.ew/2} ${g.eh/2} L ${g.ew/2} ${-g.eh/2}" class="dnp-cross"/>`;
  // Small unselected parts keep their assumed geometry; labels move outside it.
  const smallPlaceholder=c.placeholder&&c.bbox.height<4;
  const labelY=c.placeholder?(smallPlaceholder?-c.bbox.height/2-.8:c.bbox.height<=5?-.6:.3):c.bbox.height/2+1.65;
  const ref=`<text class="ref-label" x="0" y="${labelY}">${esc(c.ref)}</text>`;
  const extra=c.placeholder?`<text class="pending-label" x="0" y="${smallPlaceholder?c.bbox.height/2+1.3:c.bbox.height<=5?1.3:2.5}">待选型</text>`:'';
  const dnp=c.isDnp?`<text class="dnp-label" x="${c.bbox.width/2+0.5}" y="0.4">DNP</text>`:'';
  return `<g class="component ${c.selectionStatus==='待选型'?'pending ':''}${c.isDnp?'dnp ':''}" data-ref="${c.ref}" data-status="${esc(c.selectionStatus)}" data-dnp="${c.isDnp}" data-placeholder="${c.placeholder}" tabindex="0" role="button" aria-label="${esc(c.ref+' '+c.value+' '+c.selectionStatus)}" transform="translate(${c.xMm} ${c.yMm})"><title>${esc(c.ref+' · '+c.value+' · '+(c.lcscCode||c.selectionStatus)+(c.isDnp?' · 默认不装':''))}</title><rect class="selection-ring" x="${-c.bbox.width/2-1}" y="${-c.bbox.height/2-1}" width="${c.bbox.width+2}" height="${c.bbox.height+2}" rx="0.5"/><g transform="rotate(${c.rotationDeg})">${shapes}</g>${ref}${extra}${dnp}</g>`;
}

function createSvg(model) {
  const w=model.board.widthMm,h=model.board.heightMm;
  return `<svg xmlns="http://www.w3.org/2000/svg" id="pcb-drawing" width="${w+20}mm" height="${h+29}mm" viewBox="-10 -15 ${w+20} ${h+29}" role="img" aria-labelledby="pcb-title pcb-desc">
  <title id="pcb-title">RevF元件布局草案：全部${model.counts.physical}个物理位号，无布线</title><desc id="pcb-desc">${w}×${h}mm为暂定板框；${model.counts.pending}个待选型含SOD-323目标名义尺寸与预留空间。${model.counts.dnp}个DNP保留，${model.counts.testpads}测试焊盘为占位。未绑定生产封装。</desc>
  <style>
  text{font-family:"Microsoft YaHei","Noto Sans CJK SC",Arial,sans-serif}.board{fill:#173f38;stroke:#82b5a5;stroke-width:.4}.zone{fill:#ffffff;fill-opacity:.018;stroke:#80b7a4;stroke-opacity:.27;stroke-width:.18}.zone-label{font-size:1.75px;fill:#98bbad;letter-spacing:.15px}.terminal{fill:#b8c5c5;stroke:#7c9090;stroke-width:.08}.header-pin{fill:#dcb768}.body{fill:#18252b;stroke:#8b9d9b;stroke-width:.14}.resistor{fill:#303b45}.capacitor{fill:#a5804c}.actuator{fill:#adbdc1}.unselected{fill:#194d43;stroke:#edb85e;stroke-width:.28;stroke-dasharray:1.25 .8}.target-outline{fill:none;stroke:#edb85e;stroke-width:.2;stroke-dasharray:.5 .3}.testpad{fill:#d4b76b;stroke:#f4dda7;stroke-width:.12}.testpad-center{fill:#8c7137}.ref-label{font-size:1.55px;text-anchor:middle;fill:#f4f6eb;paint-order:stroke;stroke:#173f38;stroke-width:.45;stroke-linejoin:round}.pending-label{font-size:1.15px;text-anchor:middle;fill:#edbd71}.dnp-cross{stroke:#f7a2af;stroke-width:.25}.dnp-label{font-size:1px;fill:#ffc0c9;paint-order:stroke;stroke:#173f38;stroke-width:.4}.dimension{stroke:#566a79;fill:none;stroke-width:.18}.dimension-label{font-size:2px;fill:#435869;text-anchor:middle}.top-title{font-size:3.2px;fill:#152d41;font-weight:700}.footnote{font-size:1.8px;fill:#4c6172}.scale-label{font-size:1.8px;fill:#40576a}.selection-ring{fill:none;stroke:#fff374;stroke-width:.5;visibility:hidden}.component{cursor:pointer}.component.selected .selection-ring,.component:focus .selection-ring{visibility:visible}.component.dim{opacity:.2}.component:hover .ref-label{fill:#fff374}
  </style><rect x="-10" y="-15" width="${w+20}" height="${h+29}" fill="#edf2f5"/><text class="top-title" x="0" y="-10">RevF / 03 PCB设计</text><text class="footnote" x="78" y="-10">顶部视图 · 元件位置草案 · 无布线 / 非生产文件</text>
  <rect class="board" x="0" y="0" width="${w}" height="${h}" rx="1"/>
  ${model.zones.map(z=>`<g data-zone="${z.id}"><rect class="zone" x="${z.x}" y="${z.y}" width="${z.width}" height="${z.height}" rx="1"/><text class="zone-label" x="${z.labelX??z.x+1.5}" y="${z.labelY??z.y+2.8}">${esc(z.title)}</text></g>`).join('\n')}
  ${model.components.map(drawComponent).join('\n')}
  <path class="dimension" d="M0 -2V-6 M${w} -2V-6 M0 -4H${w} M-2 0H-6 M-2 ${h}H-6 M-4 0V${h}"/><text class="dimension-label" x="${w/2}" y="-4.8">220 mm（暂定板框）</text><text class="dimension-label" transform="translate(-5.5 ${h/2}) rotate(-90)">160 mm（暂定）</text>
  <path class="dimension" d="M0 ${h+4}V${h+7} M20 ${h+4}V${h+7} M0 ${h+5.5}H20"/><text class="scale-label" x="23" y="${h+6.2}">20 mm</text><text class="footnote" x="53" y="${h+6.2}">虚线＝预留空间或SOD-323目标；粉叉＝DNP；端子仅示意</text><text class="footnote" x="0" y="${h+10.7}">全部位号逐件放置；封装尺寸/焊盘、安装孔、模块禁布与板框待实物及EDA验证。</text>
  </svg>`;
}

function browserApp(){
  const model=JSON.parse(document.querySelector('#pcb-data').textContent);
  const svg=document.querySelector('#pcb-drawing'), viewport=document.querySelector('#viewport');
  const byRef=new Map(model.components.map(c=>[c.ref,c]));
  const $=id=>document.getElementById(id);
  let box=[-10,-15,240,189], selected=null, dragging=null, moved=false;
  function apply(){svg.setAttribute('viewBox',box.join(' '));$('zoom-label').textContent=Math.round(240/box[2]*100)+'%';}
  function zoom(f){const nw=Math.min(450,Math.max(15,box[2]*f)),nh=nw*box[3]/box[2];box=[box[0]+(box[2]-nw)/2,box[1]+(box[3]-nh)/2,nw,nh];apply();}
  function fit(){box=[-10,-15,240,189];apply();}
  function textRow(label,value){const row=document.createElement('div');row.className='detail-row';const dt=document.createElement('strong'),dd=document.createElement('span');dt.textContent=label;dd.textContent=value||'—';row.append(dt,dd);return row;}
  function select(ref,focus){
    const c=byRef.get(ref);if(!c)return;selected=ref;
    svg.querySelectorAll('.component').forEach(g=>g.classList.toggle('selected',g.dataset.ref===ref));
    $('detail-title').textContent=c.ref+' · '+c.value;
    const rows=[['状态',c.selectionStatus+(c.isDnp?' / 默认DNP':'')],['供应商','嘉立创商城 / LCSC'],['品牌',c.manufacturer],['完整型号',c.mpn],['商家编号',c.lcscCode||(c.geometry.type==='testpad'?'不适用：裸PCB焊盘':'待选型')],['商品封装',c.supplierPackage],['目标封装',c.targetPackage],['目标间距',c.targetPitchMm?c.targetPitchMm+' mm':'—'],['位置',`X ${c.xMm} / Y ${c.yMm} mm；${c.rotationDeg}°；Top`],['本体/占位',`${c.geometry.w} × ${c.geometry.h} mm`],['尺寸依据',c.geometry.dimensionStatus],['EDA绑定',c.edaBindingStatus],['功能区域',c.area],['装配',c.assembly]];
    $('detail-rows').replaceChildren(...rows.map(r=>textRow(...r)));
    $('conditions').replaceChildren(...c.conditions.map(s=>{const li=document.createElement('li');li.textContent=s;return li;}));
    if(focus){const width=Math.max(35,c.bbox.width*2.3),height=width*189/240;box=[c.xMm-width/2,c.yMm-height/2,width,height];apply();}
  }
  function search(){
    const q=$('search').value.trim().toUpperCase(), mode=$('filter').value;
    const matches=model.components.filter(c=>(!q||[c.ref,c.value,c.lcscCode,c.mpn,c.supplierPackage,c.targetPackage,c.targetPitchMm].join(' ').toUpperCase().includes(q))&&(mode==='all'||mode==='pending'&&c.selectionStatus==='待选型'||mode==='dnp'&&c.isDnp||mode==='testpad'&&c.geometry.type==='testpad'));
    const refs=new Set(matches.map(c=>c.ref));svg.querySelectorAll('.component').forEach(g=>g.classList.toggle('dim',!refs.has(g.dataset.ref)));
    $('result-count').textContent=matches.length+' / '+model.components.length+' 位号';
    $('search-results').replaceChildren(...matches.slice(0,80).map(c=>{const b=document.createElement('button');b.className='result';b.textContent=c.ref+' · '+c.value+(c.lcscCode?' · '+c.lcscCode:'');b.onclick=()=>select(c.ref,true);return b;}));
    if(q&&byRef.has(q)&&refs.has(q))select(q,false);
  }
  $('search').addEventListener('input',search);$('filter').addEventListener('change',search);
  $('zoom-in').onclick=()=>zoom(.75);$('zoom-out').onclick=()=>zoom(1.333333);$('fit').onclick=fit;
  $('zone').addEventListener('change',e=>{const z=model.zones.find(z=>z.id===e.target.value);if(!z){fit();return;}let w=z.width+10,h=z.height+10;w=Math.max(w,h*240/189);h=w*189/240;box=[z.x+z.width/2-w/2,z.y+z.height/2-h/2,w,h];apply();});
  svg.addEventListener('click',e=>{if(moved){moved=false;return;}const g=e.target.closest('[data-ref]');if(g)select(g.dataset.ref,false);});
  svg.addEventListener('keydown',e=>{const g=e.target.closest('[data-ref]');if(g&&['Enter',' '].includes(e.key)){e.preventDefault();select(g.dataset.ref,false);}});
  viewport.addEventListener('wheel',e=>{e.preventDefault();zoom(e.deltaY>0?1.12:1/1.12);},{passive:false});
  viewport.addEventListener('pointerdown',e=>{if(e.button!==0)return;dragging={x:e.clientX,y:e.clientY,box:box.slice()};moved=false;});
  viewport.addEventListener('pointermove',e=>{if(!dragging)return;const dx=e.clientX-dragging.x,dy=e.clientY-dragging.y;if(Math.abs(dx)+Math.abs(dy)>4){moved=true;viewport.setPointerCapture(e.pointerId);}const r=viewport.getBoundingClientRect(),scale=Math.min(r.width/dragging.box[2],r.height/dragging.box[3]);if(scale>0){box=[dragging.box[0]-dx/scale,dragging.box[1]-dy/scale,dragging.box[2],dragging.box[3]];apply();}});
  viewport.addEventListener('pointerup',e=>{dragging=null;if(viewport.hasPointerCapture(e.pointerId))viewport.releasePointerCapture(e.pointerId);});
  viewport.addEventListener('pointercancel',()=>dragging=null);
  $('mobile-nav-toggle').onclick=()=>document.querySelector('.sidebar').classList.toggle('open');
  search();select('U1',false);apply();
}

function createHtml(model,svg){
  const data=JSON.stringify(model).replace(/</g,'\\u003c');
  return `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>03 PCB设计 · RevF 元件布局</title><link rel="stylesheet" href="硬件设计导航.css"><style>
  *{box-sizing:border-box}body{margin:0;background:#f1f5f8;color:#193043;font-family:"Microsoft YaHei",Arial,sans-serif}.document-main{max-width:none!important;padding:25px 25px!important}h1{font-size:28px;margin:5px 0 10px}h2{font-size:16px;margin:0 0 12px}.eyebrow{color:#50758a;font-size:12px;letter-spacing:2px}.intro{font-size:14px;color:#4f6879;line-height:1.8;max-width:1000px}.status-strip{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0}.status-strip span{padding:7px 12px;background:white;border:1px solid #dae3e9;border-radius:7px;font-size:12px}.status-strip b{font-size:17px;color:#19485c;margin-right:5px}.warning{background:#fff5df;color:#75541e;border-left:3px solid #dda348;padding:11px 14px;font-size:13px;line-height:1.7;margin-bottom:16px}.workspace{display:grid;grid-template-columns:minmax(0,1fr) 315px;gap:16px}.canvas-card,.inspector{border:1px solid #d7e1e7;border-radius:12px;background:white;overflow:hidden}.toolbar{display:flex;align-items:center;gap:7px;padding:10px;border-bottom:1px solid #dce5eb;flex-wrap:wrap}button,select,input{font:inherit}button,select{border:1px solid #cbd8e1;border-radius:5px;background:#fff;color:#244c64;padding:6px 9px;font-size:12px;cursor:pointer}button:hover{background:#e9f2f8}.toolbar .hint{font-size:11px;color:#657c8b;margin-left:auto}#zoom-label{min-width:40px;text-align:center;font-size:12px}#viewport{height:72vh;min-height:500px;max-height:920px;touch-action:none;overflow:hidden;background:#edf2f5;cursor:grab}#pcb-drawing{display:block;width:100%;height:100%;user-select:none}#viewport:active{cursor:grabbing}.legend{display:flex;gap:17px;flex-wrap:wrap;padding:11px 14px;color:#526a7a;font-size:12px}.key{display:inline-block;width:15px;height:10px;vertical-align:middle;margin-right:5px}.key.pending{border:1px dashed #b87d22}.key.selected{background:#173f38}.key.dnp{color:#b24266;font-size:17px;line-height:10px}.key.test{border-radius:50%;background:#c7a85a;width:10px}.inspector{padding:16px;align-self:start}.inspector input{width:100%;padding:9px 10px;border:1px solid #bfcfd9;border-radius:6px;font-size:13px}.filter-row{display:flex;align-items:center;justify-content:space-between;margin:9px 0;font-size:11px;color:#667e8d}#search-results{max-height:148px;overflow:auto;border-bottom:1px solid #e1e8ee;padding-bottom:10px;margin-bottom:16px}.result{display:block;width:100%;border:0;text-align:left;padding:5px 2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:11px}#detail-title{font-size:16px;line-height:1.5}.detail-row{display:grid;grid-template-columns:72px 1fr;gap:8px;font-size:12px;line-height:1.6;margin:7px 0}.detail-row strong{color:#7a8c98;font-weight:400}.detail-row span{overflow-wrap:anywhere}.detail-row:nth-child(5) span{color:#b5273e;font-weight:bold}#conditions{font-size:12px;line-height:1.6;color:#785328;padding-left:17px}.files{display:flex;gap:16px;flex-wrap:wrap;margin:15px 0;font-size:13px}.files a{color:#226a8b}.limits{padding:17px 20px;background:white;border:1px solid #d7e1e7;border-radius:10px;line-height:1.8;font-size:13px}.limits ul{padding-left:19px;color:#536c7c}.limits p{margin:8px 0}.mobile-nav-toggle{z-index:2000} @media(max-width:1200px){.workspace{grid-template-columns:minmax(0,1fr)}.inspector{display:grid;grid-template-columns:1fr 1fr;gap:0 22px}.search-box{grid-column:1}#detail-title,#detail-rows,#conditions{grid-column:2}#detail-title{grid-row:1}#detail-rows{grid-row:2/5}#conditions{grid-row:5}.inspector h2{grid-column:1}#viewport{height:70vh}}@media(max-width:700px){.document-main{padding:20px 12px!important}.inspector{display:block}#viewport{height:65vh;min-height:380px}h1{font-size:24px}}
  </style></head><body><button id="mobile-nav-toggle" class="mobile-nav-toggle" aria-label="切换导航">☰</button><aside class="sidebar"><a class="brand" href="无人船统一主板方案.html"><strong>无人船硬件</strong><small>RevF · 设计工作台</small></a><div class="nav-label">设计文档</div><nav class="doc-nav"><a href="无人船统一主板方案.html"><b>01</b> PCB 方案设计</a><a href="原理图设计.html"><b>02</b> 原理图设计</a><a href="PCB设计.html" class="active" aria-current="page"><b>03</b> PCB设计</a></nav><div class="nav-label">相关资料</div><nav class="doc-nav"><a href="RevF_封装与嘉立创选型.html">封装与商城编号</a><a href="原理图设计.html">查看原理图</a></nav></aside>
  <main class="document-main"><div class="eyebrow">REV F / COMPONENT PLACEMENT</div><h1>03 PCB设计</h1><p class="intro">按当前封装清单逐个放置芯片、接口、电阻、电容和测试焊盘。点击器件查看完整型号、嘉立创编号和坐标；滚轮缩放、拖动平移，可按位号定位。</p><div class="status-strip"><span><b>${model.counts.physical}</b>物理位号</span><span><b>${model.counts.selected}</b>有商品编号</span><span><b>${model.counts.pending}</b>待选型</span><span><b>${model.counts.testpads}</b>裸PCB测试点</span><span><b>${model.counts.dnp}</b>默认DNP</span><span><b>0</b>走线 / 过孔 / 铜皮</span></div><div class="warning">220 × 160 mm 为本次暂定板框。已选封装和SOD-323目标使用名义尺寸示意；ZH 1.50mm等未定型号仅预留空间。F901指定C46640955（0603）仅15V、保持100mA，不适用于当前电池输入。此图未绑定生产用EDA封装、焊盘编号或钻孔，不能直接投板。安装孔、模块禁布区及连接器线束方向尚待确认。</div>
  <div class="workspace"><section class="canvas-card"><div class="toolbar"><button id="zoom-out" aria-label="缩小">−</button><span id="zoom-label">100%</span><button id="zoom-in" aria-label="放大">＋</button><button id="fit">整板</button><select id="zone" aria-label="聚焦功能区域"><option value="">按功能区域定位</option>${model.zones.map(z=>`<option value="${z.id}">${esc(z.title)}</option>`).join('')}</select><span class="hint">Top · mm · 左上角为原点</span></div><div id="viewport">${svg}</div><div class="legend"><span><i class="key selected"></i>已选封装示意</span><span><i class="key pending"></i>预留空间 / SOD-323目标</span><span><i class="key dnp">×</i>默认不装</span><span><i class="key test"></i>测试焊盘占位</span></div></section><aside class="inspector"><div class="search-box"><h2>元件定位</h2><input id="search" placeholder="位号 / 型号 / C编号 / 数值" aria-label="搜索器件"><div class="filter-row"><select id="filter" aria-label="高亮范围"><option value="all">全部元件</option><option value="pending">待选型</option><option value="dnp">默认DNP</option><option value="testpad">测试点</option></select><span id="result-count"></span></div><div id="search-results"></div></div><h2 id="detail-title"></h2><div id="detail-rows"></div><ul id="conditions"></ul></aside></div>
  <div class="files"><a href="RevF_PCB布局.svg" download>下载矢量布局 SVG</a><a href="RevF_PCB布局.json" download>下载位置与封装清单 JSON</a><a href="RevF_封装与嘉立创选型.html">封装选型与证据</a></div><section class="limits"><h2>使用边界与后续落板</h2><ul>${model.boundaries.map(b=>`<li>${esc(b)}</li>`).join('')}</ul><p>相同颜色区域表示功能邻近关系，当前仅完成布局表达。进入EDA后需按实际引脚重新收紧去耦和电源回路，定义层叠、线宽、爬电距离、天线净空和结构约束，并完成正式封装核对与DRC。</p><p>ROM握手、Flash写入校验与通信收发：<strong>未测试</strong>。图中放置和二维外包框检查不证明电气或实板工作成功。</p></section></main><script type="application/json" id="pcb-data">${data}</script><script>(${browserApp.toString()})();</script></body></html>`;
}

function build(){
  const model=createModel(),svg=createSvg(model);
  fs.writeFileSync(path.join(root,'design/RevF_PCB布局.json'),JSON.stringify(model,null,2)+'\n');
  fs.writeFileSync(path.join(root,'design/RevF_PCB布局.svg'),svg+'\n');
  fs.writeFileSync(path.join(root,'design/PCB设计.html'),createHtml(model,svg));
  console.log(`PCB布局已生成：${model.counts.physical}物理位号 / ${model.counts.pending}待选型 / ${model.counts.dnp}DNP，无布线。`);
  return model;
}
if(require.main===module)build();
module.exports={createModel,createSvg,createHtml,build};
