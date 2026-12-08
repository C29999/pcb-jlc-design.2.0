'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const sourceName='无人船_整板_原理图连接表.json';
const netlistName='无人船_整板_RevF.tel';
const mappingName='无人船_整板_RevF_网表映射.json';

function identifier(value,label){
 if(!/^[A-Za-z0-9_+\-]+$/.test(String(value)))throw Error('Unsupported Telesis '+label+': '+value);
 return String(value);
}
function quoted(value){
 value=String(value);
 // Do not invent quoting/escaping for an importer we have not exercised.
 if(/['\r\n\0]/.test(value))throw Error('Unsupported quote/control character in Telesis field: '+value);
 return "'"+value+"'";
}
function wrappedNet(name,nodes){
 let line=quoted(name)+' ;',lines=[];
 for(const node of nodes){
  if(line.length+node.length+1>100){lines.push(line+' ,');line='        '+node;}
  else line+=' '+node;
 }
 lines.push(line);return lines.join('\r\n');
}

module.exports=function(board,directory){
 const physical=board.components.filter(c=>c.kind==='physical');
 const seen=new Set(),nets=new Map(),noConnect=[],parts=[];
 for(const c of physical){
  const ref=identifier(c.ref,'reference');
  if(seen.has(ref))throw Error('Duplicate Telesis reference '+ref);seen.add(ref);
  // Descriptions like "0603候选" are not verified EDA library names. Keep
  // unmistakable placeholders until actual libraries/pad mappings are frozen.
  const footprint='PENDING_'+ref,device='DEVICE_'+ref;
  parts.push({ref,footprint,device,value:c.value,sourceFootprint:c.footprint,assembly:c.assembly,packageSelection:c.packageSelection,
   pins:Object.fromEntries(Object.entries(c.pins).map(([pin,p])=>[pin,{name:p.name,net:p.net}])),
   ...(c.polarity?{polarity:c.polarity}:{}),
   ...(c.switchStates?{switchStates:c.switchStates,defaultState:c.defaultState}:{})});
  for(const [p,definition] of Object.entries(c.pins)){
   const pin=identifier(p,'pin');
   if(definition.net===null){noConnect.push({ref,pin,name:definition.name});continue;}
   identifier(definition.net,'network');
   if(!nets.has(definition.net))nets.set(definition.net,[]);
   nets.get(definition.net).push(ref+'.'+pin);
  }
 }
 const lines=['$PACKAGES',...parts.map(p=>`${p.footprint} ! ${p.device} ! ${quoted(p.value)} ; ${p.ref}`),
  '$NETS',...[...nets].map(([name,nodes])=>wrappedNet(name,nodes)),'$SCHEDULE','$END',''];
 const text=lines.join('\r\n');
 const mapping={schemaVersion:1,format:'Allegro / Telesis .tel',revision:board.revision,
  source:sourceName,sourceSHA256:crypto.createHash('sha256').update(fs.readFileSync(path.join(directory,sourceName))).digest('hex'),
  netlist:netlistName,netlistSHA256:crypto.createHash('sha256').update(text).digest('hex'),
  status:'评审网表；封装库、器件库及逻辑触点到焊盘映射未冻结；未在嘉立创EDA实测导入',
  counts:{components:parts.length,nets:nets.size,endpoints:[...nets.values()].reduce((n,v)=>n+v.length,0)},
  excludedVirtualPorts:board.components.filter(c=>c.kind!=='physical').map(c=>c.ref),
  dnpComponents:physical.filter(c=>c.assembly==='默认不装').map(c=>c.ref),noConnect,
  warnings:[
   'PENDING_<位号> / DEVICE_<位号> 是占位库名，不是嘉立创现有库对象；导入PCB前必须建立并核对真实封装/器件映射。',
   'A/K、EP、CD1/CD2、SW705 A_COM等按来源保留，不猜成数字焊盘；实际焊盘编号按选定封装映射。',
   'DNP器件仍保留在网表中；其两端不被合并，不表示默认安装或导通。装配状态以本映射文件为准。',
   'NC引脚不分配网络；未建立虚假的NC公共网。虚拟跨区端口不是PCB元件，已经排除。',
   'SW705导出的是触点引线网络；RUN/SERVICE触点闭合关系见components.switchStates，不在静态网表中短接。',
   '相机逻辑端口被排除不等于已生成实体FFC；相机、SD和实物烧录边界继续适用。'
  ],components:parts};
 fs.writeFileSync(path.join(directory,netlistName),text,'utf8');
 fs.writeFileSync(path.join(directory,mappingName),JSON.stringify(mapping,null,2),'utf8');
 return mapping.counts;
};

if(require.main===module){
 const directory=path.resolve(__dirname,'../design');
 const board=JSON.parse(fs.readFileSync(path.join(directory,sourceName),'utf8'));
 console.log(JSON.stringify({file:netlistName,...module.exports(board,directory)}));
}
