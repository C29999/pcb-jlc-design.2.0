'use strict';

// DC resistor-network checks using the values actually exported with the schematic.
// This is not a SPICE transient simulation or a whole-board voltage rating.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
function evaluateBatteryMargin(source){
 const byRef=new Map(source.components.map(c=>[c.ref,c]));
 const component=ref=>{assert.ok(byRef.has(ref),'Missing '+ref);return byRef.get(ref);};
 const pair=(ref,a,b)=>{const c=component(ref);assert.equal(c.pins[1].net,a,ref);assert.equal(c.pins[2].net,b,ref);};
 for(const [ref,a,b] of [['R301','BAT_SENSE_PROTECTED','BAT_DIV_HI'],['R307','BAT_DIV_HI','BAT_DIV'],['R302','BAT_DIV','GND'],['R303','BAT_SW','BAT_ADC_LINK'],['R304','BAT_ADC_LINK','BAT_ADC'],['R305','BAT_ADC','GND']])pair(ref,a,b);
 assert.equal(component('R304').value,'0Ω');assert.doesNotMatch(component('R304').assembly,/不装|DNP/);
 assert.equal(component('U301').value,'TMUX1511PWR');assert.equal(component('U303').value,'TLV809EA29DBZR');
 const refs=['R301','R307','R302','R303','R305'];
 const resistors=refs.map(ref=>{
  const c=component(ref),match=/^(\d+(?:\.\d+)?)([kM]?)\s*(?:Ω)?\s*\/\s*(\d+(?:\.\d+)?)%$/.exec(c.value);
  assert.ok(match,ref+' must specify resistance and tolerance');assert.doesNotMatch(c.assembly,/不装|DNP/);
  const ohms=Number(match[1])*({k:1e3,M:1e6}[match[2]]||1),tolerance=Number(match[3])/100;
  assert.ok(ohms>0&&tolerance>0&&tolerance<=.001,ref+' requires <=0.1% tolerance');
  return {ref,ohms,tolerance};
 });
 const inputV=42,adcReferenceV=3.3,offLimitV=3.6;
 // Local TI TMUX1511 SCDS390B p6: Ron <=4.5 ohm under the specified test conditions;
 // powered-off leakage +/-2uA over temperature with VDD=0, VS=0..3.6V, VD=0.
 const ronMaxOhms=4.5,offLeakageA=2e-6;
 const supervisorMinV=2.93*(1-.02); // TLV803E/TLV809E SLVSES2J p8, full-temperature threshold.
 function dc(v,r,ron=0,leakage=0){
  const [a,b,c,d,e]=r,upper=a+b,branch=d+ron+e,lower=1/(1/c+1/branch);
  const divOn=v*lower/(upper+lower),adc=divOn*e/branch;
  const divOff=v*c/(upper+c)+leakage/(1/upper+1/c);
  return {adc,divOn,divOff,upperCurrent:(v-divOn)/upper};
 }
 const values=resistors.map(r=>r.ohms),gain=1/dc(1,values).adc;
 const cornerResults=[];
 for(let mask=0;mask<2**resistors.length;mask++){
  const r=resistors.map((p,i)=>p.ohms*(1+((mask>>i&1)?1:-1)*p.tolerance));
  for(const ron of [0,ronMaxOhms])for(const leakage of [-offLeakageA,offLeakageA]){
   const x=dc(inputV,r,ron,leakage);
   cornerResults.push({...x,upperDropMax:Math.max(r[0],r[1])*x.upperCurrent,upperPowerMax:Math.max(r[0],r[1])*x.upperCurrent**2});
  }
 }
 const min=k=>Math.min(...cornerResults.map(c=>c[k])),max=k=>Math.max(...cornerResults.map(c=>c[k]));
 const report={revision:source.revision,method:'Static DC calculation, not SPICE or bench verification',inputNet:'BAT_SENSE_PROTECTED',inputV,resistors,gain,assumptions:{adcReferenceV,ronMaxOhms,offLeakageA,offLimitV,supervisorMinV},nominal:[12.6,16.8,24,25.2,30,36,42].map(v=>({inputV:v,...dc(v,values)})),corners:{count:cornerResults.length,adcMinV:min('adc'),adcMaxV:max('adc'),divOffMinV:min('divOff'),divOffMaxV:max('divOff'),upperDropMaxV:max('upperDropMax'),upperPowerMaxW:max('upperPowerMax')},exclusions:['ADC acquisition/accuracy and input leakage','on-state switch leakage and temperature drift of resistors','startup/shutdown/transient injection','TVS clamping and whole-board voltage rating']};
 assert.ok(max('adc')<adcReferenceV,'42V ADC exceeds reference');
 assert.ok(max('adc')<supervisorMinV,'42V ADC lacks static margin at the lowest supervisor trip point');
 assert.ok(max('divOff')<offLimitV,'42V powered-off input exceeds TMUX limit');
 assert.ok(max('upperDropMax')<50,'Upper resistor exceeds candidate 50V rating');
 assert.ok(max('upperPowerMax')<.1,'Upper resistor exceeds candidate 0.1W rating');
 return report;
}
module.exports={evaluateBatteryMargin};
if(require.main===module){
 const root=path.resolve(__dirname,'..');
 const report=evaluateBatteryMargin(JSON.parse(fs.readFileSync(path.join(root,'design/无人船_整板_原理图连接表.json'),'utf8')));
 fs.mkdirSync(path.join(root,'reports'),{recursive:true});
 fs.writeFileSync(path.join(root,'reports/battery-margin.json'),JSON.stringify(report,null,2)+'\n');
 console.log(`Battery DC checks passed: gain=${report.gain.toFixed(4)}, 42V ADC max=${report.corners.adcMaxV.toFixed(6)}V, powered-off BAT_DIV max=${report.corners.divOffMaxV.toFixed(6)}V (${report.corners.count} corners).`);
}
