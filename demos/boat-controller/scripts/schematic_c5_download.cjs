'use strict';

// Manual UART service circuit. Module pads are verified by the P4C5 manual;
// switch contact names are logical until the DPDT part/footprint is selected.
module.exports=function(d){
 const {panel,conn,rh,rv,component,net,line,text,put,noteLines}=d;
 panel('c5-download',40,2420,3520,1000,'P4 / C5 独立 UART 下载与维护切换','手动下载，不接 DTR/RTS；C5 EN 与模块内部 P4 GPIO54 共线，维护时先保持 P4 复位。');
 conn(100,2540,'J701','P4 UART · 3.3V',[
  {label:'1 GND',net:'GND'},{label:'2 RX ← 下载器TX',net:'P4_REC_RX'},{label:'3 TX → 下载器RX',net:'P4_REC_TX'}
 ],{width:300,step:40,note:'本项目3针定义；无供电脚。沿用SW701 RESET、SW702 BOOT；下载器仅接3.3V TTL TX/RX/GND，不接5V/DTR/RTS。'});
 conn(100,2870,'J702','C5 UART · 3.3V',[
  {label:'1 GND',net:'GND'},{label:'2 RX ← 下载器TX',net:'C5_PROG_RX'},{label:'3 TX → 下载器RX',net:'C5_PROG_TX'}
 ],{width:300,step:40,note:'本项目3针定义；无供电脚。使用前SW705拨SERVICE并等待P4_EN为低；下载器仅接3.3V TTL TX/RX/GND。'});
 rh(700,2936,'R731','100Ω*','C5_PROG_RX','C5_UART_RX',680,'UART串联候选，实际边沿/波特率需验证；模块pad4为C5接收');
 rh(700,3050,'R732','100Ω*','C5_UART_TX','C5_PROG_TX',680,'UART串联候选，实际边沿/波特率需验证；模块pad5为C5发送');
 rv(820,2570,'R733','10k*','+3V3','C5_BOOT');
 rv(1130,2570,'R734','10k*','+3V3','C5_STRAP27');
 rv(1450,2570,'R735','10k*','+3V3','C5_EN');
 function button(x,y,ref,label,n,note){
  component(ref,label,'常开按键，料号/焊盘待选',{'1':{name:'1',net:n},'2':{name:'2',net:'GND'}},note);
  net(x,y-36,n);line(x,y,x+90,y,n);line(x+90,y,x+130,y-20);line(x+140,y,x+220,y,'GND');net(x+220,y+28,'GND','end');text(x+20,y+60,ref+' '+label,20,'ref');
 }
 button(1540,2850,'SW704','C5 BOOT','C5_BOOT','按住后复位C5，使GPIO28低；GPIO27由R734保持高。仅适用于C5，不套用C6/GPIO25下载接法。');
 button(1540,3100,'SW703','C5 RESET','C5_RST_BUTTON','仅通过SW705 SERVICE触点与串联R736拉低共享EN；切换模式时两个按键均须释放。');
 rh(2040,3160,'R736','1k*','C5_RESET_PATH','C5_RST_BUTTON',700,'外部复位支路串联限流候选，避免错误操作时直接短接GPIO54输出；与模块内部上拉/RC合并核验EN低电平和复位宽度。');
 component('SW705','RUN / C5 SERVICE · DPDT','双刀双掷候选；要求先断后通，料号/实际焊盘待确认',{
  A_COM:{name:'A COM',net:'P4_EN'},A_RUN:{name:'A RUN',net:null},A_SERVICE:{name:'A SERVICE',net:'GND'},
  B_COM:{name:'B COM',net:'C5_EN'},B_RUN:{name:'B RUN',net:null},B_SERVICE:{name:'B SERVICE',net:'C5_RESET_PATH'}
 },'本项目维护切换，非商家RS2233自动下载复刻。SERVICE：A刀保持P4复位，B刀接入C5手动复位；RUN：两条维护路径断开，P4 GPIO54恢复由ESP-Hosted控制。切换时释放所有按键，稳定后才按RESET；触点时差、EN门限与实物模块RC待验证。');
 const sw=d.components.find(c=>c.ref==='SW705');
 sw.switchStates={RUN:[['A_COM','A_RUN'],['B_COM','B_RUN']],SERVICE:[['A_COM','A_SERVICE'],['B_COM','B_SERVICE']]};
 sw.defaultState='RUN';
 for(const [i,n,other] of [[0,'P4_EN','GND'],[1,'C5_EN','C5_RESET_PATH']]){
  const y=2630+i*210,x=2250;
  net(x,y-16,n);line(x,y,x+170,y,n);put(`<circle cx="${x+170}" cy="${y}" r="5" class="symbol"/>`);
  line(x+170,y,x+320,y-45);line(x+330,y-45,x+480,y-45);text(x+500,y-40,'NC',19,'nc');text(x+330,y-65,'RUN',18,'muted');
  line(x+330,y+65,x+480,y+65,other);net(x+500,y+71,other);text(x+320,y+105,'SERVICE',18,'muted');
 }
 put('<path d="M2500 2610V2870" stroke="#8c6aa4" stroke-width="2" stroke-dasharray="8 7" fill="none"/>');
 text(2200,2548,'SW705 · 两刀机械联动（图示 RUN）',22,'ref');
 noteLines(100,3260,['C5：SERVICE下确认P4_EN低；按住SW704，SW703完成有效复位；保持BOOT至ROM握手完成。',
  '烧录后先释放按键，SW705→RUN，再按SW701；P4端须配置C5复位GPIO54与内部SDIO。',
  '网表路径核对不等于电气条件满足；ROM/写入校验未测试。SW705料号、焊盘与触点时差待核。'],21);
};
