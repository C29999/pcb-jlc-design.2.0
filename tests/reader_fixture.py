"""Synthetic UI/geometry fixture, not an electrically usable board or part selection."""
import json
from pathlib import Path


def fixture():
    def part(ref,value,pins,role='connector',code=None):
        c={'ref':ref,'value':value,'role':role,'assembly':'测试数据','note':'合成测试符号；不对应真实器件，不可用于设计选型。',
           'pins':{str(i):{'name':n,'net':net,**({'state':'nc'} if net is None else {})} for i,(n,net) in enumerate(pins,1)}}
        if code:c['packageSelection']={'lcscCode':code,'selectionStatus':'仅复制功能测试，非选型'}
        return c
    parts=[part('J1','供电测试接口',[('V','3V3'),('G','GND')]),part('C1','去耦测试',[('1','3V3'),('2','GND')],'passive'),
           part('U1','演示控制器（非真实芯片）',[('VDD','3V3'),('VSS','GND'),('PWM','PWM'),('ADC','ADC_IN'),('NC',None)],'mcu'),
           part('R1','串联测试',[('1','PWM'),('2','GATE_CMD')],'passive','C12345'),part('R2','滤波测试',[('1','SOURCE'),('2','ADC_IN')],'passive'),part('C2','滤波测试',[('1','ADC_IN'),('2','GND')],'passive')]
    panels=[dict(id='power',title='01 · 电源与去耦',x=40,y=100,w=530,h=960),dict(id='mcu',title='02 · MCU 与输出',x=610,y=100,w=1240,h=480),dict(id='input',title='03 · 输入滤波',x=610,y=620,w=1240,h=440)]
    data=dict(title='单张原理图阅读器 · 测试电路',revision='UI TEST',status='合成测试，非电气设计',notes='仅验证图形连接与交互，不可制造。',controllers=['U1'],sheets=[dict(id='board',width=1900,height=1140)],panels=panels,components=parts)
    a=['<svg xmlns="http://www.w3.org/2000/svg" id="svg-board" class="circuit" viewBox="0 0 1900 1140"><style>text{font:20px sans-serif;fill:#18314b}.wire{stroke:#286756;stroke-width:2;fill:none}.chip,.symbol{fill:white;stroke:#18314b;stroke-width:2}.pin{fill:white;stroke:#286756;stroke-width:2}.module-frame{fill:none;stroke:#182b40;stroke-width:2}.net{fill:#286756}.nc{stroke:#888;stroke-width:2;fill:none}</style><rect width="1900" height="1140" fill="white"/><text x="40" y="55" font-size="30">单张整板 · 模块 / MCU / 真实导线 / 同网追踪</text>']
    def panel(i):
        p=panels[i];a.append(f'<g data-panel="{p["id"]}"><rect class="module-frame" x="{p["x"]}" y="{p["y"]}" width="{p["w"]}" height="{p["h"]}"/><text x="{p["x"]+20}" y="{p["y"]+40}">{p["title"]}</text>')
    def pin(ref,n,x,y,net):
        a.append(f'<circle class="pin" data-ref="{ref}" data-pin="{n}" '+(f'data-net="{net}"' if net else 'data-state="nc"')+f' cx="{x}" cy="{y}" r="3"/>')
    def wire(net,*points):
        a.append(f'<polyline class="wire" data-wire="{net}" points="'+ ' '.join(f'{x},{y}' for x,y in points)+'"/>')
    def port(net,x,y):a.append(f'<text class="net" x="{x}" y="{y}" dy="-7" text-anchor="end" data-port="global" data-net="{net}">{net}</text>')
    def cap(ref,x,y1,y2,net1,net2):
        mid=(y1+y2)/2;a.append(f'<g class="component" data-ref="{ref}"><path class="symbol" d="M {x} {y1} V {mid-6} M {x-18} {mid-6} H {x+18} M {x-18} {mid+6} H {x+18} M {x} {mid+6} V {y2}"/><text x="{x+25}" y="{mid}">{ref}</text>');pin(ref,1,x,y1,net1);pin(ref,2,x,y2,net2);a.append('</g>')
    def resistor(ref,x1,x2,y,n1,n2):
        a.append(f'<g class="component" data-ref="{ref}"><rect class="symbol" x="{x1}" y="{y-12}" width="{x2-x1}" height="24"/><text x="{x1}" y="{y-28}">{ref}</text>');pin(ref,1,x1,y,n1);pin(ref,2,x2,y,n2);a.append('</g>')
    panel(0);a.append('<g class="component" data-ref="J1"><rect class="chip" x="80" y="190" width="120" height="210"/><text x="95" y="215">J1</text>');pin('J1',1,200,230,'3V3');pin('J1',2,200,370,'GND');a.append('</g>')
    cap('C1',350,230,370,'3V3','GND');wire('3V3',(200,230),(500,230));wire('GND',(200,370),(500,370));port('3V3',500,230);port('GND',500,370);a.append('</g>')
    panel(1);a.append('<g class="component" data-ref="U1"><rect class="chip" x="900" y="190" width="470" height="300"/><text x="940" y="220">U1 · 演示控制器</text><text x="940" y="260">VDD / PWM</text><text x="940" y="370">VSS / ADC</text><text x="940" y="440">NC</text>');
    for n,x,y,net in [(1,900,230,'3V3'),(2,900,370,'GND'),(3,1370,230,'PWM'),(4,1370,370,'ADC_IN'),(5,900,440,None)]:pin('U1',n,x,y,net)
    a.append('<path class="nc" d="M 894 434 l 12 12 M 894 446 l 12 -12"/></g>');wire('3V3',(660,230),(900,230));wire('GND',(660,370),(900,370));port('3V3',660,230);port('GND',660,370)
    resistor('R1',1450,1550,230,'PWM','GATE_CMD');wire('PWM',(1370,230),(1450,230));wire('GATE_CMD',(1550,230),(1750,230));port('GATE_CMD',1750,230);wire('ADC_IN',(1370,370),(1750,370));port('ADC_IN',1750,370)
    a.append('<text data-package-code="C12345" data-ref="R1" x="1440" y="170" fill="#b51f2d">C12345</text></g>')
    panel(2);resistor('R2',950,1050,800,'SOURCE','ADC_IN');cap('C2',1250,800,1000,'ADC_IN','GND');wire('SOURCE',(700,800),(950,800));port('SOURCE',700,800);wire('ADC_IN',(1050,800),(1750,800));port('ADC_IN',1750,800);wire('GND',(1250,1000),(1750,1000));port('GND',1750,1000);a.append('</g></svg>')
    return ''.join(a),data


def write_fixture(path):
    path.mkdir(parents=True,exist_ok=True);svg,data=fixture();(path/'source.svg').write_bytes(svg.encode('utf-8'));(path/'source.json').write_bytes(json.dumps(data,ensure_ascii=False,indent=2).encode('utf-8'));return path/'source.svg',path/'source.json'


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('directory',type=Path);a=p.parse_args();write_fixture(a.directory)
