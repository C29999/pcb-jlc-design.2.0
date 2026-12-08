"""Audit physical TEL paths and simulate passive reset/idle networks.

No firmware executes here. Passing this audit never means packets or flashing
worked on hardware. Unknown module internals are explicitly hypothetical.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import itertools
import json
import math
from pathlib import Path
import shutil
import subprocess

from run_revf_simulation import ROOT, find_ngspice, relative_source, dump, init_directory, numeric, parse_tel, sha, simulate


def audit(values, nets, pins, board):
    checks = []
    components = {c['ref']: c for c in board['components']}

    def check(name, condition, evidence):
        checks.append({'name': name, 'passed': bool(condition), 'evidence': evidence})

    def net(name, endpoints):
        found = {p: pins.get(p) for p in endpoints}
        check(name, all(n == name for n in found.values()), found)

    def passive(ref, value, a, b, dnp=False):
        found = {'value': values.get(ref), 'nets': [pins.get(ref+'.1'), pins.get(ref+'.2')]}
        check(ref, ref in values and math.isclose(numeric(values[ref]), value)
              and set(found['nets']) == {a, b} and ('DNP' in values[ref]) == dnp, found)

    for name, endpoints in {
        '+3V3': ['U701.84', 'U701.85', 'U701.86'],
        'P4_REC_RX': ['J701.2', 'U701.65'], 'P4_REC_TX': ['J701.3', 'U701.64'],
        'C5_PROG_RX': ['J702.2', 'R731.1'], 'C5_UART_RX': ['R731.2', 'U701.4'],
        'C5_UART_TX': ['U701.5', 'R732.1'], 'C5_PROG_TX': ['R732.2', 'J702.3'],
        'P4_BOOT': ['U701.62', 'SW702.1'], 'P4_STRAP36': ['U701.63'],
        'C5_BOOT': ['U701.6', 'SW704.1'], 'C5_STRAP27': ['U701.7'],
        'P4_EN': ['U701.87', 'SW701.1', 'SW705.A_COM'],
        'C5_EN': ['U701.82', 'SW705.B_COM'],
        'C5_RESET_PATH': ['SW705.B_SERVICE', 'R736.1'],
        'C5_RST_BUTTON': ['R736.2', 'SW703.1'],
        'GND': ['J701.1', 'J702.1', 'SW701.2', 'SW702.2', 'SW703.2', 'SW704.2', 'SW705.A_SERVICE']
               + [f'U701.{p}' for p in [1, 3, 15, 33, 40, 47, 52, 83]],
    }.items():
        net(name, endpoints)
    for ref, value, a, b in [
        ('C701', 100e-9, '+3V3', 'GND'), ('C702', 100e-9, '+3V3', 'GND'),
        ('C703', 22e-6, '+3V3', 'GND'), ('C704', 1e-6, '+3V3', 'GND'),
        ('R701', 10000, '+3V3', 'P4_EN'), ('C705', 1e-6, 'P4_EN', 'GND'),
        ('R721', 10000, '+3V3', 'P4_BOOT'), ('R722', 10000, '+3V3', 'P4_STRAP36'),
        ('R733', 10000, '+3V3', 'C5_BOOT'), ('R734', 10000, '+3V3', 'C5_STRAP27'),
        ('R735', 10000, '+3V3', 'C5_EN'), ('R736', 1000, 'C5_RESET_PATH', 'C5_RST_BUTTON'),
        ('R731', 100, 'C5_PROG_RX', 'C5_UART_RX'), ('R732', 100, 'C5_UART_TX', 'C5_PROG_TX'),
    ]:
        passive(ref, value, a, b)
    for ref in ['J701', 'J702']:
        actual = {p: n for p, n in pins.items() if p.startswith(ref+'.')}
        check(ref+' three-wire manual download', len(actual) == 3
              and not any(n.startswith('+') or n in ['VBUS', 'P4_EN', 'C5_EN'] for n in actual.values()), actual)
    check('C5 GPIO26 not externally connected', 'U701.8' not in pins,
          'Joint download boot 0: GPIO27=1, GPIO28=0, GPIO26 any; datasheet v1.5 table 3-3')
    sw = components['SW705']
    expected_states = {'RUN': [['A_COM', 'A_RUN'], ['B_COM', 'B_RUN']],
                       'SERVICE': [['A_COM', 'A_SERVICE'], ['B_COM', 'B_SERVICE']]}
    check('SW705 logical state definition', sw.get('switchStates') == expected_states
          and sw.get('defaultState') == 'RUN', sw.get('switchStates'))
    check('SW705 RUN contacts NC', all('SW705.'+p not in pins for p in ['A_RUN', 'B_RUN']),
          'Physical switch part/pad mapping and transitions remain unverified')
    for mode, pressed in itertools.product(['RUN', 'SERVICE'], [False, True]):
        edges = []
        for a, b in sw['switchStates'][mode]:
            if 'SW705.'+a in pins and 'SW705.'+b in pins:
                edges.append((pins['SW705.'+a], pins['SW705.'+b]))
        edges.append((pins['R736.1'], pins['R736.2']))
        if pressed:
            edges.append((pins['SW703.1'], pins['SW703.2']))
        def reaches_ground(start):
            seen, todo = {start}, [start]
            for item in todo:
                for a, b in edges:
                    target = b if a == item else a if b == item else None
                    if target is not None and target not in seen:
                        seen.add(target)
                        todo.append(target)
            return 'GND' in seen
        actual = [reaches_ground('P4_EN'), reaches_ground('C5_EN')]
        check(f'SW705 {mode}, C5 reset button={pressed}',
              actual == [mode == 'SERVICE', mode == 'SERVICE' and pressed],
              {'maintenance_paths_to_ground': actual, 'resistance_not_a_short': 'R736=1k'})

    for ref, tx, rx, target in [('J301', 68, 69, 'U1'), ('J302', 78, 79, 'U1'),
                                ('J604', 53, 54, 'U701'), ('J606', 27, 28, 'U701')]:
        actual = {p: pins.get(p) for p in [ref+'.1', ref+'.2', ref+'.3', f'{target}.{tx}', f'{target}.{rx}']}
        check(ref+' UART TX/RX/GND', pins[ref+'.1'] == pins[f'{target}.{tx}']
              and pins[ref+'.2'] == pins[f'{target}.{rx}'] and pins[ref+'.3'] == 'GND'
              and pins[ref+'.1'] != pins[ref+'.2'], actual)
    for netname, single in [('AIS_TX','U1.80'), ('AIS_RX','U1.83'),
                             ('USB_DBG_DM','U701.50'), ('USB_DBG_DP','U701.51')]:
        check(netname+' is only a physical dangling endpoint', nets[netname] == [single], nets[netname])
    for ref in ['P_AIS', 'P_USB_DEBUG']:
        check(ref+' virtual-only', ref not in values and components[ref]['kind'] == 'page-port',
              'Excluded from TEL; no physical connector in this design')

    for ref, target, tx, rx, rs in [('U2','U1',82,81,'R201'), ('U702','U701',29,30,'R711')]:
        expected = {'1': pins[f'{target}.{tx}'], '2':'GND', '3':'+3V3',
                    '4':pins[f'{target}.{rx}'], '6':'CAN_L','7':'CAN_H'}
        check(ref+' CAN transceiver', values[ref] == 'SN65HVD230D'
              and all(pins.get(ref+'.'+p) == n for p,n in expected.items()), expected)
        passive(rs, 0, pins[ref+'.8'], 'GND')
    net('CAN_H', ['U2.7','U702.7','J201.1'])
    net('CAN_L', ['U2.6','U702.6','J201.2'])
    net('GND', ['J201.3'])
    for ref in ['R202','R712']:
        passive(ref, 120, 'CAN_H', 'CAN_L', dnp=True)
    bus_pairs = []
    for ref, target, tx, rx, de, pull, term, headers in [
        ('U3','U1',25,26,85,'R211','R212',['J211']),
        ('U4','U1',55,56,57,'R513','R514',['J510','J511','J512','J513','J514']),
        ('U601','U701',55,56,57,'R601','R602',['J602']),
    ]:
        expected = {'1':pins[f'{target}.{rx}'],'2':pins[f'{target}.{de}'],
                    '3':pins[f'{target}.{de}'],'4':pins[f'{target}.{tx}'],'5':'GND','8':'+3V3'}
        check(ref+' RS485 logic and supply', values[ref] == 'MAX3485ESA+'
              and all(pins.get(ref+'.'+p) == n for p,n in expected.items()), expected)
        a,b = pins[ref+'.6'],pins[ref+'.7']
        bus_pairs.append((a,b))
        passive(pull, 10000, expected['2'], 'GND')
        passive(term, 120, a, b, dnp=True)
        for j in headers:
            check(j+' RS485 A/B/GND', [pins.get(j+'.'+str(i)) for i in [1,2,3]] == [a,b,'GND'], [a,b,'GND'])
        resistors = {p.split('.')[0] for n in [a,b] for p in nets[n] if p.startswith('R')}
        check(ref+' has no fitted local A/B bias resistor', resistors == {term}, sorted(resistors))
    check('Three separate RS485 signal nets, shared ground, no galvanic isolation',
          len({n for pair in bus_pairs for n in pair}) == 6, bus_pairs)

    for n,p in {'DEPTH_SCL':['U1.47','J501.3'], 'DEPTH_SDA':['U1.48','J501.4'],
                '+3V3':['J501.1'], 'GND':['J501.2']}.items():
        net(n,p)
    passive('R501',4700,'+3V3','DEPTH_SCL')
    passive('R502',4700,'+3V3','DEPTH_SDA')

    # J601 is a pending 2x4 IMU header placeholder (2.54mm target pitch).
    # Left column 1/3/5/7 = 5V, GND, SCL-or-TX, SDA-or-RX; right column
    # 2/4/6/8 = SCK, MOSI, MISO, CS. Physical footprint/pads remain unconfirmed.
    # The old 2-pin removable jumper scheme was withdrawn; the bus and supply
    # are selected by fitting R630-R634 0 ohm links instead.
    for n,p in {'IMU_5V':['J601.1'], 'IMU_SCK':['J601.2','U1.89'],
                'GND':['J601.3'], 'IMU_MOSI':['J601.4','U1.91'],
                'IMU_SCL_MOD':['J601.5','R631.2','R633.2'], 'IMU_MISO':['J601.6','U1.90'],
                'IMU_SDA_MOD':['J601.7','R632.2','R634.2'], 'IMU_CS':['J601.8','U1.77'],
                'IMU_SCL':['U1.92','R631.1'], 'IMU_SDA':['U1.93','R632.1'],
                'IMU_TX':['U1.63','R633.1'], 'IMU_RX':['U1.64','R634.1']}.items():
        net(n,p)
    passive('R630',0,'+5V','IMU_5V')
    passive('R631',0,'IMU_SCL','IMU_SCL_MOD')
    passive('R632',0,'IMU_SDA','IMU_SDA_MOD')
    passive('R633',0,'IMU_TX','IMU_SCL_MOD',dnp=True)
    passive('R634',0,'IMU_RX','IMU_SDA_MOD',dnp=True)
    passive('C601',1e-6,'IMU_5V','GND')
    passive('C602',100e-9,'IMU_5V','GND')
    check('IMU 5V fed only by fitted R630 plus C601/C602',
          set(nets['IMU_5V']) == {'J601.1','R630.2','C601.1','C602.1'}
          and 'DNP' not in values['R630'],
          {'net':nets['IMU_5V'],'R630':values['R630']})
    check('IMU I2C links fitted, UART links DNP; buses are never hard-wired together',
          all('DNP' not in values[r] for r in ['R631','R632'])
          and all('DNP' in values[r] for r in ['R633','R634']),
          {r:values[r] for r in ['R631','R632','R633','R634']})
    leds = [('D641','R641','+3V3'),('D642','R642','LED_HEARTBEAT'),('D643','R643','LED_IMU'),
            ('D644','R644','LED_DEPTH'),('D645','R645','LED_USONIC'),('D646','R646','LED_COMMS')]
    for led,series,source in leds:
        check(led+' anode through 1k, cathode to GND',
              pins.get(led+'.A') == led+'_A' and pins.get(led+'.K') == 'GND',
              {'A':pins.get(led+'.A'),'K':pins.get(led+'.K')})
        passive(series,1000,source,led+'_A')
    for pin,signal,series in [('U1.2','LED_HEARTBEAT','R642'),('U1.3','LED_IMU','R643'),
                              ('U1.5','LED_DEPTH','R644'),('U1.65','LED_USONIC','R645'),
                              ('U1.88','LED_COMMS','R646')]:
        check(signal+' is exactly one MCU pin and its series resistor',
              set(nets[signal]) == {pin,series+'.1'}, nets[signal])
    check('LED_POWER only from +3V3 through R641', pins.get('R641.1') == '+3V3'
          and pins.get('R641.2') == 'D641_A', {'R641.1':pins.get('R641.1'),'R641.2':pins.get('R641.2')})
    ground_variants = sorted(n for n in nets if any(t in n.upper() for t in ['AGND','DGND','PGND']))
    check('One unified GND net; no AGND/DGND/PGND electrical networks',
          not ground_variants and all(pins.get(led+'.K') == 'GND' for led,_,_ in leds),
          {'ground_variants':ground_variants,
           'led_cathodes':{led:pins.get(led+'.K') for led,_,_ in leds}})
    for j,p in [(3,22),(4,23),(5,24),(6,25),(7,26),(8,20)]:
        check(f'J605.{j} SPI/control', pins[f'J605.{j}'] == pins[f'U701.{p}'], pins[f'J605.{j}'])
    net('GND',['J605.2'])
    passive('R611',0,'+3V3','RF_3V3',dnp=True)
    check('J605 supply only has DNP link and capacitors',
          set(nets['RF_3V3']) == {'J605.1','R611.2','C621.1','C622.1'}, nets['RF_3V3'])
    for n,p in {'USB_HS_DM':['J802.2','U701.48'], 'USB_HS_DP':['J802.3','U701.49'],
                'USB_VBUS':['U801.1','J802.1'], 'GND':['U801.2','J802.4'],
                '+5V':['U801.5'], 'USB_VBUS_EN':['U801.4','U701.18'],
                'USB_OC_N':['U801.3','U701.17']}.items():
        net(n,p)
    passive('R811',100000,'USB_VBUS_EN','GND')
    return {'method':'Independent physical TEL path assertions; logical switch state from JSON; no MCU execution',
            'interpretation':'Includes expected missing interfaces and DNP links; passing is not board readiness',
            'passed':sum(c['passed'] for c in checks),'failed':sum(not c['passed'] for c in checks),
            'checks':checks,'hardware_communication':'NOT_TESTED','hardware_flashing':'NOT_TESTED'}


def op_control(name, vectors):
    return ['.control','op','set wr_vecnames','set wr_singlescale','set numdgt=12',
            f'wrdata {name}.dat '+ ' '.join(vectors),'quit','.endc','.end']


def reset_dc(values):
    lines = ['C5 reset passive sensitivity; internal pullups and tolerances are ASSUMPTIONS','Vdd vdd 0 3.3']
    cases, vectors = [], []
    for extra in [None,4700,2200]:
        corners = [(0,0,0)] + list(itertools.product([-1,1],[-1,1],[-1,1] if extra else [0]))
        for s_ext,s_down,s_internal in corners:
            i = len(cases)
            rup = numeric(values['R735'])*(1+.05*s_ext)
            rdown = numeric(values['R736'])*(1+.05*s_down)
            rint = extra*(1+.05*s_internal) if extra else None
            effective = 1/(1/rup+(1/rint if rint else 0))
            predicted = 3.3*rdown/(rdown+effective)
            lines += [f'Rext{i} vdd e{i} {rup:.12g}',f'Rdown{i} e{i} 0 {rdown:.12g}']
            if rint:
                lines += [f'Rinternal{i} vdd e{i} {rint:.12g}']
            cases.append({'index':i,'assumed_extra_pullup_nominal_ohm':extra,
                          'assumed_tolerance_signs':[s_ext,s_down,s_internal],
                          'external_pullup_ohm':rup,'reset_series_ohm':rdown,'assumed_extra_pullup_ohm':rint,
                          'analytic_v':predicted,'reset_low_max_v':.825,
                          'reset_low_condition':predicted <= .825,'margin_v':.825-predicted})
            vectors.append(f'v(e{i})')
    return '\n'.join(lines+op_control('c5-reset-dc',vectors))+'\n', cases


def reset_transient(values):
    lines = ['C5 reset passive RC sensitivity; 1uF internal capacitance is ASSUMED',
             'Vdd vdd 0 3.3','Vbutton ctrl 0 PULSE(0 1 10m 1n 1n 10m 1)',
             '.model button SW(Ron=0.01 Roff=1e12 Vt=0.5 Vh=0)', '.options reltol=1e-6']
    for i,extra in enumerate([None,4700,2200]):
        lines += [f'Rext{i} vdd e{i} {numeric(values["R735"]):.12g}',
                  f'Rdown{i} e{i} s{i} {numeric(values["R736"]):.12g}',
                  f'Sbutton{i} s{i} 0 ctrl 0 button',f'Cinternal{i} e{i} 0 1u']
        if extra:
            lines += [f'Rinternal{i} vdd e{i} {extra}']
    lines += ['.control','tran 10u 60m 0 10u','set wr_vecnames','set wr_singlescale','set numdgt=12']
    lines += [f'meas tran low{i} FIND v(e{i}) AT=19.9m' for i in range(3)]
    lines += ['wrdata c5-reset-transient.dat v(e0) v(e1) v(e2) v(ctrl)','quit','.endc','.end']
    return '\n'.join(lines)+'\n'


def rs485_idle():
    lines = ['RS485 passive terminated idle sensitivity; no driver, receiver, cable or protocol model',
             'Vdd vdd 0 3.3','Vcommon cm 0 1.65']
    cases,vectors = [],[]
    for term,bias in itertools.product([120,60],[None,10000,680]):
        i=len(cases)
        lines += [f'Rt{i} a{i} b{i} {term}',f'RcmA{i} a{i} cm 1e9',f'RcmB{i} b{i} cm 1e9']
        if bias:
            lines += [f'Rup{i} vdd a{i} {bias}',f'Rdn{i} b{i} 0 {bias}']
        cases.append({'index':i,'assumed_total_termination_ohm':term,'assumed_bias_each_ohm':bias,
                      'analytic_differential_v':3.3*term/(2*bias+term) if bias else 0,
                      'notes':'Bias resistors are hypothetical, not fitted; 1G common-mode anchors only prevent floating nodes'})
        vectors.extend([f'v(a{i})',f'v(b{i})'])
    return '\n'.join(lines+op_control('rs485-idle',vectors))+'\n',cases


def read_data(path):
    lines=path.read_text().splitlines()
    return [[float(v) for v in line.split()] for line in lines[1:] if line.strip()]


def crossing(rows,col,level,start,end,rising):
    for previous,current in zip(rows,rows[1:]):
        if not start <= previous[0] <= current[0] <= end:
            continue
        a,b=previous[col],current[col]
        if (a < level <= b) if rising else (a > level >= b):
            return previous[0]+(current[0]-previous[0])*(level-a)/(b-a)
    return None


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tel',type=Path,default=ROOT/'design/无人船_整板_RevF.tel')
    parser.add_argument('--ngspice',type=Path,default=None)
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    stamp=datetime.now(timezone(timedelta(hours=8)))
    out=(args.out or ROOT/'仿真/communications-runs'/stamp.strftime('%Y%m%d-%H%M%S')).resolve()
    out.mkdir(parents=True,exist_ok=True)
    snapshot=out/'input-RevF.tel'
    shutil.copyfile(args.tel,snapshot)
    boardpath=ROOT/'design/无人船_整板_原理图连接表.json'
    shutil.copyfile(boardpath,out/'input-board.json')
    values,nets,pins=parse_tel(snapshot)
    result=audit(values,nets,pins,json.loads(boardpath.read_text(encoding='utf-8-sig')))
    dump(out/'connectivity-audit.json',result)
    if result['failed']:
        raise RuntimeError(f"{result['failed']} path assertions failed; inspect connectivity-audit.json")
    exe=find_ngspice(args.ngspice)
    version=subprocess.check_output([str(exe),'--version'],text=True,errors='replace')
    if 'ngspice-47' not in version:
        raise RuntimeError('This runner requires ngspice 47')
    (out/'engine-version.txt').write_text(version,encoding='utf-8')
    init_directory(out,exe)
    dc,dc_cases=reset_dc(values)
    idle,idle_cases=rs485_idle()
    decks={'c5-reset-dc':dc,'c5-reset-transient':reset_transient(values),'rs485-idle':idle}
    runs={}
    for name,deck in decks.items():
        (out/(name+'.cir')).write_text(deck,encoding='ascii')
        runs[name]=simulate(exe,out,name,required=['low0','low1','low2'] if name=='c5-reset-transient' else [])
    if any(r['status'] != 'passed' for r in runs.values()):
        dump(out/'failed-simulations.json',runs)
        raise RuntimeError('A SPICE run failed')
    row=read_data(out/'c5-reset-dc.dat')[0]
    for case in dc_cases:
        measured=row[case['index']+1]
        case['ngspice_v']=measured
        case['error_v']=abs(measured-case['analytic_v'])
        if not math.isfinite(measured) or case['error_v'] > 1e-8:
            raise RuntimeError('Reset DC analytical mismatch')
    row=read_data(out/'rs485-idle.dat')[0]
    for case in idle_cases:
        i=case['index']
        measured=row[2*i+1]-row[2*i+2]
        case['ngspice_differential_v']=measured
        case['above_200mv']=measured > .2
        case['error_v']=abs(measured-case['analytic_differential_v'])
        if not math.isfinite(measured) or case['error_v'] > 1e-7:
            raise RuntimeError('RS485 analytical mismatch')
    rows=read_data(out/'c5-reset-transient.dat')
    transient=[]
    for i,extra in enumerate([None,4700,2200]):
        low=crossing(rows,i+1,.825,.01,.02,False)
        high=crossing(rows,i+1,2.475,.02,.06,True)
        low_end=crossing(rows,i+1,.825,.02,.06,True)
        low_duration=low_end-low if low is not None and low_end is not None else 0.0
        effective=1/(1/numeric(values['R735'])+(1/extra if extra else 0))
        down=numeric(values['R736'])+.01
        tau_down=1e-6/(1/effective+1/down)
        low_ss=3.3*down/(effective+down)
        expected_low=tau_down*math.log((3.3-low_ss)/(.825-low_ss)) if low_ss < .825 else None
        low_at_release=low_ss+(3.3-low_ss)*math.exp(-.01/tau_down)
        expected_high=effective*1e-6*math.log((3.3-low_at_release)/(3.3-2.475))
        if (low is None) != (expected_low is None) or high is None:
            raise RuntimeError('RC threshold crossing mismatch')
        if low is not None and abs(low-.01-expected_low) > 2e-6:
            raise RuntimeError('RC low crossing analytical mismatch')
        if abs(high-.02-expected_high) > 2e-6:
            raise RuntimeError('RC high crossing analytical mismatch')
        expected_low_end=effective*1e-6*math.log((3.3-low_at_release)/(3.3-.825)) if low is not None else None
        if low is not None and (low_end is None or abs(low_end-.02-expected_low_end) > 2e-6):
            raise RuntimeError('RC valid-low duration analytical mismatch')
        transient.append({'assumed_extra_pullup_ohm':extra,'assumed_capacitance_f':1e-6,
                          'button_on_s':.01,'button_off_s':.02,
                          'low_threshold_crossing_s':low,'high_threshold_crossing_s':high,
                          'valid_low_end_s':low_end,'continuous_valid_low_s':low_duration,
                          'required_valid_low_s':50e-6,
                          'reset_cycle_valid_in_model':low is not None and low_duration >= 50e-6 and high is not None,
                          'reset_cycle_scope':'EN passive voltage/duration only; no straps, GPIO54 driver, switch bounce or ROM',
                          'delay_to_low_s':low-.01 if low is not None else None,
                          'delay_to_high_s':high-.02,'analytic_delay_to_low_s':expected_low,
                          'analytic_delay_to_high_s':expected_high,
                          'low_before_release_v':runs['c5-reset-transient']['measurements'][f'low{i}']})
    summary={'time_asia_shanghai':stamp.isoformat(),'source_tel':relative_source(args.tel),
             'tel_sha256':sha(snapshot),'board_sha256':sha(boardpath),'script_sha256':sha(Path(__file__)),
             'connectivity_assertions':{'passed':result['passed'],'failed':result['failed']},
             'simulation_execution':'passed','analytical_crosschecks':'passed',
             'electrical_readiness':'UNDETERMINED: real module internals, supply and switch behavior not verified',
             'reset_condition_summary':{
                 'dc_low_condition_passed':sum(c['reset_low_condition'] for c in dc_cases),
                 'dc_low_condition_failed':sum(not c['reset_low_condition'] for c in dc_cases),
                 'transient_en_cycle_passed':sum(c['reset_cycle_valid_in_model'] for c in transient),
                 'transient_en_cycle_failed':sum(not c['reset_cycle_valid_in_model'] for c in transient)},
             'model_scope':'Passive-network electrical sensitivity only; no MCU/ROM/packet/firmware execution',
             'assumptions':['C5 P4 GPIO54 is high impedance during stable SERVICE; not verified on hardware',
                            'Additional module pullups none/4.7k/2.2k and 1uF capacitor are scenarios, not measured BOM',
                            'Resistor +/-5% corners are stress assumptions, not component tolerance specifications',
                            'Ideal 3.3V rail, idealized button, no bounce or switch transition model',
                            'RS485 terminations/bias are scenarios; receiver loading, cable, noise and leakage omitted'],
             'runs':runs,'reset_dc_cases':dc_cases,'reset_transient_cases':transient,'rs485_idle_cases':idle_cases,
             'hardware_rom_sync':'NOT_TESTED','hardware_flash_write_verify':'NOT_TESTED',
             'hardware_packet_communication':'NOT_TESTED'}
    dump(out/'summary.json',summary)
    print(json.dumps({'out':str(out),'audit':summary['connectivity_assertions'],
                      'reset_dc_cases':len(dc_cases),'rs485_idle_cases':len(idle_cases),
                      'reset_conditions':summary['reset_condition_summary'],
                      'status':'PASS: execution and equations only; HARDWARE NOT TESTED'},ensure_ascii=False))


if __name__ == '__main__':
    main()
