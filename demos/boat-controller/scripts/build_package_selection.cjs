'use strict';
const fs=require('node:fs'),path=require('node:path');
const registry=require('./data/revf-package-selection.json');
const stem='RevF_封装与嘉立创选型';
const E=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const columns=['功能区域','位号','型号/数值','封装','装配状态','备注','制造商','制造商型号 MPN','嘉立创/LCSC C编号','商城封装','选型状态','EDA绑定状态','适用条件/缺失资料','证据'];
const evidenceText=p=>p.evidence.map(e=>[e.kind,e.url,e.file,e.snapshot].filter(Boolean).join(' ')).join('；');
function validateRegistry(r=registry){
 const seen=new Set();
 for(const p of r.components){
  if(seen.has(p.ref))throw Error('Duplicate package reference '+p.ref);seen.add(p.ref);
  if(!Object.hasOwn(r.statusDefinitions,p.selectionStatus))throw Error('Unknown selection status '+p.ref);
  if(!p.expectedDesignValue||!p.recommendedFootprint||!p.edaBindingStatus||!Array.isArray(p.conditions)||!Array.isArray(p.evidence))throw Error('Incomplete package selection '+p.ref);
  if(p.lcscCode&&(!/^C\d+$/.test(p.lcscCode)||!p.mpn||!p.manufacturer||!p.supplierPackage||!p.evidence.length))throw Error('Incomplete supplier identity '+p.ref);
  if((['商品已核对','条件候选'].includes(p.selectionStatus)||(p.ref==='F901'&&p.lcscCode==='C46640955'&&p.selectionStatus==='不适用'))!==Boolean(p.lcscCode))throw Error('Selection status/code mismatch '+p.ref);
 }
 return new Map(r.components.map(p=>[p.ref,p]));
}
function apply(components,{subset=false}={}){
 const selections=validateRegistry(),physical=components.filter(c=>c.kind==='physical'),refs=new Set();
 for(const c of physical){
  if(refs.has(c.ref))throw Error('Duplicate design reference '+c.ref);refs.add(c.ref);
  const p=selections.get(c.ref);
  if(!p)throw Error('Missing package selection '+c.ref);
  if(c.value!==p.expectedDesignValue)throw Error('Design value changed; review package selection '+c.ref+': '+c.value);
  c.footprint=p.recommendedFootprint;
  c.packageSelection=structuredClone(p);
 }
 if(!subset)for(const ref of selections.keys())if(!refs.has(ref))throw Error('Stale package selection '+ref);
}
function bom(components,defaultDomain=''){
 return {columns:[...columns],rows:components.filter(c=>c.kind==='physical').map(c=>{
  const p=c.packageSelection;if(!p)throw Error('Missing applied package selection '+c.ref);
  return [c.domain||defaultDomain,c.ref,c.value,c.footprint,c.assembly,c.note,p.manufacturer||'',p.mpn||'',p.lcscCode||'',p.supplierPackage||'',p.selectionStatus,p.edaBindingStatus,p.conditions.join('；'),evidenceText(p)];
 })};
}
function csv(rows){return '\uFEFF'+rows.map(row=>row.map(v=>'"'+String(v??'').replace(/"/g,'""')+'"').join(',')).join('\r\n');}
function statistics(components){
 const byStatus=Object.fromEntries(Object.keys(registry.statusDefinitions).map(s=>[s,0]));
 components.forEach(p=>byStatus[p.selectionStatus]++);
 return {physical:components.length,withCode:components.filter(p=>p.lcscCode).length,uniqueCodes:new Set(components.map(p=>p.lcscCode).filter(Boolean)).size,byStatus};
}
function evidenceLinks(p){return p.evidence.map(e=>`<div class="evidence">${E(e.kind)} ${e.url?`<a href="${E(e.url)}" target="_blank" rel="noopener">${e.kind==='机械图'?'机械图':'商品页'}</a>`:''} ${e.file?`<a href="../${E(e.file)}">${/\.pdf$/i.test(e.file)?'机械图 PDF':'证据 JSON'}</a>`:''} ${e.snapshot?`<a href="../${E(e.snapshot)}">保存的网页</a>`:''}<small>${E(e.scope)}</small></div>`).join('')||'资料待补';}
function writeArtifacts(board,directory){
 const components=board.components.filter(c=>c.kind==='physical').map(c=>({...c.packageSelection,domain:c.domain,value:c.value,assembly:c.assembly}));
 const summary=statistics(components);
 const selected={schemaVersion:registry.schemaVersion,revision:registry.revision,statusDefinitions:registry.statusDefinitions,boundaries:registry.boundaries,summary,components,accessories:registry.accessories};
 fs.writeFileSync(path.join(directory,stem+'.json'),JSON.stringify(selected,null,2));
 fs.writeFileSync(path.join(directory,stem+'_BOM.csv'),csv([board.bom.columns,...board.bom.rows]));
 fs.writeFileSync(path.join(directory,stem+'_附件.json'),JSON.stringify({revision:registry.revision,boundary:'附件不占电气位号，不进入TEL；数量随使用模式配置。',accessories:registry.accessories},null,2));
 fs.writeFileSync(path.join(directory,stem+'_附件.csv'),csv([['附件','对应位号','数量范围/板','制造商','MPN','C编号','封装','选型状态','条件','证据'],...registry.accessories.map(p=>[p.name,p.forReferences.join('/'),p.quantityRange.join('–'),p.manufacturer,p.mpn,p.lcscCode,p.supplierPackage,p.selectionStatus,p.conditions.join('；'),evidenceText(p)])]));
 const rows=components.map(p=>`<tr id="${E(p.ref)}" data-status="${E(p.selectionStatus)}" data-search="${E([p.ref,p.domain,p.value,p.manufacturer,p.mpn,p.lcscCode,p.recommendedFootprint,p.assembly,p.conditions.join(' ')].join(' ').toLowerCase())}"><th scope="row">${E(p.ref)}<small>${E(p.domain)}</small></th><td>${E(p.value)}<small class="assembly">${E(p.assembly)}</small></td><td>${E(p.recommendedFootprint)}<small>商城：${E(p.supplierPackage||'待定')}</small></td><td><strong class="code">${E(p.lcscCode||'—')}</strong><div class="mpn">${E(p.mpn||'尚无型号')}</div><small>${E(p.manufacturer)}</small></td><td><span class="badge">${E(p.selectionStatus)}</span><small>${E(p.edaBindingStatus)}</small></td><td><ul>${p.conditions.map(s=>`<li>${E(s)}</li>`).join('')}</ul><details><summary>查看依据</summary>${evidenceLinks(p)}</details></td></tr>`).join('\n');
 const html=`<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>RevF 封装与嘉立创选型</title><style>
 *{box-sizing:border-box}body{margin:0;background:#f5f7fa;color:#213247;font:15px/1.6 system-ui,"Microsoft YaHei",sans-serif}main{max-width:1600px;margin:auto;padding:32px 24px}h1{font-size:30px;margin:8px 0}h2{font-size:21px}p{margin:8px 0}a{color:#12689b;text-underline-offset:3px}nav{display:flex;flex-wrap:wrap;gap:12px 22px}.lead{color:#52687b}.counts{display:flex;flex-wrap:wrap;gap:14px;margin:24px 0}.card{background:white;border:1px solid #dbe3eb;border-radius:10px;padding:14px 22px;min-width:160px}.card b{display:block;font-size:28px}.notice{background:#fff5d8;border-left:4px solid #c79b33;padding:14px 18px}.toolbar{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin:24px 0 12px}input,select,button{font:inherit;padding:8px 12px;border:1px solid #a8bac9;border-radius:6px;background:white}input{min-width:260px}button{cursor:pointer}.table-wrap{overflow:auto;border:1px solid #dbe3eb;border-radius:8px;background:white}table{border-collapse:collapse;width:100%;min-width:1100px}th,td{padding:14px 12px;border-bottom:1px solid #e1e8ef;text-align:left;vertical-align:top}thead{background:#e8eef5}thead th{white-space:nowrap}tbody th{white-space:nowrap}td:nth-child(2){width:17%}td:nth-child(3){width:16%}td:last-child{width:32%}small{display:block;color:#627386;font-size:12px;margin-top:5px}.code{font-size:18px;color:#075d89}.mpn{overflow-wrap:anywhere}.badge{display:inline-block;background:#eaf0f8;padding:2px 7px;border-radius:4px;white-space:nowrap}.assembly{font-weight:600}ul{margin:0;padding-left:18px}details{margin-top:8px}summary{cursor:pointer;color:#12689b}.evidence{margin:8px 0}tr:target{background:#fff5d8}tr[hidden]{display:none}.definitions{margin:20px 0}.definitions p{font-size:14px}footer{margin-top:24px;color:#627386}@media print{.toolbar,nav{display:none}.table-wrap{overflow:visible}main{padding:0}table{min-width:0;font-size:10px}th,td{padding:6px}.code{font-size:12px}tr{break-inside:avoid}details{display:none}}
 </style></head><body><main><nav><a href="原理图设计.html">返回整板原理图</a><a href="PCB设计.html">03 PCB设计</a><a href="${stem}_BOM.csv" download>下载逐位号 BOM</a><a href="${stem}.json">选型数据 JSON</a><a href="${stem}_附件.csv" download>下载附件表</a><a href="../scripts/data/revf-package-selection.json">选型源文件</a></nav><h1>RevF 封装与嘉立创选型</h1><p class="lead">${E(registry.revision)} · 按位号追溯制造商型号、C编号、封装与适用条件</p><div class="counts"><div class="card"><b>${summary.withCode} / ${summary.physical}</b>有 C 编号的位号</div><div class="card"><b>${summary.uniqueCodes}</b>器件 C 编号种类</div>${Object.entries(summary.byStatus).map(([s,n])=>`<div class="card"><b>${n}</b>${E(s)}</div>`).join('')}</div><div class="notice">${registry.boundaries.map(s=>`<p>${E(s)}</p>`).join('')}<p>J701/J702 板端：1 GND / 2 RX / 3 TX，无电源针；下载器须为3.3V TTL，TX接板端RX，RX接板端TX。</p></div><div class="definitions">${Object.entries(registry.statusDefinitions).map(([s,t])=>`<p><strong>${E(s)}</strong>：${E(t)}</p>`).join('')}</div><div class="toolbar"><label>查找 <input id="search" type="search" placeholder="位号 / C编号 / MPN / 封装" autocomplete="off"></label><label>选型状态 <select id="status-filter"><option value="">全部</option>${Object.keys(registry.statusDefinitions).map(s=>`<option>${E(s)}</option>`).join('')}</select></label><button id="clear-filter" type="button">清除筛选</button><span id="result-count" aria-live="polite"></span></div><div class="table-wrap"><table id="components"><thead><tr><th>位号</th><th>设计值 / 装配</th><th>推荐封装</th><th>C编号 / MPN / 品牌</th><th>选型 / EDA状态</th><th>条件与证据</th></tr></thead><tbody>${rows}</tbody></table></div><section id="accessories"><h2>单列附件</h2>${registry.accessories.map(p=>`<div class="card"><strong>${E(p.name)} · ${E(p.lcscCode||'待选型')}</strong><p>${E(p.manufacturer||'待选型')} / ${E(p.mpn||'待选型')} / ${E(p.supplierPackage||'待选型')}；每板 ${p.quantityRange.join('–')} 只，按使用模式配置。</p><p>${p.conditions.map(E).join('；')}</p><small>${E(p.edaBindingStatus)}</small><details><summary>查看附件依据</summary>${evidenceLinks(p)}</details></div>`).join('')}</section><footer>选型状态、装配状态和EDA绑定分别记录。默认不装器件保留位号和网络；测试点按PCB焊盘处理，不采购器件。本表不是已冻结的下单清单。</footer></main><script>
 const rows=[...document.querySelectorAll('#components tbody tr')],search=document.getElementById('search'),statusFilter=document.getElementById('status-filter');
 function filter(){const terms=search.value.trim().toLowerCase().split(/\\s+/).filter(Boolean);let n=0;for(const row of rows){row.hidden=!(terms.every(t=>row.dataset.search.includes(t))&&(!statusFilter.value||row.dataset.status===statusFilter.value));if(!row.hidden)n++;}document.getElementById('result-count').textContent='显示 '+n+' / '+rows.length+' 个位号';}
 search.addEventListener('input',filter);statusFilter.addEventListener('change',filter);document.getElementById('clear-filter').addEventListener('click',()=>{search.value='';statusFilter.value='';filter();});filter();
 </script></body></html>`;
 fs.writeFileSync(path.join(directory,stem+'.html'),html);
 return summary;
}
module.exports={apply,bom,csv,writeArtifacts,validateRegistry,statistics,registry,stem};
