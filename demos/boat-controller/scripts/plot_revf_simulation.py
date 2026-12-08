"""Plot saved RevF ngspice results and validate the exported waveform data."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--library-dir", type=Path, help="Optional directory containing matplotlib and numpy")
    args = parser.parse_args()
    if args.library_dir:
        sys.path.insert(0, str(args.library_dir.resolve()))

    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt, font_manager
    import numpy as np

    root = args.runs.resolve()
    result = json.loads((root / "results.json").read_text(encoding="utf-8"))
    font = Path("C:/Windows/Fonts/msyh.ttc")
    if font.exists():
        font_manager.fontManager.addfont(font)
        plt.rcParams["font.family"] = font_manager.FontProperties(fname=font).get_name()
    plt.rcParams.update({
        "font.size": 10, "axes.titlesize": 13, "axes.titleweight": "bold",
        "axes.titlecolor": "#162f40", "axes.labelcolor": "#364e5e",
        "axes.edgecolor": "#a8b7c2", "xtick.color": "#526978", "ytick.color": "#526978",
        "grid.color": "#dce5ec", "legend.frameon": False,
        "axes.unicode_minus": False, "figure.facecolor": "#f7fafc", "savefig.facecolor": "#f7fafc",
    })
    blue, green, red, purple = "#1969ab", "#008570", "#c25740", "#8464ad"
    loaded, validation = {}, {}
    for key, run in result["runs"].items():
        if run["status"] != "passed":
            raise ValueError(f"Incomplete run: {key}")
        path = root / (key + ".dat")
        data = np.atleast_2d(np.loadtxt(path, skiprows=1))
        header = path.open(encoding="utf-8").readline().split()
        if data.shape[1] != len(header) or not np.isfinite(data).all():
            raise ValueError(f"Invalid waveform data: {key}")
        if not np.all(np.diff(data[:, 0]) >= 0):
            raise ValueError(f"Non-monotonic scale: {key}")
        expected_end = (42 if "dc-sweep" in key else None if "dc-corners" in key
                        else .5 if "adc-startup" in key else .035 if "u902" in key else .025)
        if expected_end is not None and not np.isclose(data[-1, 0], expected_end, rtol=0, atol=1e-9):
            raise ValueError(f"Incomplete waveform: {key}")
        loaded[key] = data
        validation[key] = {"rows": len(data), "columns": len(header), "finite": True,
                           "scale_start": float(data[0, 0]), "scale_end": float(data[-1, 0]),
                           "minima": dict(zip(header[1:], map(float, data[:, 1:].min(axis=0)))),
                           "maxima": dict(zip(header[1:], map(float, data[:, 1:].max(axis=0))))}

    fig, axes = plt.subplots(3, 2, figsize=(15.6, 12.3))
    fig.subplots_adjust(left=.065, right=.975, bottom=.07, top=.90, wspace=.19, hspace=.44)
    fig.suptitle("无人船 RevF · 仿真复跑与分压修正对比", x=.065, ha="left", y=.973,
                 fontsize=23, weight="bold", color="#162f40")
    fig.text(.065, .935, result['time_asia_shanghai'][:10] + " 复跑 · 模型基线 2026-11-19  |  ngspice 47  |  42 V 仅为独立采样前端测试点",
             color="#526978", fontsize=11)

    p = loaded["updated/sct2650-dual-average"]
    t = p[:, 0] * 1000
    ax = axes[0, 0]
    ax.plot(t, p[:, 4], color=green, lw=2.4, label="+5V_SERVO")
    ax.plot(t, p[:, 3], color=blue, lw=1.6, ls="--", label="+5V")
    ax.set(title="两路 5 V 上电 · 电池输入 24 V", xlim=(0, 25), ylim=(0, 5.6))
    ax.text(7, 3.1, "稳态：5.00688 V\n逻辑负载约 0.5 A", color="#364e5e", fontsize=11)
    ax.legend(loc="lower right")

    ax = axes[0, 1]
    ax.plot(t, p[:, 4], color=green, lw=1.7, label="+5V_SERVO")
    ax.axvspan(10.05, 17, color=green, alpha=.07, label="约 3 A 负载")
    step_mask = (t >= 10) & (t <= 17)
    recovery_mask = (t >= 17) & (t <= 20)
    imin = np.flatnonzero(step_mask)[np.argmin(p[step_mask, 4])]
    imax = np.flatnonzero(recovery_mask)[np.argmax(p[recovery_mask, 4])]
    ax.scatter(t[[imin, imax]], p[[imin, imax], 4], color=green, s=22, zorder=5)
    ax.annotate("最低 4.93072 V", (t[imin], p[imin, 4]), (11, 4.919), color=green,
                arrowprops={"arrowstyle": "-", "color": green})
    ax.annotate("最高 5.08322 V", (t[imax], p[imax, 4]), (14.8, 5.098), color=green,
                arrowprops={"arrowstyle": "-", "color": green})
    ax.set(title="舵机电源负载阶跃 · 约 0.5 → 3 A", xlim=(9.4, 20), ylim=(4.90, 5.12))
    ax.legend(loc="lower right", fontsize=9)

    r = loaded["updated/u902-reset-behavior"]
    ax = axes[1, 0]
    for col, color, label, style in [(2, blue, "+3V3", "-"), (3, purple, "PGOOD_3V3", "--"),
                                     (4, red, "NRST", "-"), (5, green, "P4_EN", "-")]:
        ax.plot(r[:, 0] * 1000, r[:, col], color=color, label=label, ls=style, lw=1.7)
    ax.set(title="3.3 V 与复位 · 独立时序行为模型", xlim=(0, 30), ylim=(0, 3.65))
    ax.text(12, 1.15, "NRST 达 2.31 V：4.574 ms\nP4_EN 达 2.475 V：17.373 ms",
            fontsize=9.5, color="#364e5e")
    ax.legend(loc="lower right", ncols=2, fontsize=9)

    old, new = loaded["baseline/adc-startup"], loaded["updated/adc-startup"]
    ax = axes[1, 1]
    ax.plot(old[:, 0] * 1000, old[:, 4], color=red, ls="--", lw=1.7, label="原分压：2 × 49.9 kΩ")
    ax.plot(new[:, 0] * 1000, new[:, 4], color=blue, lw=2, label="当前分压：2 × 68.1 kΩ")
    ax.axhline(3.3, color="#6b7c8a", ls=":", lw=1.3, label="3.3 V 量程参考")
    for x in [300, 370, 430]:
        ax.axvline(x, color="#bdc9d1", lw=.7, zorder=0)
    ax.text(323, .42, "36 V", ha="center", fontsize=9)
    ax.text(397, .42, "42 V", ha="center", fontsize=9)
    ax.text(250, .42, "24 V", ha="center", fontsize=9)
    ax.text(443, .95, "3V3\n掉电", fontsize=9, color="#526978")
    ax.annotate("2.60409 V", (414, 2.60409), (420, 2.25), color=blue, fontsize=10,
                arrowprops={"arrowstyle": "-", "color": blue})
    ax.set(title="BAT_ADC · 205.86 ms 使能，430 ms 开始掉电", xlim=(0, 500), ylim=(-.12, 4.4))
    ax.legend(loc="upper left", fontsize=9)

    ax = axes[2, 0]
    ax.plot(old[:, 0] * 1000, old[:, 5], color=red, ls="--", lw=1.7, label="原分压 BAT_DIV")
    ax.plot(new[:, 0] * 1000, new[:, 5], color=blue, lw=2, label="当前分压 BAT_DIV")
    ax.axhline(3.6, color="#6b7c8a", ls=":", lw=1.3, label="TMUX 断电信号范围上限 3.6 V")
    ax.axvspan(430.1, 500, color=purple, alpha=.06)
    ax.text(444, 4.02, "VDD = 0 V", color=purple, fontsize=9)
    ax.annotate("关断后 2.87278 V", (480, 2.87278), (440, 3.12), fontsize=10, color=blue,
                arrowprops={"arrowstyle": "-", "color": blue})
    ax.set(title="42 V 测试点 · 模拟开关关断前后", xlim=(365, 500), ylim=(2.45, 4.35))
    ax.legend(loc="upper left", fontsize=9)

    d = loaded["updated/adc-dc-sweep"]
    c = result["corners"]
    ax = axes[2, 1]
    ax.plot(d[:, 0], d[:, 1], color=blue, lw=2, label="当前 BAT_ADC · 开关导通")
    ax.axhline(3.3, color="#6b7c8a", ls=":", lw=1.3, label="3.3 V 量程参考")
    ax.errorbar([42], [(c["adc_min_v"] + c["adc_max_v"]) / 2],
                yerr=[(c["adc_max_v"] - c["adc_min_v"]) / 2], fmt="o", color=green,
                markersize=5, capsize=5, label="42 V / 128 组参数组合")
    ax.text(3, 2.0, "42 V 角点范围\nBAT_ADC：2.59910～2.60907 V\n关断 BAT_DIV：2.84881～2.89678 V",
            fontsize=10, color="#364e5e", linespacing=1.65)
    ax.set(title="采样前端 DC 扫描 · 电阻公差与漏电预算", xlim=(0, 44), ylim=(0, 3.8))
    ax.legend(loc="upper left", fontsize=9, frameon=True, facecolor="white", edgecolor="none", framealpha=.95)

    for ax in axes.flat:
        ax.set(xlabel="时间 (ms)", ylabel="电压 (V)")
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(alpha=.8)
        ax.set_axisbelow(True)
    axes[2, 1].set_xlabel("BAT_SENSE_PROTECTED (V)")
    fig.text(.065, .018, "模型边界：未验证开关纹波、环路裕量、快速掉电注入及整板启动；TI 原厂模型未随demo分发，历史尝试超时。",
             fontsize=10, color="#526978")
    target = root / "RevF-复跑波形对比.png"
    fig.savefig(target, dpi=170)
    plt.close(fig)
    (root / "waveform-validation.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"plot": str(target), "validated_waveforms": len(validation)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
