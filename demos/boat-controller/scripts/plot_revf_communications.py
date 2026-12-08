"""Validate and plot saved passive-network communication simulations."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runs', type=Path, required=True)
    parser.add_argument('--library-dir', type=Path)
    args = parser.parse_args()
    if args.library_dir:
        sys.path.insert(0, str(args.library_dir.resolve()))
    import numpy as np
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib import pyplot as plt, font_manager

    root = args.runs.resolve()
    summary = json.loads((root / 'summary.json').read_text(encoding='utf-8-sig'))
    expected = {
        'c5-reset-dc': ['v(vdd)'] + [f'v(e{i})' for i in range(23)],
        'c5-reset-transient': ['time', 'v(e0)', 'v(e1)', 'v(e2)', 'v(ctrl)'],
        'rs485-idle': ['v(vdd)'] + [v for i in range(6) for v in [f'v(a{i})', f'v(b{i})']],
    }
    validation, loaded = {}, {}
    for name, columns in expected.items():
        path = root / (name + '.dat')
        header = path.read_text(encoding='ascii').splitlines()[0].split()
        data = np.loadtxt(path, skiprows=1, ndmin=2)
        # ngspice OP's scale vector can be named differently across circuit orderings.
        if header[1:] != columns[1:] or data.shape[1] != len(columns):
            raise ValueError(f'Unexpected waveform columns: {name}: {header}')
        if not np.isfinite(data).all():
            raise ValueError(f'Non-finite waveform: {name}')
        if name == 'c5-reset-transient':
            if header[0] != 'time' or len(data) < 6000 or not (np.diff(data[:, 0]) > 0).all():
                raise ValueError('Incomplete or non-monotonic transient time scale')
            if abs(data[0, 0]) > 1e-12 or abs(data[-1, 0] - .06) > 1e-12:
                raise ValueError('Expected a complete 0 to 60 ms transient')
            if (data[:, 1:4] < -.001).any() or (data[:, 1:4] > 3.301).any():
                raise ValueError('Reset voltage outside passive rail bounds')
            if (data[:, 4] < -.001).any() or (data[:, 4] > 1.001).any():
                raise ValueError('Button-control waveform out of bounds')
        elif len(data) != 1:
            raise ValueError(f'Expected one operating point: {name}')
        validation[name] = {
            'rows': len(data), 'columns': header, 'finite': True,
            'scale_start': float(data[0, 0]), 'scale_end': float(data[-1, 0]),
            'signal_minima': dict(zip(header[1:], map(float, data[:, 1:].min(axis=0)))),
            'signal_maxima': dict(zip(header[1:], map(float, data[:, 1:].max(axis=0)))),
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        loaded[name] = data
    (root / 'waveform-validation.json').write_text(
        json.dumps({'status': 'passed', 'waveforms': validation}, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8')

    font = Path('C:/Windows/Fonts/msyh.ttc')
    if font.exists():
        font_manager.fontManager.addfont(font)
    plt.rcParams.update({'font.family': font_manager.FontProperties(fname=font).get_name() if font.exists() else 'sans-serif', 'axes.unicode_minus': False,
                         'font.size': 11, 'axes.spines.top': False, 'axes.spines.right': False})
    colors = ['#2563eb', '#d97706', '#dc2626']
    labels = ['无额外上拉', '假设额外 4.7 kΩ', '假设额外 2.2 kΩ']
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 8.3), gridspec_kw={'height_ratios': [1.4, 1]})
    fig.suptitle('C5 手动复位：额外上拉会减小复位低电平余量', fontsize=17, x=.08, ha='left')
    data = loaded['c5-reset-transient']
    for i, label in enumerate(labels):
        ax1.plot(data[:, 0] * 1000, data[:, i + 1], label=label, color=colors[i], lw=2)
    ax1.axvspan(10, 20, color='#cbd5e1', alpha=.45, label='按键按下（10–20 ms）')
    ax1.axhline(.825, color='#991b1b', ls='--', lw=1)
    ax1.axhline(2.475, color='#475569', ls='--', lw=1)
    ax1.text(59, .87, '复位低电平上限 0.825 V', ha='right', color='#991b1b', fontsize=10)
    ax1.text(59, 2.52, '释放高电平下限 2.475 V', ha='right', color='#475569', fontsize=10)
    ax1.set(xlim=(0, 60), ylim=(0, 3.6), xlabel='时间 / ms', ylabel='C5_EN / V',
            title='瞬态：假设 EN 电容为 1 µF，P4 GPIO54 在稳定 SERVICE 下为高阻')
    ax1.legend(ncol=2, loc='lower right', fontsize=9)
    ax1.grid(alpha=.18)

    for i, extra in enumerate([None, 4700, 2200]):
        cases = [c for c in summary['reset_dc_cases'] if c['assumed_extra_pullup_nominal_ohm'] == extra]
        nominal = next(c['ngspice_v'] for c in cases if c['assumed_tolerance_signs'] == [0, 0, 0])
        low, high = min(c['ngspice_v'] for c in cases), max(c['ngspice_v'] for c in cases)
        ax2.errorbar(i, nominal, yerr=[[nominal - low], [high - nominal]], fmt='o',
                     color=colors[i], capsize=10, markersize=8, lw=3)
        ax2.text(i + .08, nominal, f'{nominal:.3f} V\n范围 {low:.3f}–{high:.3f} V', va='center', fontsize=10,
                 bbox={'facecolor': 'white', 'edgecolor': 'none', 'pad': 1.5})
    ax2.axhline(.825, color='#991b1b', ls='--', lw=1)
    ax2.text(-.38, .86, '0.825 V 上限', color='#991b1b', fontsize=10)
    ax2.set(xticks=range(3), xticklabels=labels, xlim=(-.45, 2.95), ylim=(0, 1.45),
            ylabel='按键持续按下时 C5_EN / V', title='直流：圆点为标称值；误差线为假设 ±5% 阻值角点')
    ax2.grid(axis='y', alpha=.18)
    fig.text(.08, .025, 'ngspice 47 · 3.3 V 理想电源 · 外部 R735=10 kΩ、R736=1 kΩ\n'
             '模块内部上拉、电容和阻值容差均为假设；没有 MCU、ROM、固件或实板烧录验证。',
             fontsize=10, color='#475569')
    fig.subplots_adjust(left=.09, right=.96, top=.89, bottom=.14, hspace=.55)
    fig.savefig(root / 'c5-reset-sensitivity.png', dpi=160)
    plt.close(fig)
    print(json.dumps({'status': 'passed', 'waveform_rows': {k: v['rows'] for k, v in validation.items()},
                      'plot': str(root / 'c5-reset-sensitivity.png')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
