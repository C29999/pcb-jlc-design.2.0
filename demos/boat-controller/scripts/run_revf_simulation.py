"""Reproduce the recovered RevF ngspice decks and apply values from a TEL snapshot.

No hardware design files are changed. Behavioral models are not silicon validation.
Python's standard library suffices; plotting is a separate optional step.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone, timedelta
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "仿真/models-original-20261119"
def find_ngspice(value=None):
    selected = str(value) if value else os.environ.get("NGSPICE_EXE")
    selected = selected or shutil.which("ngspice") or shutil.which("ngspice_con")
    if not selected:
        raise FileNotFoundError("Install ngspice 47; use --ngspice, NGSPICE_EXE or PATH")
    resolved = Path(shutil.which(selected) or selected).expanduser().resolve()
    if not resolved.is_file():
        raise FileNotFoundError("ngspice executable does not exist: " + str(resolved))
    return resolved


def relative_source(path):
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return Path(path).name

DECKS = ["sct2650-dual-average", "u902-reset-behavior", "adc-startup"]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def parse_tel(path):
    text = path.read_text(encoding="utf-8-sig")
    packages, nets_part = text.split("$NETS", 1)
    values = dict((ref, value) for value, ref in re.findall(r"! '([^']*)' ; (\w+)", packages))
    nets = {}
    pins = {}
    for match in re.finditer(r"^'([^']+)'\s*;\s*([^']*)", nets_part.split("$SCHEDULE")[0], re.M):
        name, entries = match.groups()
        nets[name] = entries.replace(",", " ").split()
        for entry in nets[name]:
            if entry in pins:
                raise ValueError(f"Duplicate pin {entry}")
            ref = entry.split(".")[0]
            if ref not in values:
                raise ValueError(f"Undefined component {ref}")
            pins[entry] = name
    if not values or not nets:
        raise ValueError("Empty TEL parse")
    return values, nets, pins


def numeric(value):
    m = re.match(r"(\d+(?:\.\d+)?)\s*([kMunpµμ]?)", value)
    if not m:
        raise ValueError(value)
    return float(m[1]) * {"": 1, "k": 1e3, "M": 1e6, "u": 1e-6,
                          "µ": 1e-6, "μ": 1e-6, "n": 1e-9, "p": 1e-12}[m[2]]


def validate_model_mapping(values, pins):
    # All external passives represented individually or in lumped banks in the
    # recovered decks. The controller internals remain the recovered approximations.
    expected = {}
    def add(ref, value, a, b):
        expected[ref] = (value, a, b)
    for ref, value, a, b in [
        ("R301",68100,"BAT_SENSE_PROTECTED","BAT_DIV_HI"),
        ("R307",68100,"BAT_DIV_HI","BAT_DIV"),
        ("R302",10000,"BAT_DIV","GND"), ("C301",1e-7,"BAT_DIV","GND"),
        ("R303",1000,"BAT_SW","BAT_ADC_LINK"), ("R304",0,"BAT_ADC_LINK","BAT_ADC"),
        ("R305",100000,"BAT_ADC","GND"), ("R306",100000,"BAT_SENSE_EN","GND"),
        ("R102",10000,"+3V3","NRST"), ("C113",1e-7,"NRST","GND"),
        ("R701",10000,"+3V3","P4_EN"), ("C705",1e-6,"P4_EN","GND"),
        ("C912",3.3e-9,"BUCK33_SS","GND"), ("C911",22e-6,"+3V3","GND"),
        ("L902",2.2e-6,"BUCK33_SW","+3V3"), ("R907",100000,"+3V3","PGOOD_3V3"),
        ("C901",47e-6,"BAT_SENSE_PROTECTED","GND"),
        ("C902",10e-6,"BAT_SENSE_PROTECTED","GND"),
        ("C903",1e-7,"BAT_SENSE_PROTECTED","GND"),
        ("C921",10e-6,"BAT_SENSE_PROTECTED","GND"),
        ("C922",1e-7,"BAT_SENSE_PROTECTED","GND"),
        ("C909",10e-6,"+5V","GND"), ("C910",1e-7,"+5V","GND"),
        ("C811",1e-6,"+5V","GND"), ("C407",1e-7,"+5V_SERVO","GND"),
        ("C408",1e-7,"+5V_SERVO","GND"),
    ]:
        add(ref,value,a,b)
    for prefix, output, inductor, top, bottom, rc, cc, caps in [
        ("BUCK5","+5V","L901","R905","R906","R904","C907",["C905","C906","C913","C914"]),
        ("SERVO5","+5V_SERVO","L903","R922","R923","R924","C928",["C924","C925","C926","C927"]),
    ]:
        add(inductor,7.8e-6,prefix+"_SW",output)
        add(top,53600,output,prefix+"_FB")
        add(bottom,10200,prefix+"_FB","GND")
        add(rc,33200,prefix+"_COMP",prefix+"_COMP_RC")
        add(cc,3.3e-9,prefix+"_COMP_RC","GND")
        for ref in caps:
            add(ref,47e-6,output,"GND")
    for ref, (value, a, b) in expected.items():
        if not math.isclose(numeric(values[ref]), value, rel_tol=1e-9) or "DNP" in values[ref]:
            raise ValueError(f"Model value/assembly mismatch: {ref}: {values[ref]}")
        if (pins[ref+".1"], pins[ref+".2"]) != (a,b):
            raise ValueError(f"Model connection mismatch: {ref}")
    for pin, net in {"U303.1":"GND","U303.2":"BAT_SENSE_EN","U303.3":"+3V3",
                     "U301.1":"BAT_SENSE_EN","U301.2":"BAT_DIV","U301.3":"BAT_SW",
                     "U301.14":"+3V3","U1.15":"BAT_ADC"}.items():
        if pins[pin] != net:
            raise ValueError(f"Model pin mismatch: {pin}")
    for ref, value in {"U901":"SCT2650STER","U903":"SCT2650STER","U902":"TPS62132RGT",
                       "U301":"TMUX1511PWR","U303":"TLV809EA29DBZR"}.items():
        if values[ref] != value:
            raise ValueError(f"Part mismatch: {ref}")
    for ref in ["C908","C929"]:
        if "DNP" not in values[ref]:
            raise ValueError(f"Model omits fitted compensation capacitor {ref}")
    return {ref: {"value": values[ref], "pin1": a, "pin2": b} for ref, (_,a,b) in expected.items()}


def read_measures(text):
    return {key: float(value) for key,value in re.findall(
        r"^([a-z][a-z0-9_]*)\s*=\s*([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)", text, re.M)}


def init_directory(directory, executable):
    directory.mkdir(parents=True, exist_ok=True)
    library = executable.parent.parent / "lib/ngspice"
    lines = ["set ngbehavior=ps"]
    for name in ["analog","digital","spice2poly","xtradev","xtraevt","table","tlines"]:
        model = library / (name+".cm")
        if model.exists():
            # This Windows build requires absolute unquoted paths for code models.
            if any(c.isspace() for c in model.as_posix()):
                raise ValueError("Use an ngspice installation path without spaces")
            (directory/(name+".cm")).unlink(missing_ok=True)
            lines.append("codemodel "+model.as_posix())
    (directory/".spiceinit").write_text("\n".join(lines)+"\n", encoding="ascii")


def simulate(executable, directory, name, timeout=60, required=()):
    # Remove only this runner's prior generated outputs to prevent stale success.
    for suffix in [".dat", ".log", ".console.log"]:
        (directory/(name+suffix)).unlink(missing_ok=True)
    start = time.monotonic()
    log = directory/(name+".log")
    console = directory/(name+".console.log")
    timed_out = False
    with console.open("wb") as out:
        proc = subprocess.Popen([str(executable),"-b","-o",name+".log",name+".cir"],
                                cwd=directory, stdout=out, stderr=subprocess.STDOUT,
                                creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            proc.kill()
            code = proc.wait()
    body = log.read_text(encoding="utf-8",errors="replace") if log.exists() else ""
    measures = read_measures(body)
    errors = [line for line in body.splitlines() if re.search(r"error|timestep too small|simulation interrupted|failed",line,re.I)]
    success = not timed_out and code == 0 and "ngspice-47 done" in body and not errors
    success = success and all(key in measures and math.isfinite(measures[key]) for key in required)
    success = success and (directory/(name+".dat")).exists()
    result = {"status":"passed" if success else "timeout" if timed_out else "failed",
              "exit_code":code,"elapsed_s":round(time.monotonic()-start,3),
              "deck_sha256":sha(directory/(name+".cir")),"measurements":measures,"errors":errors,
              "log":log.name,"waveform":name+".dat" if success else None}
    print(f"{directory.name}/{name}: {result['status']} ({result['elapsed_s']} s)", flush=True)
    return result


def make_dc_deck(adc):
    sub = adc[adc.index(".subckt battery_adc"):adc.index(".ends battery_adc")+len(".ends battery_adc")]
    return """RevF updated ADC DC sweep, protected-side isolated test source
