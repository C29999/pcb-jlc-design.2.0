#!/usr/bin/env node
'use strict';
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const {JSDOM,VirtualConsole}=require('jsdom');
const {createModel,createSvg,createHtml}=require('./build_pcb_layout.cjs');
const {addContext}=require('./add_demo_context.cjs');
const root=path.resolve(__dirname,'..');
const read=f=>fs.readFileSync(path.join(root,f),'utf8');
const source=JSON.parse(read('design/无人船_整板_原理图连接表.json'));
const model=JSON.parse(read('design/RevF_PCB布局.json'));
const svgText=read('design/RevF_PCB布局.svg');
const html=read('design/PCB设计.html');
const physical=source.components.filter(c=>c.kind==='physical');
const errors=[];
function check(ok,message){if(!ok)errors.push(message);}
const expected=new Map(physical.map(c=>[c.ref,c]));
const actual=new Map(model.components.map(c=>[c.ref,c]));
check(actual.size===model.components.length,'布局含重复位号');
check(actual.size===expected.size,'物理位号数量不同');
for(const [ref,s] of expected){
  const c=actual.get(ref);
  if(!c){errors.push(`遗漏 ${ref}`);continue;}
  check(c.value===s.value,`${ref}: 数值与源不一致`);
  check(c.lcscCode===s.packageSelection.lcscCode,`${ref}: 商家编号不一致`);
  check(c.supplierPackage===s.packageSelection.supplierPackage,`${ref}: 商品封装不一致`);
  check(c.selectionStatus===s.packageSelection.selectionStatus,`${ref}: 选型状态不一致`);
  check(c.placeholder===(s.packageSelection.selectionStatus==='待选型'&&s.packageSelection.targetPackage!=='SOD-323'),`${ref}: 虚线占位状态不一致`);
  check(c.targetPackage===(s.packageSelection.targetPackage||null),`${ref}: 目标封装不一致`);
  check(c.targetPitchMm===(s.packageSelection.targetPitchMm||null),`${ref}: 目标间距不一致`);
  check(c.isDnp===(s.assembly==='默认不装'),`${ref}: DNP装配状态被改变`);
  check(c.padNumberMapping===null,`${ref}: 草案不应含未核实的焊盘映射`);
  const b=c.bbox;
  check([c.xMm,c.yMm,c.rotationDeg,b.x,b.y,b.width,b.height].every(Number.isFinite),`${ref}: 非有限坐标/尺寸`);
  check(b.width>0&&b.height>0,`${ref}: 无效外包框`);
  check(b.x>=0&&b.y>=0&&b.x+b.width<=model.board.widthMm&&b.y+b.height<=model.board.heightMm,`${ref}: 超出暂定板框`);
  if(c.geometry.type==='testpad')check(!c.lcscCode,`${ref}: 裸PCB测试点不应捏造商家编号`);
}
for(const c of model.components)check(expected.has(c.ref),`未知/虚拟位号被放置 ${c.ref}`);
const overlaps=[];
for(let i=0;i<model.components.length;i++)for(let j=i+1;j<model.components.length;j++){
  const a=model.components[i],b=model.components[j],x=a.bbox,y=b.bbox;
  if(x.x<y.x+y.width-1e-6&&x.x+x.width>y.x+1e-6&&x.y<y.y+y.height-1e-6&&x.y+x.height>y.y+1e-6)overlaps.push(`${a.ref}/${b.ref}`);
}
check(!overlaps.length,`示意外包框重叠：${overlaps.join(', ')}`);
for(const key of ['traces','vias','copper','ratsnest'])check(Array.isArray(model.routing[key])&&model.routing[key].length===0,`要求无布线，但${key}不为空`);
check(model.board.thicknessMm===null&&model.board.mountingHoles.length===0,'不应凭空添加厚度或安装孔');
check(model.components.filter(c=>c.ref==='U701').length===1&&actual.get('U701').placeholder,'U701应保留一个未选核心板占位');
check(!model.components.some(c=>c.ref==='AIS_PORT'),'AIS虚拟页端口被误画成实体器件');
check(model.counts.pending===41,'待选型应为41处');
check(model.components.filter(c=>c.placeholder).length===38,'未选型空间占位应为38处');
check(model.components.filter(c=>c.targetOnly).length===3,'仅机械目标外形应为3处');
check(model.components.filter(c=>c.targetOnly).map(c=>c.ref).sort().join(',')==='D901,D903,D904','仅机械目标应限于三颗SOD-323');
for(const ref of ['D901','D903','D904']){
  const c=actual.get(ref),g=c?.geometry;
  check(c?.targetOnly===true&&c.placeholder===false&&c.selectionStatus==='待选型',`${ref}: SOD-323必须是待选型机械目标`);
  check(c?.targetPackage==='SOD-323'&&c.lcscCode===null&&c.supplierPackage===null,`${ref}: 不应将机械目标当作已选商品`);
  check(g?.type==='passive'&&g.w===1.7&&g.h===1.3&&g.ew===2.5&&g.eh===1.3&&g.targetOnly===true,`${ref}: SOD-323机械示意尺寸错误`);
  check(/机械名义尺寸/.test(g?.dimensionStatus)&&/焊盘待核/.test(g?.dimensionStatus),`${ref}: 机械示意边界必须明确`);
}
const zh=model.components.filter(c=>c.targetPackage==='ZH 1.50 mm');
check(zh.length===23,'ZH 1.50mm布局位号应为23处');
for(const c of zh)check(c.targetPitchMm===1.5&&c.placeholder&&!c.targetOnly&&c.lcscCode===null,`${c.ref}: ZH需保持1.50mm待选占位`);
const j601=actual.get('J601');
check(j601?.lcscCode===null&&j601.placeholder===true&&j601.targetPitchMm===2.54&&j601.targetPackage==='2×4 排针'&&j601.selectionStatus==='待选型','J601必须为2×4排针待选型占位');
const j601Reserve=JSON.parse(read('scripts/data/revf-pcb-layout.json')).placements.J601;
check(j601?.geometry.type==='placeholder'&&j601.geometry.w===j601Reserve[3]&&j601.geometry.h===j601Reserve[4],'J601宽高必须来自placement空间预留，不得伪造生产封装');
for(const ref of ['C905','C906','C913','C914','C924','C925','C926','C927']){
  const c=actual.get(ref),g=c?.geometry;
  check(c?.supplierPackage==='1210'&&!c.placeholder&&g?.type==='passive'&&g.w===3.2&&g.h===2.5,`${ref}: 47µF陶瓷1210示意错误`);
}
check(actual.get('C901')?.placeholder&&actual.get('C901').supplierPackage===null,'C901陶瓷MLCC封装待选应保持空间占位');
const fuse=actual.get('F901');
check(fuse?.lcscCode==='C46640955'&&fuse.supplierPackage==='0603'&&fuse.selectionStatus==='不适用','F901指定0603商品与电气不适用状态不应丢失');
check(fuse?.geometry.type==='passive'&&fuse.geometry.w===1.6&&fuse.geometry.h===0.8&&!fuse.placeholder&&!fuse.targetOnly,'F901应采用0603名义尺寸示意');
const regenerated=createModel();
try{assert.deepEqual(model,regenerated);}catch{errors.push('输出JSON与当前设计源/坐标源不同步，请重新生成');}
check(svgText.trim()===createSvg(regenerated).trim(),'SVG与布局源不同步');
check(html===addContext(createHtml(regenerated,createSvg(regenerated))),'HTML与布局源不同步');

