#!/usr/bin/env python3
"""Wrap a verified single-sheet SVG with the reusable boat-style HTML reader."""
from pathlib import Path
import argparse
import html
import json
import string
from check_schematic_delivery import audit


def build(svg_path, data_path, out, scheme=None, pcb=None, overwrite=False):
    svg=svg_path.read_text(encoding='utf-8-sig')
    data=json.loads(data_path.read_text(encoding='utf-8-sig'))
    report=audit(svg,data)
    if report['errors']: raise ValueError(json.dumps(report,ensure_ascii=False,indent=2))
    assets=Path(__file__).resolve().parents[1]/'assets/html-reader'
    names=[out.name,'schematic-reader.css','schematic-reader.js','schematic.svg','connections.json','schematic-delivery-check.json']
    if not overwrite:
        present=[str(out.parent/n) for n in names if (out.parent/n).exists()]
        if present: raise FileExistsError('输出已存在；确认派生文件范围后使用 --overwrite: '+', '.join(present))
    E=lambda v: html.escape(str(v),quote=True)
    def link(name,label,active=False):
        if name:
            rel=Path(name)
            if rel.is_absolute() or '..' in rel.parts or not (out.parent/rel).is_file():
                raise ValueError('导航需指向输出目录内已有页面：'+str(name))
            return '<a href="'+E(rel.as_posix())+'"'+(' aria-current="page" class="active"' if active else '')+'>'+label+'</a>'
        return '<span class="stage-pending">'+label+' · 待开展</span>'
    nav=link(scheme,'<b>01</b> PCB方案设计')+'<a href="'+E(out.name)+'" aria-current="page" class="active"><b>02</b> 原理图设计</a>'+link(pcb,'<b>03</b> PCB设计')
    board=data['sheets'][0]
    # JSON data stays inert even when a component value includes an HTML closing tag.
    inline=json.dumps(data,ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    values=dict(TITLE=E(data['title']),REVISION=E(data['revision']),STATUS=E(data.get('status','设计评审稿')),
                NOTES=E(data.get('notes','')),COMPONENT_COUNT=len(data['components']),DOCUMENT_NAV=nav,SVG=svg,
                VIEWBOX=f"0 0 {board['width']} {board['height']}",DATA=inline,
                MODULE_NAV=''.join('<a href="#schematic" data-module="'+E(p['id'])+'">'+E(p['title'])+'</a>' for p in data['panels']),
                MODULE_OPTIONS=''.join('<option value="'+E(p['id'])+'">'+E(p['title'])+'</option>' for p in data['panels']))
    page=string.Template((assets/'schematic.html').read_text(encoding='utf-8')).substitute(values)
    css=(assets/'reader.css').read_text(encoding='utf-8').replace('__BOARD_PRINT_HEIGHT__',str(round(1189*board['height']/board['width'],2)))+'\n'+(assets/'reader-extra.css').read_text(encoding='utf-8')
    out.parent.mkdir(parents=True,exist_ok=True)
    outputs={out.name:page,'schematic-reader.css':css,'schematic-reader.js':(assets/'reader.js').read_text(encoding='utf-8'),
             'schematic.svg':svg,'connections.json':json.dumps(data,ensure_ascii=False,indent=2)+'\n',
             'schematic-delivery-check.json':json.dumps(report,ensure_ascii=False,indent=2)+'\n'}
    for name,text in outputs.items(): (out.parent/name).write_bytes(text.encode('utf-8'))
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--svg',required=True,type=Path);p.add_argument('--data',required=True,type=Path);p.add_argument('--out',required=True,type=Path)
    p.add_argument('--scheme',help='Existing scheme HTML filename relative to output directory');p.add_argument('--pcb',help='Existing PCB HTML filename relative to output directory');p.add_argument('--overwrite',action='store_true')
    a=p.parse_args();report=build(a.svg,a.data,a.out,a.scheme,a.pcb,a.overwrite);print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__': main()