Vbat battery 0 0
V33 v33 0 3.3
Xadc battery v33 v33 bat_div bat_adc battery_adc
"""+sub+"""
.control
dc Vbat 0 42 0.6
set wr_vecnames
set wr_singlescale
wrdata adc-dc-sweep.dat v(bat_adc) v(bat_div)
quit
.endc
.end
"""


def make_corners(values):
    refs = ["R301","R307","R302","R303","R305"]
    for ref in refs:
        if not re.search(r"/\s*0\.1%",values[ref]):
            raise ValueError(f"Corner generator requires explicit 0.1% tolerance: {ref}")
    nominal = [numeric(values[ref]) for ref in refs]
    lines = ["RevF 42 V isolated ADC DC corners: 32 resistor corners x 2 Ron x 2 off leakage", "Vbat battery 0 42"]
    cases, vectors = [], []
    for signs,ron,leak in itertools.product(itertools.product([-1,1],repeat=5),[0,4.5],[-2e-6,2e-6]):
        i = len(cases)
        a,b,c,d,e = [v*(1+s*.001) for v,s in zip(nominal,signs)]
        # Separate on and powered-off circuits; off leakage is never injected into the on-state circuit.
        lines += [f"Rhi{i} battery hi{i} {a:.12g}",f"Rlo{i} hi{i} div{i} {b:.12g}",
                  f"Rbottom{i} div{i} 0 {c:.12g}",f"Rseries{i} div{i} adc{i} {d+ron:.12g}",
                  f"Rload{i} adc{i} 0 {e:.12g}",f"Roffhi{i} battery offhi{i} {a:.12g}",
                  f"Rofflo{i} offhi{i} off{i} {b:.12g}",f"Roffbottom{i} off{i} 0 {c:.12g}",
                  f"Ileak{i} 0 off{i} {leak:.12g}"]
        lower = 1/(1/c+1/(d+ron+e))
        adc = 42*lower/(a+b+lower)*e/(d+ron+e)
        off = 42*c/(a+b+c)+leak/(1/(a+b)+1/c)
        cases.append({"index":i,"resistor_signs":list(signs),"ron_ohm":ron,
                      "off_leakage_a":leak,"analytic_adc_v":adc,"analytic_off_v":off})
        vectors.extend([f"v(adc{i})",f"v(off{i})"])
    lines += [".control","op","set wr_vecnames","set wr_singlescale","set numdgt=12",
              "wrdata adc-dc-corners.dat "+" ".join(vectors),"quit",".endc",".end"]
    return "\n".join(lines)+"\n", cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tel",type=Path,default=ROOT/"design/无人船_整板_RevF.tel")
    parser.add_argument("--ngspice",type=Path,default=None)
    parser.add_argument("--out",type=Path)
    args = parser.parse_args()
    stamp = datetime.now(timezone(timedelta(hours=8)))
    out = (args.out or ROOT/"仿真/runs"/stamp.strftime("%Y%m%d-%H%M%S")).resolve()
    out.mkdir(parents=True,exist_ok=True)
    exe = find_ngspice(args.ngspice)
    if not exe.is_file():
        raise FileNotFoundError("Specify an installed ngspice with --ngspice or NGSPICE_EXE")
    snapshot = out/"input-RevF.tel"
    shutil.copyfile(args.tel,snapshot)
    values,nets,pins = parse_tel(snapshot)
    mapping = validate_model_mapping(values,pins)
    version = subprocess.check_output([str(exe),"--version"],text=True,errors="replace")
    if "ngspice-47" not in version:
        raise ValueError("This historical reproduction is validated for ngspice 47")
    (out/"engine-version.txt").write_text(version,encoding="utf-8")
    report = {"time_asia_shanghai":stamp.isoformat(),"source_tel":relative_source(args.tel),
              "tel_sha256":sha(snapshot),"project_tel_matches":sha(snapshot)==sha(ROOT/"design/无人船_整板_RevF.tel"),
              "executable":exe.name,"executable_sha256":sha(exe),"model_type":"Recovered behavioral/averaged decks; NOT whole-board or silicon validation",
              "netlist":{"components":len(values),"nets":len(nets),"endpoints":len(pins),
                         "dnp":sum("DNP" in v for v in values.values()),"duplicate_pins":0,"undefined_refs":0},
              "validated_model_passives":mapping,"runs":{},"baseline_comparison":{},
              "original_deck_hashes":{p.name:sha(p) for p in MODELS.glob("*.cir")}}
    required = {"sct2650-dual-average":["v5_normal","servo_step_min","servo_recover_max"],
                "u902-reset-behavior":["v33_at_8ms","nrst_reach_70pct","p4_en_reach_75pct"],
                "adc-startup":["adc_24","adc_36","adc_42","div_off_42","enable_rise"]}
    for label in ["baseline","updated"]:
        directory = out/label
        init_directory(directory,exe)
        for name in DECKS:
            content = (MODELS/(name+".cir")).read_text(encoding="utf-8")
            if label=="updated" and name=="adc-startup":
                content,n1 = re.subn(r"(?m)^(R301 battery div_hi) 49\.9k$",rf"\g<1> {numeric(values['R301']):g}",content)
                content,n2 = re.subn(r"(?m)^(R307 div_hi divider) 49\.9k$",rf"\g<1> {numeric(values['R307']):g}",content)
                if (n1,n2)!=(1,1):
                    raise ValueError("Original ADC deck unexpectedly changed")
            (directory/(name+".cir")).write_text(content,encoding="ascii")
            result = simulate(exe,directory,name,required=required[name])
            report["runs"][label+"/"+name] = result
            if result["status"] != "passed":
                dump(out/"results.json",report)
                raise RuntimeError(f"Required simulation failed: {label}/{name}")
            if label=="baseline":
                historical = read_measures((MODELS/"historical-logs"/(name+".log")).read_text(errors="replace"))
                errors = {key:result["measurements"][key]-value for key,value in historical.items()}
                matches = all(abs(errors[key])<=max(abs(historical[key])*1e-5,1e-8) for key in errors)
                report["baseline_comparison"][name] = {"matches":matches,"differences":errors}
                if not matches:
                    raise RuntimeError(f"Baseline differs from historical measurements: {name}")
    directory = out/"updated"
    adc = (directory/"adc-startup.cir").read_text()
    (directory/"adc-dc-sweep.cir").write_text(make_dc_deck(adc),encoding="ascii")
    report["runs"]["updated/adc-dc-sweep"] = simulate(exe,directory,"adc-dc-sweep")
    corner_deck,cases = make_corners(values)
    (directory/"adc-dc-corners.cir").write_text(corner_deck,encoding="ascii")
    report["runs"]["updated/adc-dc-corners"] = simulate(exe,directory,"adc-dc-corners")
    data = (directory/"adc-dc-corners.dat").read_text().splitlines()
    row = dict(zip(data[0].split(),map(float,data[1].split())))
    for case in cases:
        i=case["index"]
        case["spice_adc_v"] = row[f"v(adc{i})"]
        case["spice_off_v"] = row[f"v(off{i})"]
    max_error = max(abs(c[f"spice_{key}_v"]-c[f"analytic_{key}_v"]) for c in cases for key in ["adc","off"])
    report["corners"] = {"count":len(cases),"adc_min_v":min(c["spice_adc_v"] for c in cases),
                         "adc_max_v":max(c["spice_adc_v"] for c in cases),"off_min_v":min(c["spice_off_v"] for c in cases),
                         "off_max_v":max(c["spice_off_v"] for c in cases),"spice_vs_analytic_max_error_v":max_error}
    if max_error>1e-8 or report["corners"]["adc_max_v"]>=3.3 or report["corners"]["off_max_v"]>=3.6:
        raise RuntimeError("DC corner verification failed")
    dump(out/"adc-corners.json",cases)
    # Additional input cases use the same assumed loads and inherited average model.
    for voltage in [12.6,16.8,25.2]:
        name = "sct2650-input-"+str(voltage).replace(".","p")
        content = (directory/"sct2650-dual-average.cir").read_text()
        content = content.replace("PWL(0 0 1m 24 25m 24)",f"PWL(0 0 1m {voltage} 25m {voltage})")
        content = content.replace("sct2650-dual-average.dat",name+".dat")
        content = content.replace("RevF 24 V",f"RevF {voltage} V")
        (directory/(name+".cir")).write_text(content,encoding="ascii")
        report["runs"]["updated/"+name] = simulate(exe,directory,name,required=required[DECKS[0]])
    dump(out/"results.json",report)
    report["vendor_attempt"] = {"status":"not_included",
        "reason":"Original TI model not redistributed. Historical vendor run timed out; these behavioral runs do not validate it."}
    report["all_required_runs_passed"] = all(r["status"]=="passed" for r in report["runs"].values())
    report["design_tel_unchanged"] = sha(snapshot)==sha(args.tel)
    dump(out/"results.json",report)
    print(json.dumps({"output":str(out),"required_passed":report["all_required_runs_passed"],
                      "adc":report["runs"]["updated/adc-startup"]["measurements"],"corners":report["corners"],
                      "vendor_status":report["vendor_attempt"]["status"]},ensure_ascii=False,indent=2),flush=True)
    if not report["all_required_runs_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
