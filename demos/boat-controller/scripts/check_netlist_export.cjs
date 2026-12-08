'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const root=path.resolve(__dirname,'..'),design=path.join(root,'design');
const read=n=>fs.readFileSync(path.join(design,n),'utf8');
const raw=read('无人船_整板_原理图连接表.json'),board=JSON.parse(raw);
const tel=read('无人船_整板_RevF.tel'),mapping=JSON.parse(read('无人船_整板_RevF_网表映射.json'));
const components=board.components.filter(c=>c.kind==='physical'),parsedParts=new Map(),parsedNets=new Map(),boundNodes=new Set();
// Parse the serialized file independently from the exporter, including wrapped
// comma continuations. Compare every node with the physical source components.
const logicalLines=tel.replace(/,\r?\n[ \t]+/g,' ').split(/\r?\n/);let section='';
for(const line of logicalLines){
 if(!line)continue;
 if(line.startsWith('$')){assert.ok(['$PACKAGES','$NETS','$SCHEDULE','$END'].includes(line));section=line;continue;}
 if(section==='$PACKAGES'){
  const m=/^(\S+) ! (\S+) ! '([^']*)' ; (\S+)$/.exec(line);assert.ok(m,'Invalid package line: '+line);
  assert.ok(!parsedParts.has(m[4]),'Duplicate part '+m[4]);parsedParts.set(m[4],{footprint:m[1],device:m[2],value:m[3]});
 }else if(section==='$NETS'){
  const m=/^'([^']+)' ;\s+(.+)$/.exec(line);assert.ok(m,'Invalid network line: '+line);
  assert.ok(!parsedNets.has(m[1]),'Duplicate network '+m[1]);const nodes=m[2].trim().split(/\s+/);
  for(const node of nodes){assert.ok(!boundNodes.has(node),'Pin in multiple networks: '+node);boundNodes.add(node);}
  parsedNets.set(m[1],nodes.sort());
 }else assert.fail('Unexpected content after network section');
}
assert.equal(section,'$END');assert.equal(logicalLines[0],'$PACKAGES');assert.equal(parsedParts.size,components.length);
const expectedNets=new Map(),expectedNC=[];
for(const c of components){
 assert.deepEqual(parsedParts.get(c.ref),{footprint:'PENDING_'+c.ref,device:'DEVICE_'+c.ref,value:c.value});
 for(const [pin,p] of Object.entries(c.pins)){
  if(p.net===null){expectedNC.push({ref:c.ref,pin,name:p.name});assert.ok(!boundNodes.has(c.ref+'.'+pin));continue;}
  if(!expectedNets.has(p.net))expectedNets.set(p.net,[]);expectedNets.get(p.net).push(c.ref+'.'+pin);
 }
}
assert.equal(parsedNets.size,expectedNets.size);
for(const [net,nodes] of expectedNets)assert.deepEqual(parsedNets.get(net),nodes.sort(),'Node mismatch: '+net);
for(const c of board.components.filter(c=>c.kind!=='physical')){
 assert.ok(!parsedParts.has(c.ref));assert.ok(![...boundNodes].some(n=>n.startsWith(c.ref+'.')));
}
assert.deepEqual(mapping.noConnect,expectedNC);
assert.deepEqual(mapping.components.map(c=>c.ref),components.map(c=>c.ref));
assert.deepEqual(mapping.dnpComponents,components.filter(c=>c.assembly==='默认不装').map(c=>c.ref));
assert.equal(mapping.sourceSHA256,crypto.createHash('sha256').update(raw).digest('hex'));
assert.equal(mapping.netlistSHA256,crypto.createHash('sha256').update(tel).digest('hex'));
assert.deepEqual(mapping.components.find(c=>c.ref==='SW705').switchStates,components.find(c=>c.ref==='SW705').switchStates);
for(const [net,node] of [['C5_UART_RX','U701.4'],['C5_UART_TX','U701.5'],['C5_BOOT','U701.6'],['C5_STRAP27','U701.7'],['C5_EN','U701.82']])assert.ok(parsedNets.get(net).includes(node));
for(const ref of ['R855','R856','R857','R858']){
 const c=components.find(c=>c.ref===ref);assert.notEqual(c.pins[1].net,c.pins[2].net);
 assert.ok(parsedNets.get(c.pins[1].net).includes(ref+'.1'));assert.ok(parsedNets.get(c.pins[2].net).includes(ref+'.2'));
}
const result={method:'Independent TEL parse and full physical-node/source equality; no EDA importer or footprint validation',
 components:parsedParts.size,nets:parsedNets.size,endpoints:boundNodes.size,dnpComponents:mapping.dnpComponents.length,
 excludedVirtualPorts:mapping.excludedVirtualPorts.length,noConnectPins:expectedNC.length,passed:true};
assert.deepEqual(mapping.counts,{components:result.components,nets:result.nets,endpoints:result.endpoints});
fs.mkdirSync(path.join(root,'reports'),{recursive:true});fs.writeFileSync(path.join(root,'reports/telesis-netlist-check.json'),JSON.stringify(result,null,2));console.log(JSON.stringify(result,null,2));
