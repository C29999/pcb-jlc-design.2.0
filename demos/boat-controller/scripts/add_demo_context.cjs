// Keep the two engineering versions visible when any HTML page is opened directly.
'use strict';
const fs=require('node:fs'),path=require('node:path');
const design=path.resolve(__dirname,'../design');
const notice='<aside id="demo-context" style="margin:12px 0;padding:10px 16px;border-left:4px solid #b78b2d;background:#fff5d8;color:#263c47;font:13px/1.7 system-ui,sans-serif"><a href="../index.html">C29999 工程demo首页</a> · 此页为Rev F生成式设计（U902 TPS62132）；<a href="../native/README.md">后续嘉立创快照</a>已换用TPS563201，版本未合并。<a href="../evidence/README.md">验证范围</a> / <a href="../docs/source-register.html">未分发的原始资料</a></aside>';
function addContext(source){
 source=source.replace(/<aside id="demo-context"[\s\S]*?<\/aside>/g,'');
 const anchor=/<main\b[^>]*>/i.test(source)?/<main\b[^>]*>/i:/<body\b[^>]*>/i;
 if(!anchor.test(source))throw Error('Missing document body');
 return source.replace(anchor,m=>m+notice);
}
if(require.main===module)for(const name of fs.readdirSync(design).filter(n=>n.endsWith('.html'))){
 const file=path.join(design,name);
 fs.writeFileSync(file,addContext(fs.readFileSync(file,'utf8')));
}
module.exports={addContext};
