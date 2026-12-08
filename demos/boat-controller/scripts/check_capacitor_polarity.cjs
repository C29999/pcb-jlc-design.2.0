'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {JSDOM}=require('jsdom');
const draw=require('./schematic_draw.cjs'),makeModule=require('./wired_module_draw.cjs');
const root=path.resolve(__dirname,'..');
const read=name=>fs.readFileSync(path.join(root,'design',name),'utf8');
const board=JSON.parse(read('无人船_整板_原理图连接表.json'));
const mapping=JSON.parse(read('无人船_整板_RevF_网表映射.json'));
const c812=board.components.find(c=>c.ref==='C812');
const polarity={positivePin:'1',negativePin:'2'};
const opened=[],results=[];
function document(svg){const dom=new JSDOM(svg);opened.push(dom);return dom.window.document;}
function markers(scope,ref){
 const nodes=[...scope.querySelectorAll(`[data-capacitor="${ref}"]`)];
 assert.equal(nodes.length,2,ref+' must have exactly two polarity marks');
 const positive=nodes.find(n=>n.dataset.polarity==='positive'),negative=nodes.find(n=>n.dataset.polarity==='negative');
 assert.ok(positive);assert.ok(negative);assert.equal(positive.textContent,'+');assert.equal(negative.textContent,'−');
 assert.equal(positive.dataset.pin,'1');assert.equal(negative.dataset.pin,'2');
 return {positive,negative};
}
function check(name,fn){try{fn();results.push({name,passed:true});}catch(e){results.push({name,passed:false,error:e.stack});}}
check('C812 positive/negative logical pins and exported mapping match USB_VBUS/GND',()=>{
 assert.deepEqual(c812.polarity,polarity);
 assert.equal(c812.pins[polarity.positivePin].net,'USB_VBUS');
 assert.equal(c812.pins[polarity.negativePin].net,'GND');
 assert.deepEqual(mapping.components.find(c=>c.ref==='C812').polarity,polarity);
 assert.deepEqual(mapping.components.find(c=>c.ref==='C812').pins,c812.pins);
 assert.match(c812.note,/逻辑1脚正极接USB_VBUS.*逻辑2脚负极接GND/);
 assert.match(c812.packageSelection.conditions.join('；'),/实际封装焊盘编号.*最终料号核对/);
 assert.equal(c812.packageSelection.selectionStatus,'待选型');
 assert.equal(c812.packageSelection.lcscCode,null);
 assert.deepEqual(board.components.filter(c=>c.polarity).map(c=>c.ref),['C812']);
 for(const ref of ['C901','C905','C906','C913','C914','C924','C925','C926','C927']){
  const c=board.components.find(c=>c.ref===ref);assert.equal(c.polarity,undefined,ref);
  assert.equal(c.packageSelection.capacitorTechnology,'陶瓷 MLCC',ref);
 }
});
check('Source capacitor symbol records polarity and shows upright positive/negative marks',()=>{
 const d=draw();d.cap(100,100,'C812','150µF*','USB_VBUS','GND','',{polarized:true});
 assert.deepEqual(d.components[0].polarity,polarity);
 const {positive,negative}=markers(document('<svg>'+d.output()+'</svg>'),'C812');
 assert.ok(+positive.getAttribute('y')<133);assert.ok(+negative.getAttribute('y')>143);
 const plain=draw();plain.cap(100,100,'C813','10µF*','USB_VBUS');
 assert.equal(plain.components[0].polarity,undefined);assert.ok(!plain.output().includes('data-polarity'));
});
check('Wired capacitor polarity follows pins in both orientations, reversed and hidden captions',()=>{
 for(const vertical of [false,true])for(const reverse of [false,true])for(const caption of ['end','left','above',false]){
  const m=makeModule({id:'polarity-test',w:600,h:400,title:'Polarity test'},'',[c812]);
  const endpoints=vertical?[200,150,200,300]:[150,200,350,200];
  const [a,b]=m.part('C812',...endpoints,{reverse,caption});m.label(a);m.label(b);
  const {positive,negative}=markers(document('<svg>'+m.finish()+'</svg>'),'C812');
  const axis=vertical?'y':'x',center=vertical?225:250;
  assert.ok((+positive.getAttribute(axis)-center)*(reverse?1:-1)>0);
  assert.ok((+negative.getAttribute(axis)-center)*(reverse?-1:1)>0);
  assert.equal((reverse?b:a).n,'USB_VBUS');assert.equal((reverse?a:b).n,'GND');
  assert.ok(!positive.closest('[transform]'),'Polarity text must remain upright');
  if(vertical)assert.equal(+positive.getAttribute('x'),caption==='left'?225:175);
  else assert.equal(+positive.getAttribute('y'),caption==='above'?227:183);
 }
});
check('Generated SVG and HTML show C812 polarity beside the correctly connected capacitor plates',()=>{
 for(const file of ['无人船_整板_原理图.svg','原理图设计.html']){
  const doc=document(read(file)),panel=doc.querySelector('[data-wired-module="usb-camera"]');assert.ok(panel,file);
  const {positive,negative}=markers(panel,'C812');
  const px=+positive.getAttribute('x'),py=+positive.getAttribute('y'),ny=+negative.getAttribute('y');
  assert.ok(py<ny);assert.equal(px,+negative.getAttribute('x'));
  const cx=px+25,cy=(py+ny)/2-5;
  const symbol=[...panel.querySelectorAll('g[transform]')].find(g=>g.getAttribute('transform')===`translate(${cx} ${cy}) rotate(90)`);
  assert.ok(symbol,file+' polarized capacitor plates');
  assert.equal(symbol.querySelectorAll('line:not([data-wire])').length,2);
  const wire=(net,y)=>[...panel.querySelectorAll('line[data-wire]')].some(l=>l.dataset.wire===net&&+l.getAttribute('x1')===cx&&+l.getAttribute('x2')===cx&&[+l.getAttribute('y1'),+l.getAttribute('y2')].includes(y));
  assert.ok(wire('USB_VBUS',cy-6),file+' positive plate connection');
  assert.ok(wire('GND',cy+6),file+' negative plate connection');
  assert.equal(panel.querySelectorAll('[data-capacitor="C813"]').length,0);
  for(const ref of ['C901','C905','C906','C913','C914','C924','C925','C926','C927'])assert.equal(doc.querySelectorAll(`[data-capacitor="${ref}"]`).length,0,ref);
 }
});
for(const dom of opened)dom.window.close();
const report={passed:results.every(r=>r.passed),checks:results};
fs.mkdirSync(path.join(root,'reports'),{recursive:true});
fs.writeFileSync(path.join(root,'reports/capacitor-polarity-check.json'),JSON.stringify(report,null,2));
console.log(JSON.stringify(report,null,2));if(!report.passed)process.exitCode=1;
