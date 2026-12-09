const target = __CLI__.target;
const pins = await eda.sch_SourcePin.getGeometry({...target,primitiveId:__CLI__.args.primitiveId});
if (!pins.ok || pins.value.length !== 2) return {ok:false,stage:'pins',pins};
for (const [number,x] of [['1',480],['2',520]]) {
  const pin = pins.value.find(p=>p.pinNumber===number);
  if (!pin || pin.x!==x || pin.y!==500) throw new Error('Resistor geometry changed; no wires written');
}
const consistentBefore = await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:20000});
if(!consistentBefore.ok) return {ok:false,stage:'before',consistentBefore};
const before = JSON.parse(await eda.sch_Netlist.getNetlist('JLCEDA'));
const resistor = Object.values(before.components).find(c=>c.props.Designator==='R1');
if (!resistor || Object.values(resistor.pinInfoMap).some(p=>p.net)) throw new Error('Expected unwired R1; refusing duplicate wires');
const writes=[];
for (const [line,net] of [[[480,500,440,500],'CLI_A'],[[520,500,560,500],'CLI_B']]) {
  const result=await eda.sch_SourcePrimitiveWire.add({...target,line,net});
  writes.push(result);
  if (!result.ok) return {ok:false,stage:'wire',writes};
}
const persisted=await eda.sch_SourceDocument.waitForPersistReady({projectId:target.projectId,timeoutMs:30000});
const consistent=await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:20000});
if (!persisted.ok || !consistent.ok) return {ok:false,stage:'wait',writes,persisted,consistent};
const netlist=JSON.parse(await eda.sch_Netlist.getNetlist('JLCEDA'));
const after=Object.values(netlist.components).find(c=>c.props.Designator==='R1');
let saved=null, saveError=null;
try {saved=await eda.sch_Document.save()} catch(e) {saveError=e.message}
return {ok:after?.pinInfoMap['1'].net==='CLI_A' && after?.pinInfoMap['2'].net==='CLI_B',
  writes,persisted,consistent,saved,saveError,netlist,rules:await eda.sch_Drc.check(true,false,true),scope:'CLI smoke, not an electrically complete circuit'};
