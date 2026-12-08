'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..');
const read=f=>JSON.parse(fs.readFileSync(path.join(root,f),'utf8'));
const board=read('design/无人船_整板_原理图连接表.json');
const pins=read('design/ESP32P4C5引脚配置数据.json');
const profile=read('scripts/data/p4c5-hardware-profile.json');
const byRef=new Map(board.components.map(c=>[c.ref,c])),net=(r,p)=>byRef.get(r).pins[p].net;
const checks=[];
function check(name,fn){try{fn();checks.push({name,passed:true});}catch(e){checks.push({name,passed:false,error:e.message});}}
// Switch contacts are state-dependent, never unconditional netlist shorts.
// Build only the maintenance conducting paths, excluding all pull-up resistors.
function connected(mode,pressed,start,end){
 const edges=[];const add=(a,b)=>{if(a&&b)edges.push([a,b]);};
 const sw=byRef.get('SW705');
 for(const [a,b] of sw.switchStates[mode])add(net('SW705',a),net('SW705',b));
 if(pressed)add(net('SW703',1),net('SW703',2));
 add(net('R736',1),net('R736',2));
 const seen=new Set([start]),todo=[start];
 for(const a of todo)for(const [x,y] of edges){const b=x===a?y:y===a?x:null;if(b&&!seen.has(b)){seen.add(b);todo.push(b);}}
 return seen.has(end);
}
check('Both headers are physical 3-pin, ground plus crossed RX/TX, without adapter power',()=>{
 for(const r of ['J701','J702']){assert.equal(byRef.get(r).kind,'physical');assert.equal(Object.keys(byRef.get(r).pins).length,3);assert.equal(net(r,1),'GND');assert.ok(!Object.values(byRef.get(r).pins).some(p=>/\+|VBUS/.test(p.net)));}
 assert.equal(net('J701',2),net('U701',65));assert.equal(net('J701',3),net('U701',64));
 assert.equal(net('J702',2),net('R731',1));assert.equal(net('R731',2),net('U701',4));
 assert.equal(net('J702',3),net('R732',2));assert.equal(net('R732',1),net('U701',5));
 assert.notEqual(net('J701',2),net('J702',2));assert.notEqual(net('J701',3),net('J702',3));
});
check('C5 boot is GPIO28; GPIO27 remains independently pulled high; C6 GPIO25 route absent',()=>{
 assert.equal(net('U701',6),'C5_BOOT');assert.equal(net('SW704',1),'C5_BOOT');assert.equal(net('SW704',2),'GND');
 assert.equal(net('R733',1),'+3V3');assert.equal(net('R733',2),'C5_BOOT');
 assert.equal(net('U701',7),'C5_STRAP27');assert.equal(net('R734',1),'+3V3');assert.equal(net('R734',2),'C5_STRAP27');
 assert.equal(net('U701',9),null);assert.notEqual(net('U701',6),net('U701',7));
});
check('Shared pad82 remains GPIO54/C5 EN and RUN preserves firmware reset ownership',()=>{
 assert.equal(net('U701',82),'C5_EN');assert.equal(net('SW705','B_COM'),'C5_EN');
 assert.equal(byRef.get('SW705').defaultState,'RUN');assert.equal(net('SW705','A_RUN'),null);assert.equal(net('SW705','B_RUN'),null);
 for(const pressed of [false,true]){assert.equal(connected('RUN',pressed,'C5_EN','GND'),false);assert.equal(connected('RUN',pressed,'P4_EN','GND'),false);}
});
check('Stable SERVICE holds P4 reset, but C5 reset is still independently controlled by its button',()=>{
 assert.equal(net('SW705','A_COM'),'P4_EN');
 for(const pressed of [false,true])assert.equal(connected('SERVICE',pressed,'P4_EN','GND'),true);
 assert.equal(connected('SERVICE',false,'C5_EN','GND'),false);assert.equal(connected('SERVICE',true,'C5_EN','GND'),true);
 assert.match(byRef.get('R736').value,/1k/);assert.match(byRef.get('SW705').note,/触点时差|时差/);
});
check('No external programmer reset/DTR/RTS is wired into an active target',()=>{
 for(const r of ['J701','J702'])for(const p of Object.values(byRef.get(r).pins))assert.doesNotMatch(p.net,/EN|RST|DTR|RTS|BOOT/);
 assert.equal(net('SW701',1),'P4_EN');assert.equal(net('SW702',1),'P4_BOOT');assert.equal(net('U701',63),'P4_STRAP36');
});
check('SD remains separate from internal ESP-Hosted SDIO and USB camera remains separate from download',()=>{
 assert.deepEqual([profile.sd.d0,profile.sd.d1,profile.sd.d2,profile.sd.d3,profile.sd.clk,profile.sd.cmd],[39,40,41,42,43,44]);
 assert.deepEqual([profile.hosted.p4.clk,profile.hosted.p4.cmd,profile.hosted.p4.d0,profile.hosted.p4.d1,profile.hosted.p4.d2,profile.hosted.p4.d3],[18,19,14,15,16,17]);
 assert.ok(!pins.routes.some(r=>[6,14,15,16,17,18,19,54].includes(Number(r.gpio.replace('GPIO','')))));
 assert.notEqual(net('U701',48),net('U701',50));assert.notEqual(net('U701',49),net('U701',51));
});
check('CSI control links stay DNP with distinct 3.3V and camera-side networks, never claim level conversion',()=>{
 for(const r of profile.camera.controlIsolation){const c=byRef.get(r);assert.match(c.value,/DNP/);assert.equal(c.assembly,'默认不装');assert.notEqual(net(r,1),net(r,2));assert.deepEqual(board.nets[net(r,2)].map(e=>e.ref),[r]);}
 assert.ok(!byRef.has('P_CSI'));assert.ok(!byRef.has('P_DVP'));assert.equal(net('U701',66),null);
});
check('Standalone profile and both generated datasets match; C5 merged image is specifically 0x0',()=>{
 assert.deepEqual(board.hardwareProfile,profile);assert.deepEqual(pins.hardwareProfile,profile);
 assert.equal(profile.hosted.vendorFirmware.target,'esp32c5');assert.equal(profile.hosted.vendorFirmware.address,'0x0');
});
const result={method:'Generated connectivity and steady-state switch-path regression; not silicon, transition timing, EDA or physical flashing validation',passed:checks.filter(c=>c.passed).length,failed:checks.filter(c=>!c.passed).length,checks};
fs.mkdirSync(path.join(root,'reports'),{recursive:true});fs.writeFileSync(path.join(root,'reports/p4c5-download-check.json'),JSON.stringify(result,null,2));console.log(JSON.stringify(result,null,2));if(result.failed)process.exitCode=1;
