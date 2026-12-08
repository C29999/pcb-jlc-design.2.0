#!/usr/bin/env python3
"""Audit one annotated SVG against pin data and actual orthogonal wire geometry.

Representation checks only: no component model, ERC, PCB or physical validation.
See references/html-delivery.md for the deliberately small SVG/data contract.
"""
from pathlib import Path
import argparse
import collections
import json
import math
import re
import xml.etree.ElementTree as ET


def audit(svg_text, data):
    errors, pending = [], []
    def fail(code, detail): errors.append({'code': code, 'detail': detail})
    root = ET.fromstring(svg_text)
    tag = lambda e: e.tag.rsplit('}', 1)[-1]
    if tag(root) != 'svg' or sum(tag(e) == 'svg' for e in root.iter()) != 1:
        fail('single_sheet', '必须只有一个根 SVG；不能嵌套或拼接多个独立 SVG 页面')
    sheets = data.get('sheets', [])
    if len(sheets) != 1:
        fail('single_sheet', '连接数据必须只有一张整板图')
    if root.get('id') != 'svg-board': fail('root_id', '根 SVG 的 id 必须为 svg-board')
    if 'circuit' not in root.get('class', '').split(): fail('root_class', '根 SVG 必须带 circuit 类以使用统一阅读样式')
    try:
        vb = [float(x) for x in re.split(r'[ ,]+', root.get('viewBox', ''))]
        assert len(vb) == 4 and vb[:2] == [0, 0] and min(vb[2:]) > 0 and all(map(math.isfinite, vb))
        assert len(sheets) == 1 and vb[2:] == [sheets[0]['width'], sheets[0]['height']]
    except (ValueError, AssertionError, KeyError, TypeError):
        fail('dimensions', 'viewBox 与 sheets[0] 尺寸必须一致，原点为 0 0')
        vb = [0, 0, float('inf'), float('inf')]
    parts = {}
    for c in data.get('components', []):
        if c['ref'] in parts: fail('duplicate_component', c['ref'])
        parts[c['ref']] = c
    if not parts: fail('components', '没有器件数据')
    panels = {p['id']: p for p in data.get('panels', [])}
    if not panels or len(panels) != len(data.get('panels', [])): fail('modules', '需要不重名的模块目录和边界')
    expected, nets = {}, collections.defaultdict(list)
    for ref, c in parts.items():
        if not c.get('pins'): fail('pins', ref + ' 没有引脚')
        for number, p in c.get('pins', {}).items():
            net = p.get('net')
            if net is not None and (not isinstance(net, str) or not net.strip() or net == 'NC'):
                fail('net_name', ref + '.' + number)
            if net is None and p.get('state') not in ('nc', 'pending'):
                fail('pin_state', ref + '.' + number + ' 必须明确 NC 或待确认')
            if p.get('state') == 'pending': pending.append(ref + '.' + number)
            expected[(ref, number)] = net
            if net is not None: nets[net].append((ref, number))
    controllers = data.get('controllers')
    if not isinstance(controllers, list):
        fail('controllers', '必须显式列出主控位号；无 MCU 板填空数组'); controllers = []
    for ref, c in parts.items():
        if c.get('role') == 'mcu' and ref not in controllers: fail('controllers', ref + ' 未列入主控清单')
    for ref in controllers:
        if ref not in parts: fail('controller_missing', ref)
    pins, segments, ports, junctions, drawn_parts, frames = {}, [], [], [], set(), set()
    panel_seen = set()
    point = lambda x, y: (round(float(x), 6), round(float(y), 6))

    def walk(el, dx=0, dy=0, panel=None, ref=None):
        local_tag = tag(el)
        if local_tag in ('script', 'foreignObject', 'iframe', 'image', 'use'):
            fail('unsupported_svg', local_tag + ' 不属于可核对的独立电路图')
        transform = el.get('transform', '')
        if transform:
            m = re.fullmatch(r'\s*translate\(\s*([-\d.]+)(?:[ ,]+([-\d.]+))?\s*\)\s*', transform)
            has_geometry = any(e.get('data-pin') is not None or e.get('data-wire') is not None or e.get('data-port') is not None for e in el.iter())
            if m: dx += float(m[1]); dy += float(m[2] or 0)
            elif has_geometry: fail('transform', '电气端点/导线只支持平移；请在导出时展平其他变换')
        panel = el.get('data-panel', panel)
        ref = el.get('data-ref', ref)
        if el.get('data-panel') is not None:
            if panel in panel_seen: fail('duplicate_module', panel)
            panel_seen.add(panel)
            if panel not in panels: fail('unknown_module', panel)
        cls = el.get('class', '').split()
        if local_tag == 'rect' and 'module-frame' in cls:
            frames.add(panel)
            p = panels.get(panel)
            if p:
                actual = [float(el.get('x', 0))+dx, float(el.get('y', 0))+dy, float(el.get('width', 0)), float(el.get('height', 0))]
                wanted = [p[k] for k in ('x', 'y', 'w', 'h')]
                if any(abs(a-b) > .01 for a, b in zip(actual, wanted)): fail('module_bounds', panel)
        if local_tag == 'g' and 'component' in cls:
            drawn_parts.add(ref)
            if ref not in parts: fail('unknown_component', str(ref))
            shapes = [n for n in el.iter() if tag(n) in ('rect', 'path', 'polygon', 'polyline', 'line', 'circle') and set(n.get('class', '').split()) & {'symbol', 'chip'}]
            if not shapes: fail('component_symbol', str(ref) + ' 缺少实体符号')
            if not any(tag(n) == 'text' and ref and ref in ''.join(n.itertext()) for n in el.iter()): fail('component_label', str(ref) + ' 缺少可见位号')
        for key in ('data-net', 'data-wire'):
            if el.get(key) and el.get(key) not in nets: fail('unknown_net', el.get(key))
        if el.get('data-package-code'):
            code = parts.get(ref, {}).get('packageSelection', {}).get('lcscCode')
            if not code or code != el.get('data-package-code') or not re.fullmatch(r'C\d+', code): fail('package_code', str(ref))
        if local_tag == 'circle' and 'junction' in cls:
            if not el.get('data-net'): fail('junction_net', '连接点缺少网络身份')
            else: junctions.append((el.get('data-net'),point(float(el.get('cx',0))+dx,float(el.get('cy',0))+dy)))
        if el.get('data-pin') is not None:
            key = (ref, el.get('data-pin'))
            if key in pins: fail('duplicate_pin', '.'.join(key))
            if local_tag != 'circle': fail('pin_geometry', str(key) + ' 引脚终点需为 circle')
            pt = point(float(el.get('cx', 0))+dx, float(el.get('cy', 0))+dy)
            pins[key] = {'point': pt, 'net': el.get('data-net') or None, 'panel': panel}
            if panel not in panels: fail('pin_module', str(key))
            elif not (panels[panel]['x'] <= pt[0] <= panels[panel]['x']+panels[panel]['w'] and panels[panel]['y'] <= pt[1] <= panels[panel]['y']+panels[panel]['h']): fail('pin_bounds', str(key))
            if key in expected and expected[key] is None:
                if el.get('data-state') != parts[ref]['pins'][key[1]]['state']: fail('nc_marker', str(key))
        net = el.get('data-wire')
        if net:
            if local_tag == 'line':
                pts = [point(float(el.get('x'+i, 0))+dx, float(el.get('y'+i, 0))+dy) for i in ('1', '2')]
            elif local_tag == 'polyline':
                ns = [float(v) for v in re.split(r'[ ,]+', el.get('points', '').strip())]
                pts = [point(x+dx, y+dy) for x, y in zip(ns[::2], ns[1::2])]
                if len(ns) % 2: fail('wire_geometry', net)
            else:
                fail('wire_geometry', net + ' 真实导线必须导出为 line/polyline'); pts = []
            for a, b in zip(pts, pts[1:]):
                if a == b or (a[0] != b[0] and a[1] != b[1]): fail('wire_geometry', net + ' 要求非零正交线段')
                else: segments.append((net, a, b, panel))
        if el.get('data-port') is not None:
            if local_tag != 'text' or not el.get('data-net'): fail('port_geometry', '端口必须有可见文字和 data-net')
            elif ''.join(el.itertext()).strip() != el.get('data-net'): fail('port_label', el.get('data-net'))
            else: ports.append((el.get('data-net'), point(float(el.get('x', 0))+dx, float(el.get('y', 0))+dy), panel))
        for child in el: walk(child, dx, dy, panel, ref)
    walk(root)
    for p in panels:
        if p not in panel_seen or p not in frames: fail('module_frame', p + ' 缺少模块组/可见边框')
    for ref in parts:
        if ref not in drawn_parts: fail('component_missing', ref)
    for ref in controllers:
        if ref not in drawn_parts: fail('controller_missing', ref + ' 未绘制 MCU 本体')
    actual = {k: p['net'] for k, p in pins.items()}
    for key in expected.keys() | actual.keys():
        if key not in expected or key not in actual or expected.get(key) != actual.get(key): fail('pin_mapping', str(key))

    def contains(p, a, b):
        return ((a[0] == b[0] == p[0] and min(a[1], b[1]) <= p[1] <= max(a[1], b[1])) or
                (a[1] == b[1] == p[1] and min(a[0], b[0]) <= p[0] <= max(a[0], b[0])))
    def root_of(parent, p):
        while parent[p] != p:
            parent[p] = parent[parent[p]]; p = parent[p]
        return p
    for key,v in pins.items():
        if v['net'] is None and any(contains(v['point'],a,b) for n,a,b,m in segments):
            fail('nc_connected', '.'.join(key)+'：NC/待确认脚碰到了真实导线')
    for net,p in junctions:
        if not any(n==net and contains(p,a,b) for n,a,b,m in segments): fail('junction_unwired', net)
        if any(n!=net and contains(p,a,b) for n,a,b,m in segments): fail('cross_net_touch',net+'：连接点碰到了其他网络导线')
    for net,p,module in ports:
        if not any(n==net and contains(p,a,b) for n,a,b,m in segments): fail('port_unwired',net+'：端口没有落在实际导线上')
    # A label alone creates no segment. Connectivity comes from actual wire geometry.
    neighbours = collections.defaultdict(set)
    for net, endpoints in nets.items():
        wires = [(a,b,m) for n,a,b,m in segments if n == net]
        terminals = {k: v for k,v in pins.items() if v['net'] == net}
        port_points = [p for n,p,m in ports if n == net]
        points = {p for a,b,m in wires for p in (a,b)} | {v['point'] for v in terminals.values()} | set(port_points) | {p for n,p in junctions if n==net}
        parent = {p:p for p in points}
        for a,b,m in wires:
            nodes = [p for p in points if contains(p,a,b)]
            for p in nodes[1:]: parent[root_of(parent,p)] = root_of(parent,nodes[0])
        for key,v in terminals.items():
            p = v['point']
            if not any(contains(p,a,b) for a,b,m in wires): fail('unwired_pin', '.'.join(key)+' / '+net)
            linked = [other for other,q in terminals.items() if other != key and root_of(parent,q['point']) == root_of(parent,p)]
            neighbours[key].update(other[0] for other in linked if other[0] != key[0])
            reaches_port = any(root_of(parent,q) == root_of(parent,p) for q in port_points)
            if not linked and not reaches_port: fail('dangling_wire', '.'.join(key)+' / '+net+' 只有孤立线头')
        by_panel = collections.defaultdict(list)
        for key,v in terminals.items(): by_panel[v['panel']].append(root_of(parent,v['point']))
        for panel,roots in by_panel.items():
            if len(set(roots)) > 1: fail('split_local_net', str(panel)+' / '+net+'：模块内同网端点未由真实导线连接')
    for ref,c in parts.items():
        if c.get('role') == 'passive' or re.match(r'^[RC]\d',ref):
            connected = [k for k,n in expected.items() if k[0] == ref and n is not None]
            if connected and not any(neighbours[k] for k in connected): fail('isolated_passive', ref+' 只挂标签，未接入其他器件电路')
    # Differently named wire endpoints touching create a visible short/ambiguous join.
    for i,(n,a,b,m) in enumerate(segments):
        for other,c,d,_ in segments[i+1:]:
            if n != other and any(contains(p,c,d) for p in (a,b)):
                fail('cross_net_touch', n+' / '+other)
            elif n != other and any(contains(p,a,b) for p in (c,d)):
                fail('cross_net_touch', n+' / '+other)
    return {'status':'passed' if not errors else 'failed', 'errors':errors, 'pending_pins':pending,
            'counts':{'sheets':len(sheets),'modules':len(panels),'components':len(parts),'pins':len(expected),'nets':len(nets),'wire_segments':len(segments)},
            'scope':'SVG实体、逐引脚映射、模块与正交导线几何；不验证原厂引脚正确性、隐藏样式、器件功能、EDA/ERC/PCB或实物；浏览器显示/交互需另测。'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--svg',required=True,type=Path);p.add_argument('--data',required=True,type=Path);p.add_argument('--report',type=Path)
    args=p.parse_args()
    try: report=audit(args.svg.read_text(encoding='utf-8-sig'),json.loads(args.data.read_text(encoding='utf-8-sig')))
    except (ValueError,KeyError,TypeError,ET.ParseError) as e: report={'status':'failed','errors':[{'code':'schema','detail':str(e)}]}
    text=json.dumps(report,ensure_ascii=False,indent=2)+'\n'
    if args.report: args.report.write_bytes(text.encode('utf-8'))
    print(text);return int(report['status']!='passed')


if __name__=='__main__': raise SystemExit(main())
