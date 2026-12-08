'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {JSDOM,VirtualConsole}=require('jsdom');
const root=path.resolve(__dirname,'..'),design=path.join(root,'design');
const read=file=>fs.readFileSync(path.join(root,file),'utf8');
const json=file=>JSON.parse(read(file));
const sha=file=>crypto.createHash('sha256').update(fs.readFileSync(path.join(root,file))).digest('hex');
const registry=json('scripts/data/revf-package-selection.json');
const board=json('design/无人船_整板_原理图连接表.json');
const baseline=json('references/package-selection-20261120/baseline-connections.json');
const mapping=json('design/无人船_整板_RevF_网表映射.json');
const stem='RevF_封装与嘉立创选型';
const selection=json('design/'+stem+'.json');
const physical=board.components.filter(c=>c.kind==='physical');
const byRef=new Map(physical.map(c=>[c.ref,c]));
const results=[],opened=[],supplierCache=new Map();
async function check(name,fn){try{await fn();results.push({name,passed:true});}catch(e){results.push({name,passed:false,error:e.message});}}
function csvParse(input){
 const rows=[];let row=[],field='',quoted=false;const text=input.replace(/^\uFEFF/,'');
 for(let i=0;i<text.length;i++){const c=text[i];if(c==='"'){if(quoted&&text[i+1]==='"'){field+='"';i++;}else quoted=!quoted;}else if(c===','&&!quoted){row.push(field);field='';}else if((c==='\n'||c==='\r')&&!quoted){if(c==='\r'&&text[i+1]==='\n')i++;row.push(field);rows.push(row);row=[];field='';}else field+=c;}
 assert.equal(quoted,false,'Unclosed CSV field');if(field||row.length){row.push(field);rows.push(row);}return rows;
}
function setup(name){
 const errors=[],downloads=[],objects=new Map(),vc=new VirtualConsole();vc.on('jsdomError',e=>errors.push(e.message));
 const dom=new JSDOM(read('design/'+name),{url:'https://local-validation.invalid/'+encodeURIComponent(name),runScripts:'outside-only',virtualConsole:vc});opened.push(dom);
 const w=dom.window,d=w.document;w.addEventListener('error',e=>errors.push(e.message));
 w.Element.prototype.scrollTo=function(){};w.Element.prototype.scrollIntoView=function(){};
 w.HTMLDialogElement.prototype.showModal=function(){this.setAttribute('open','');};w.HTMLDialogElement.prototype.close=function(){this.removeAttribute('open');};
 w.ResizeObserver=class{observe(){} disconnect(){}};w.print=()=>{};
 w.URL.createObjectURL=blob=>{const key='blob:package-qa-'+objects.size;objects.set(key,blob);return key;};w.URL.revokeObjectURL=()=>{};
 w.HTMLAnchorElement.prototype.click=function(){downloads.push({name:this.download,blob:objects.get(this.href)});};
 const view=d.getElementById('view');if(view){Object.defineProperty(view,'clientWidth',{value:1200});Object.defineProperty(view,'clientHeight',{value:800});}
 for(const s of d.scripts){if(s.type==='application/json')continue;assert.ok(!s.src,'Unexpected external script');w.eval(s.textContent);}
 return {w,d,errors,downloads};
}
function supplier(p){
 const e=p.evidence.find(e=>e.kind==='商城快照');assert.ok(e,p.ref||p.name);
 const r=json(e.file);assert.equal(r.code,p.lcscCode);assert.equal(r.mpn,p.mpn);
 assert.equal(r.manufacturer.name,p.manufacturer);assert.equal(r.properties.Package,p.supplierPackage);
 assert.equal(r.archiveSha256,e.archiveSha256);assert.equal(r.url,e.url);
 if(p.supplierProperties)assert.deepEqual(p.supplierProperties,r.properties);
 assert.ok(r.publicDemoScope);assert.equal(e.snapshot,undefined);
 supplierCache.set(p.lcscCode,r);
}
async function main(){
 await check('Every physical reference has exactly one selection; virtual ports are excluded',()=>{
  assert.equal(board.components.length,243);assert.equal(physical.length,236);assert.equal(board.components.length-physical.length,7);
  assert.equal(new Set(registry.components.map(p=>p.ref)).size,registry.components.length);
  assert.deepEqual(registry.components.map(p=>p.ref).sort(),physical.map(p=>p.ref).sort());
  for(const p of registry.components){
   assert.equal(p.expectedDesignValue,byRef.get(p.ref).value,p.ref);
   assert.ok(Object.hasOwn(registry.statusDefinitions,p.selectionStatus));
   assert.ok(Array.isArray(p.conditions),p.ref);
   if(p.selectionStatus!=='商品已核对')assert.ok(p.conditions.length,'Unresolved condition missing: '+p.ref);
   assert.ok(p.recommendedFootprint,p.ref);
   if(p.selectionStatus==='不适用'){
    if(p.ref==='F901'){assert.equal(p.lcscCode,'C46640955');assert.match(p.edaBindingStatus,/未绑定/);}else{assert.match(p.ref,/^TP\d+$/);assert.equal(p.edaBindingStatus,'PCB测试焊盘待定义');}
   }else assert.match(p.edaBindingStatus,/未绑定/);
   assert.equal(Boolean(p.lcscCode),['商品已核对','条件候选'].includes(p.selectionStatus)||(p.ref==='F901'&&p.selectionStatus==='不适用'),p.ref);
  }
  const codes=registry.components.filter(p=>p.lcscCode);assert.equal(codes.length,183);assert.equal(new Set(codes.map(p=>p.lcscCode)).size,40);
  assert.deepEqual(Object.fromEntries(Object.keys(registry.statusDefinitions).map(s=>[s,registry.components.filter(p=>p.selectionStatus===s).length])),{'商品已核对':163,'条件候选':19,'待选型':41,'不适用':13});
 });
 await check('Historical supplier fields match the registry (original snapshots not redistributed or reverified)',()=>{
  for(const p of [...registry.components,...registry.accessories].filter(p=>p.lcscCode)){assert.match(p.lcscCode,/^C\d+$/);supplier(p);}
  assert.equal(supplierCache.size,40);
 });
 await check('Omitted mechanical sources have traceable source-register entries, not bundled PDFs',()=>{
  const records=json('docs/source-register.json').sources;
  for(const p of registry.components)for(const e of p.evidence.filter(e=>e.kind==='机械图')){
   assert.ok(e.file.startsWith('docs/source-register.html#'));
   assert.ok(records.some(r=>r.id===e.file.split('#')[1]&&r.sha256===e.sha256));
  }
 });
 await check('Authorized package/value changes preserve pins, networks, switches, assembly and TEL connectivity',()=>{
  const electrical=c=>Object.fromEntries(['ref','value','kind','pins','assembly','switchStates','defaultState'].filter(k=>Object.hasOwn(c,k)).map(k=>[k,c[k]]));
  // The retired JP601–JP603 jumper scheme, the pending J601 2x4 IMU header, the IMU bus/LED
  // rework parts, and the virtual page-ports they touch are the authorized rework of this
  // revision. Baseline files stay untouched historical evidence, so the comparison is a
  // normalized diff: those references are excluded on both sides and the connectivity they
  // introduce is verified by the net and TEL comparisons below.
  const rework=new Set(['J601','JP601','JP602','JP603','R630','R631','R632','R633','R634','D641','D642','D643','D644','D645','D646','R641','R642','R643','R644','R645','R646','P_IMU','P_STATUS','P_CSI','P_DVP']);
  // CSI/DVP now use text reservations; their old virtual endpoints are excluded only.
  for(const ref of ['P_CSI','P_DVP'])assert.ok(!board.components.some(c=>c.ref===ref));
  const newNets=new Set(['IMU_SCK','IMU_MOSI','IMU_MISO','IMU_CS','IMU_TX','IMU_RX','LED_HEARTBEAT','LED_IMU','LED_DEPTH','LED_USONIC','LED_COMMS']);
  const allowed=new Set(['F901','D903','D904']);
  const current=new Map(board.components.map(c=>[c.ref,c]));
  const expected=baseline.components.map(c=>{if(!allowed.has(c.ref))return c;assert.equal(current.get(c.ref).value,registry.components.find(p=>p.ref===c.ref).expectedDesignValue);return {...c,value:current.get(c.ref).value};});
  // Only a pin that was NC in the baseline may join one of the explicitly authorized new
  // nets; every other pin/network change still has to match the baseline exactly.
  const baselinePins=new Map(baseline.components.map(c=>[c.ref,c.pins]));
  const ncView=c=>{const e=electrical(c);if(!e.pins)return e;const base=baselinePins.get(c.ref);
   return {...e,pins:Object.fromEntries(Object.entries(e.pins).map(([pin,p])=>[pin,newNets.has(p.net)&&base?.[pin]?.net===null?{...p,net:null}:p]))};};
  assert.deepEqual(board.components.filter(c=>!rework.has(c.ref)).map(ncView),expected.filter(c=>!rework.has(c.ref)).map(ncView));
  const strip=nets=>{const out={};for(const [name,nodes] of Object.entries(nets)){const keep=nodes.filter(n=>!rework.has(n.ref));if(keep.length)out[name]=keep;}return out;};
  const currentNets=strip(board.nets),baselineNets=strip(baseline.nets);
  assert.deepEqual(Object.keys(currentNets).filter(name=>!Object.hasOwn(baselineNets,name)).sort(),[...newNets].sort());
  assert.deepEqual(Object.fromEntries(Object.entries(currentNets).filter(([name])=>!newNets.has(name))),baselineNets);
  assert.equal(Object.keys(board.nets).length,197);
  // TEL $NETS only: unwrap the ',<newline> continuation' folding, then compare per-network
  // node lists with REWORK nodes removed instead of comparing raw text.
  const telNets=text=>{const at=text.indexOf('$NETS');assert.ok(at>=0,'TEL network section missing');const nets={};let section='';
   for(const line of text.slice(at).replace(/,\r?\n[ \t]+/g,' ').split(/\r?\n/)){if(!line)continue;if(line[0]==='$'){section=line;continue;}if(section!=='$NETS')continue;
    const m=/^'([^']+)' ;\s+(.+)$/.exec(line.trim());assert.ok(m,'Invalid TEL network line: '+line);assert.ok(!Object.hasOwn(nets,m[1]),'Duplicate TEL network '+m[1]);nets[m[1]]=m[2].trim().split(/\s+/);}
   return nets;};
  const stripTel=nets=>{const out={};for(const [name,nodes] of Object.entries(nets)){const keep=nodes.filter(node=>!rework.has(node.split('.')[0])).sort();if(keep.length)out[name]=keep;}return out;};
  const currentTel=stripTel(telNets(read('design/无人船_整板_RevF.tel'))),baselineTel=stripTel(telNets(read('references/package-selection-20261120/baseline.tel')));
  assert.deepEqual(Object.keys(currentTel).filter(name=>!Object.hasOwn(baselineTel,name)).sort(),[...newNets].sort());
  assert.deepEqual(Object.fromEntries(Object.entries(currentTel).filter(([name])=>!newNets.has(name))),baselineTel);
  assert.equal(physical.filter(c=>c.assembly==='默认不装').length,26);
 });
 await check('Board, selection export, TEL mapping and supplier registry stay synchronized',()=>{
  for(const p of registry.components){const c=byRef.get(p.ref),m=mapping.components.find(c=>c.ref===p.ref),s=selection.components.find(c=>c.ref===p.ref);
   assert.deepEqual(c.packageSelection,p,p.ref);assert.equal(c.footprint,p.recommendedFootprint);assert.deepEqual(m.packageSelection,p);assert.equal(m.sourceFootprint,p.recommendedFootprint);
   assert.equal(m.footprint,'PENDING_'+p.ref);assert.equal(m.device,'DEVICE_'+p.ref);
   assert.deepEqual(s,{...p,domain:c.domain,value:c.value,assembly:c.assembly});
  }
  assert.equal(selection.components.length,physical.length);assert.equal(mapping.components.length,physical.length);assert.deepEqual(selection.statusDefinitions,registry.statusDefinitions);assert.deepEqual(selection.boundaries,registry.boundaries);
  assert.deepEqual(selection.summary,{physical:236,withCode:183,uniqueCodes:40,byStatus:{'商品已核对':163,'条件候选':19,'待选型':41,'不适用':13}});
 });
 await check('Static BOM preserves every reference, assembly status, supplier identity and evidence',()=>{
  const text=read('design/'+stem+'_BOM.csv');assert.ok(text.startsWith('\uFEFF'));assert.ok(text.includes('\r\n'));const rows=csvParse(text),[header,...data]=rows;
  assert.equal(header.length,14);assert.equal(header[8],'嘉立创/LCSC C编号');assert.deepEqual(rows,[board.bom.columns,...board.bom.rows]);assert.equal(data.length,236);assert.equal(new Set(data.map(r=>r[1])).size,236);
  for(const c of physical){const p=c.packageSelection,r=data.find(r=>r[1]===c.ref);assert.equal(r.length,14);assert.deepEqual(r.slice(0,5),[c.domain,c.ref,c.value,c.footprint,c.assembly]);assert.equal(r[5],c.note||'');assert.deepEqual(r.slice(6,13),[p.manufacturer||'',p.mpn||'',p.lcscCode||'',p.supplierPackage||'',p.selectionStatus,p.edaBindingStatus,p.conditions.join('；')]);for(const e of p.evidence){if(e.file)assert.ok(r[13].includes(e.file));if(e.snapshot)assert.ok(r[13].includes(e.snapshot));}}
 });
 await check('Key package distinctions and unresolved power/interface risks remain explicit',()=>{
  for(const ref of ['C703','C911']){const p=byRef.get(ref).packageSelection;assert.equal(p.lcscCode,'C45783');assert.equal(p.recommendedFootprint,'0805');assert.equal(p.selectionStatus,'条件候选');}
  assert.equal(byRef.get('U803').packageSelection.lcscCode,'C2653307');assert.equal(byRef.get('U803').footprint,'TSSOP-14');
  assert.ok(!byRef.has('JP601'));assert.ok(!byRef.has('JP602'));assert.ok(!byRef.has('JP603'));
  const j601=byRef.get('J601').packageSelection;
  assert.equal(j601.selectionStatus,'待选型');assert.equal(j601.lcscCode,null);assert.equal(j601.supplierPackage,null);
  assert.equal(j601.targetPackage,'2×4 排针');assert.equal(j601.targetPitchMm,2.54);
  assert.equal(j601.expectedDesignValue,'IMU 2×4 排针（待选型）');assert.match(j601.recommendedFootprint,/2x4排针/);
  assert.equal(byRef.get('J601').footprint,j601.recommendedFootprint);assert.deepEqual(j601.evidence,[]);
  for(const ref of ['R630','R631','R632']){const p=byRef.get(ref).packageSelection;
   assert.equal(p.lcscCode,'C21189',ref);assert.equal(p.selectionStatus,'商品已核对',ref);assert.doesNotMatch(p.expectedDesignValue,/DNP/,ref);assert.notEqual(byRef.get(ref).assembly,'默认不装',ref);}
  for(const ref of ['R633','R634']){const p=byRef.get(ref).packageSelection;
   assert.equal(p.lcscCode,'C21189',ref);assert.equal(p.selectionStatus,'商品已核对',ref);assert.match(p.expectedDesignValue,/DNP/,ref);assert.equal(byRef.get(ref).assembly,'默认不装',ref);}
  for(const ref of ['D641','D642','D643','D644','D645','D646']){const p=byRef.get(ref).packageSelection;
   assert.equal(p.lcscCode,'C2286',ref);assert.equal(p.selectionStatus,'商品已核对',ref);assert.equal(p.expectedDesignValue,'红色 LED',ref);}
  for(const ref of ['R641','R642','R643','R644','R645','R646']){const p=byRef.get(ref).packageSelection;
   assert.equal(p.lcscCode,'C21190',ref);assert.equal(p.selectionStatus,'商品已核对',ref);assert.equal(p.expectedDesignValue,'1kΩ',ref);}
  for(const ref of ['SW705','U701','J605','J901'])assert.equal(byRef.get(ref).packageSelection.selectionStatus,'待选型');
  for(const ref of ['R611','R202','R212','R514','R602','R712'])assert.equal(byRef.get(ref).assembly,'默认不装');
  assert.equal(byRef.get('R735').value,'10k*');assert.equal(byRef.get('R736').value,'1k*');assert.equal(Object.keys(byRef.get('U701').pins).length,88);
  assert.ok(!byRef.has('P_AIS'));assert.ok(!byRef.has('U302'));
 });
 await check('All nine 47uF capacitors remain ceramic MLCCs with explicit DC-bias limits',()=>{
  const refs=['C901','C905','C906','C913','C914','C924','C925','C926','C927'];
  assert.deepEqual(physical.filter(c=>/^47[µu]F\b/.test(c.value)).map(c=>c.ref).sort(),refs.slice().sort());
  for(const ref of refs){const p=byRef.get(ref).packageSelection;
   assert.equal(p.capacitorTechnology,'陶瓷 MLCC',ref);assert.match(p.recommendedFootprint,/陶瓷MLCC/,ref);
   assert.match(p.conditions.join('；'),/直流偏压/,ref);assert.match(p.conditions.join('；'),/有效容量/,ref);
   if(ref==='C901'){
    assert.match(p.expectedDesignValue,/47µF.*63V/);assert.equal(p.selectionStatus,'待选型');assert.equal(p.lcscCode,null);assert.equal(p.supplierPackage,null);assert.match(p.recommendedFootprint,/封装待选/);
   }else{
    assert.equal(p.supplierPackage,'1210',ref);assert.equal(p.lcscCode,'C2932477',ref);assert.equal(p.selectionStatus,'条件候选',ref);assert.equal(p.supplierProperties.Capacitance,'47uF',ref);assert.equal(p.supplierProperties['Voltage Rating'],'16V',ref);
   }
  }
 });
 await check('Exactly 23 connectors target ZH 1.50mm and retain retired supplier selections as history only',()=>{
  const refs=['J901','J101','J301','J302','J201','J211','J401','J406','J501','J510','J511','J512','J513','J514','J407','J408','J701','J702','J602','J604','J606','J605','J603'];
  assert.equal(refs.length,23);assert.deepEqual(registry.components.filter(p=>p.targetPackage==='ZH 1.50 mm').map(p=>p.ref).sort(),refs.slice().sort());
  for(const ref of refs){const p=byRef.get(ref).packageSelection;
   assert.equal(p.targetPackage,'ZH 1.50 mm',ref);assert.equal(p.targetPitchMm,1.5,ref);assert.match(p.recommendedFootprint,/ZH 1\.50mm/,ref);
   assert.equal(p.selectionStatus,'待选型',ref);
   for(const field of ['manufacturer','mpn','lcscCode','supplierPackage'])assert.equal(p[field],null,ref+': '+field);
   assert.ok(p.supplierProperties==null,ref);assert.deepEqual(p.evidence,[],ref);
  }
  const previousCodes={J101:'C124379',J701:'C49257',J702:'C49257'};
  for(const [ref,code] of Object.entries(previousCodes)){const old=byRef.get(ref).packageSelection.previousSelection;
   assert.ok(old,ref);assert.equal(old.ref,ref);assert.equal(old.lcscCode,code,ref);assert.equal(old.supplierProperties.Pitch,'2.54mm',ref);supplier(old);
  }
 });
 await check('SOD-323 diodes remain mechanical targets and F901 retains the incompatible 0603 product ratings',()=>{
  const refs=['D901','D903','D904'];
  assert.deepEqual(registry.components.filter(p=>p.targetPackage==='SOD-323').map(p=>p.ref).sort(),refs);
  for(const ref of refs){const p=byRef.get(ref).packageSelection;
   assert.equal(p.selectionStatus,'待选型',ref);assert.match(p.recommendedFootprint,/SOD-323/,ref);
   for(const field of ['manufacturer','mpn','lcscCode','supplierPackage'])assert.equal(p[field],null,ref+': '+field);
   assert.ok(p.supplierProperties==null,ref);assert.ok(p.evidence.some(e=>e.kind==='机械图'&&e.file.startsWith('docs/source-register.html#')),ref);
   assert.match(p.conditions.join('；'),/型号.*电流.*待确认/,ref);assert.match(p.conditions.join('；'),/焊盘编号待/,ref);
  }
  const p=byRef.get('F901').packageSelection;
  assert.equal(p.lcscCode,'C46640955');assert.equal(p.mpn,'SMD0603-010-15');assert.equal(p.supplierPackage,'0603');assert.equal(p.targetPackage,'0603');assert.equal(p.selectionStatus,'不适用');
  assert.equal(p.supplierProperties['Voltage - Max'],'15V');assert.equal(p.supplierProperties['Hold Current'],'100mA');assert.equal(p.supplierProperties['Trip Current'],'300mA');assert.equal(p.supplierProperties['Current - Max'],'40A');assert.notEqual(p.supplierProperties['Hold Current'],p.supplierProperties['Current - Max']);
  assert.match(p.conditions.join('；'),/最大15V、保持100mA、动作300mA/);assert.match(p.conditions.join('；'),/不适用于当前3S\/4S\/6S/);assert.doesNotMatch(p.expectedDesignValue,/40A/);
 });
 await check('The retired ZH short-lead jumper accessories stay empty and outside the electrical BOM and TEL',()=>{
  const a=json('design/'+stem+'_附件.json'),csv=csvParse(read('design/'+stem+'_附件.csv'));
  assert.deepEqual(registry.accessories,[]);assert.deepEqual(a.accessories,[]);assert.deepEqual(selection.accessories,[]);
  assert.equal(csv.length,1);assert.equal(csv[0].length,10);
  assert.ok(!read('design/无人船_整板_RevF.tel').includes('JP60'));
  assert.ok(!physical.some(c=>/^JP60[123]$/.test(c.ref)));
 });
 await check('Selection page searches words and whitespace, filters statuses, clears and links to existing evidence',()=>{
  const s=setup(stem+'.html'),d=s.d,rows=[...d.querySelectorAll('#components tbody tr')],visible=()=>rows.filter(r=>!r.hidden).map(r=>r.id);
  assert.equal(rows.length,236);assert.equal(new Set(rows.map(r=>r.id)).size,236);assert.equal(visible().length,236);
  const search=d.getElementById('search'),status=d.getElementById('status-filter');
  search.value='  u803\tC2653307  ';search.dispatchEvent(new s.w.Event('input'));assert.deepEqual(visible(),['U803']);
  search.value='c45783 0805';search.dispatchEvent(new s.w.Event('input'));assert.deepEqual(visible().sort(),['C703','C911']);
  status.value='商品已核对';status.dispatchEvent(new s.w.Event('change'));assert.deepEqual(visible(),[]);
  d.getElementById('clear-filter').click();assert.equal(search.value,'');assert.equal(status.value,'');assert.equal(visible().length,236);
  status.value='待选型';status.dispatchEvent(new s.w.Event('change'));assert.equal(visible().length,41);assert.match(d.getElementById('result-count').textContent,/41 \/ 236/);
  for(const a of d.querySelectorAll('a[href]')){const href=a.getAttribute('href');if(/^(https?:|#)/.test(href))continue;assert.ok(fs.existsSync(path.resolve(design,decodeURIComponent(href.split('#')[0]))),href);}
  assert.deepEqual(s.errors,[]);
 });
 await check('F4 subset retains selection identity and downloads the expanded 14-column BOM',async()=>{
  const s=setup('无人船_STM32F4_原理图.html'),data=JSON.parse(s.d.getElementById('schematic-data').textContent),parts=data.components.filter(c=>c.kind==='physical');
  for(const c of parts){assert.deepEqual(c.packageSelection,byRef.get(c.ref).packageSelection);assert.equal(c.footprint,byRef.get(c.ref).footprint);assert.equal(c.assembly,byRef.get(c.ref).assembly);}
  s.d.getElementById('bom').click();const f=s.downloads.at(-1);assert.equal(f.name,'STM32F4_RevF_BOM.csv');assert.equal(f.blob.type,'text/csv;charset=utf-8');
  const text=await new Promise((resolve,reject)=>{const r=new s.w.FileReader();r.onload=()=>resolve(r.result);r.onerror=reject;r.readAsText(f.blob);});
  const rows=csvParse(text);assert.deepEqual(rows,[data.bom.columns,...data.bom.rows]);assert.equal(rows[0].length,14);assert.equal(rows.length,parts.length+1);assert.equal(new Set(rows.slice(1).map(r=>r[1])).size,parts.length);assert.deepEqual(s.errors,[]);
 });
 const report={generatedAt:new Date().toISOString(),method:'Historical supplier-field consistency and omitted-source register; original supplier pages/mechanical PDFs are NOT reverified; authorized value changes and the authorized IMU/LED rework (REWORK references excluded, new nets enumerated) with normalized baseline pin/network/assembly/switch and TEL $NETS connectivity equality; generated BOM and jsdom UI checks. Not EDA binding, SPICE, procurement approval or physical validation.',summary:selection.summary,passed:results.filter(r=>r.passed).length,failed:results.filter(r=>!r.passed).length,results};
 fs.mkdirSync(path.join(root,'reports'),{recursive:true});fs.writeFileSync(path.join(root,'reports/package-selection-check.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report,null,2));if(report.failed)process.exitCode=1;
}
main().catch(e=>{console.error(e.stack);process.exitCode=1;}).finally(()=>opened.forEach(dom=>dom.window.close()));