const runtimeErrors=[];
const virtualConsole=new VirtualConsole();
virtualConsole.on('jsdomError',e=>runtimeErrors.push(e.message));
const dom=new JSDOM(html,{runScripts:'dangerously',url:'file:///'+path.join(root,'design/PCB设计.html').replace(/\\/g,'/'),virtualConsole});
const document=dom.window.document;
const nodes=[...document.querySelectorAll('#pcb-drawing .component')];
check(nodes.length===physical.length,'SVG未逐器件生成');
check(new Set(nodes.map(n=>n.dataset.ref)).size===physical.length,'SVG位号重复');
for(const node of nodes){
  const c=actual.get(node.dataset.ref);
  check(!!c,`SVG出现多余位号 ${node.dataset.ref}`);
  check(node.querySelector('.ref-label')?.textContent===c?.ref,`${c?.ref}: 位号标签缺失`);
  check(!!node.querySelector('.unselected')===c?.placeholder,`${c?.ref}: 未选型虚线外形缺失`);
  check(!!node.querySelector('.target-outline')===c?.targetOnly,`${c?.ref}: 目标封装虚线缺失`);
  check(!!node.querySelector('.dnp-cross')===c?.isDnp,`${c?.ref}: DNP叉标与源不同`);
}
const click=ref=>document.querySelector(`[data-ref="${ref}"]`).dispatchEvent(new dom.window.MouseEvent('click',{bubbles:true}));
click('C101');check(document.querySelector('#detail-title').textContent.startsWith('C101 ·'),'小电容点击详情失败');
click('R735');check(document.querySelector('#detail-title').textContent.startsWith('R735 ·'),'小电阻点击详情失败');
click('U701');check(document.querySelector('#detail-rows').textContent.includes('预留空间假设'),'未选型尺寸假设未展示');
const search=document.querySelector('#search');search.value='C21189';search.dispatchEvent(new dom.window.Event('input'));
check(document.querySelector('#search-results').textContent.includes('R101'),'按嘉立创编号查询失败');
check(document.querySelectorAll('.component.dim').length>0,'查询高亮失败');
search.value='';search.dispatchEvent(new dom.window.Event('input'));
const filter=document.querySelector('#filter');filter.value='pending';filter.dispatchEvent(new dom.window.Event('change'));
check(document.querySelectorAll('.component:not(.dim)').length===model.counts.pending,'待选型过滤数量不一致');
filter.value='dnp';filter.dispatchEvent(new dom.window.Event('change'));
check(document.querySelectorAll('.component:not(.dim)').length===model.counts.dnp,'DNP过滤数量不一致');
const svg=document.querySelector('#pcb-drawing');const before=svg.getAttribute('viewBox');document.querySelector('#zoom-in').click();check(svg.getAttribute('viewBox')!==before,'放大按钮未更新视区');document.querySelector('#fit').click();check(svg.getAttribute('viewBox')===before,'整板复位失败');
const zone=document.querySelector('#zone');zone.value='f4';zone.dispatchEvent(new dom.window.Event('change'));check(svg.getAttribute('viewBox')!==before,'区域聚焦失败');
check(!runtimeErrors.length,`页面JS错误：${runtimeErrors.join('; ')}`);
dom.window.close();
if(errors.length){console.error(errors.map(e=>'FAIL: '+e).join('\n'));process.exitCode=1;}else{
  console.log(`PASS PCB：${physical.length}物理位号唯一且完整；${model.counts.pending}待选型；${model.counts.dnp}DNP；${model.counts.testpads}测试点。`);
  console.log('PASS 二维示意外包框：无越界、无重叠；无走线/过孔/铜皮；生成结果与源同步。');
  console.log('PASS 交互：小R/C点击、商家编号搜索、待选型/DNP高亮、缩放、整板和区域定位。');
  console.log('范围：这些检查不属于PCB DRC、实际焊盘校验或实板通信/烧录测试。');
}
