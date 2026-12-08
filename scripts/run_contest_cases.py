#!/usr/bin/env python3
"""Run three offline tool cases; never claim model or native EDA verification."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from reader_fixture import fixture, write_fixture


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def source_version():
    def git(*args):
        try:
            result = subprocess.run(
                ["git", "-C", str(ROOT), *args], capture_output=True,
                text=True, encoding="utf-8", errors="replace", timeout=10,
            )
            return result.stdout.strip() if result.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired):
            return None
    # Installed skills may live inside an unrelated Git repository.
    top = git("rev-parse", "--show-toplevel")
    if top is None or Path(top).resolve() != ROOT.resolve():
        return {"commit": None, "dirty": None}
    status = git("status", "--porcelain")
    return {"commit": git("rev-parse", "HEAD"), "dirty": bool(status) if status is not None else None}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def invoke(case_dir, report, label, script, arguments, expected_exit):
    argv = [sys.executable, "-X", "utf8", str(ROOT / "scripts" / script), *map(str, arguments)]
    result = subprocess.run(
        argv, cwd=case_dir, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=60,
    )
    log = case_dir / f"{label}.txt"
    log.write_text(result.stdout + "\nSTDERR:\n" + result.stderr, encoding="utf-8")
    # Keep portable command paths in public evidence; do not expose user directories.
    portable = []
    for token in argv[3:]:
        token = token.replace(str(case_dir), ".").replace(str(ROOT), "{repo}")
        portable.append(token)
    report["commands"].append({
        "argv": ["python", "-X", "utf8", *portable],
        "cwd": "case_directory",
        "exit_code": result.returncode,
        "expected_exit_code": expected_exit,
        "log": log.name,
    })
    require(result.returncode == expected_exit,
            f"{label}: expected exit {expected_exit}, got {result.returncode}; see {log.name}")


def case_01(directory, report):
    svg, data = write_fixture(directory / "input")
    before = (digest(svg), digest(data))
    site = directory / "site"
    invoke(directory, report, "build", "build_html_schematic.py",
           ["--svg", svg, "--data", data, "--out", site / "schematic.html"], 0)
    check = read_json(site / "schematic-delivery-check.json")
    html = (site / "schematic.html").read_text(encoding="utf-8")
    require(check["status"] == "passed" and not check["errors"], "unexpected drawing error")
    require(check["counts"]["sheets"] == 1 and check["counts"]["modules"] == 3,
            "expected one sheet and three modules")
    require(html.count('id="svg-board"') == 1 and 'id="document-nav"' in html,
            "missing single-sheet reader or left navigation")
    require('class="component" data-ref="U1"' in html, "missing controller body")
    require(before == (digest(svg), digest(data)), "input files were modified")
    report["observed"] = {"drawing": check, "html": "site/schematic.html", "inputs_unchanged": True}


def case_02(directory, report):
    _, data = fixture()
    changed = copy.deepcopy(data)
    next(c for c in changed["components"] if c["ref"] == "J1")["pins"]["1"]["net"] = "INPUT_CHANGED"
    before, after = directory / "before.json", directory / "after.json"
    write_json(before, data)
    write_json(after, changed)
    hashes = (digest(before), digest(after))
    output = directory / "netlist-diff.json"
    invoke(directory, report, "compare", "compare_netlists.py", [before, after, "--out", output], 1)
    diff = read_json(output)
    require(diff["changed"] and not diff["added"] and not diff["removed"] and not diff["identity_changes"],
            "unexpected component or property changes")
    require(len(diff["pin_changes"]) == 1, "expected exactly one changed pin")
    pin = diff["pin_changes"][0]
    require((pin["ref"], pin["pin"], pin["kind"], pin["before"]["net"], pin["after"]["net"])
            == ("J1", "1", "changed", "3V3", "INPUT_CHANGED"), "wrong pin change detected")
    nets = {entry["net"]: entry for entry in diff["net_changes"]}
    require(set(nets) == {"3V3", "INPUT_CHANGED"}, "unexpected changed networks")
    require(nets["INPUT_CHANGED"]["before"] == [] and nets["INPUT_CHANGED"]["after"] == ["J1.1"],
            "new network has incorrect endpoints")
    require(set(nets["3V3"]["before"]) - set(nets["3V3"]["after"]) == {"J1.1"}
            and not set(nets["3V3"]["after"]) - set(nets["3V3"]["before"]),
            "unrelated endpoint changed")
    require(hashes == (digest(before), digest(after)), "netlist inputs were modified")
    report["observed"] = {"changed_pin": "J1.1", "diff": "netlist-diff.json", "inputs_unchanged": True}


def case_03(directory, report):
    svg, data = fixture()
    needle = "1370,230 1450,230"
    require(svg.count(needle) == 1, "fixture no longer has the expected PWM segment")
    broken = directory / "broken.svg"
    broken.write_text(svg.replace(needle, "1371,230 1450,230"), encoding="utf-8")
    data_path = directory / "connections.json"
    write_json(data_path, data)
    hashes = (digest(broken), digest(data_path))
    output = directory / "drawing-check.json"
    invoke(directory, report, "audit", "check_schematic_delivery.py",
           ["--svg", broken, "--data", data_path, "--report", output], 1)
    check = read_json(output)
    errors = check["errors"]
    require(check["status"] == "failed" and any(
        e["code"] == "unwired_pin" and "U1.3" in e["detail"] for e in errors
    ), "did not locate the intended unwired pin")
    html = directory / "rejected" / "schematic.html"
    invoke(directory, report, "rejected-build", "build_html_schematic.py",
           ["--svg", broken, "--data", data_path, "--out", html], 1)
    require(not html.exists(), "invalid input produced deliverable HTML")
    require(hashes == (digest(broken), digest(data_path)), "fault input was silently repaired")
    report["observed"] = {"detected_errors": errors, "build_rejected": True,
                          "input_circuit_status": "failed", "inputs_unchanged": True}


CASES = {
    "01": ("Generate a complete single-sheet reader", case_01),
    "02": ("Detect exactly one intended pin/net change", case_02),
    "03": ("Locate an unwired pin and reject invalid delivery", case_03),
}


def run(selected, output):
    # Never replace a previous run, even when the existing directory is empty.
    output.mkdir(parents=True, exist_ok=False)
    summary = {
        "schema_version": 1, "record_kind": "offline_tool_cases", "started_at": timestamp(),
        "source": source_version(), "python": sys.version.split()[0],
        "model_execution": "not_run", "native_eda_execution": "not_run",
        "browser_interaction": "not_run", "cases": [],
        "scope": "Synthetic inputs; tool behavior only, not an electrical design, Agent run or EDA acceptance.",
    }
    for case_id in selected:
        title, implementation = CASES[case_id]
        directory = output / case_id
        directory.mkdir()
        report = {"id": case_id, "expected": title, "status": "failed", "commands": []}
        try:
            implementation(directory, report)
            report["status"] = "passed"
        except (AssertionError, OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
            report["error"] = str(exc).replace(str(output), "{output}").replace(str(ROOT), "{repo}")
        write_json(directory / "case-result.json", report)
        summary["cases"].append(report)
    summary["finished_at"] = timestamp()
    summary["status"] = "passed" if all(c["status"] == "passed" for c in summary["cases"]) else "failed"
    summary["artifacts"] = [
        {"path": p.relative_to(output).as_posix(), "sha256": digest(p)}
        for p in sorted(output.rglob("*")) if p.is_file()
    ]
    # Include hashes of executable inputs even for an installed copy without Git.
    sources = [Path(__file__), ROOT / "tests/reader_fixture.py",
               ROOT / "scripts/build_html_schematic.py", ROOT / "scripts/check_schematic_delivery.py",
               ROOT / "scripts/compare_netlists.py", *sorted((ROOT / "assets/html-reader").glob("*"))]
    summary["source"]["files"] = [{"path": p.relative_to(ROOT).as_posix(), "sha256": digest(p)}
                                   for p in sources if p.is_file()]
    write_json(output / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=["all", *CASES], default="all")
    parser.add_argument("--out", required=True, type=Path, help="new output directory; existing paths are rejected")
    args = parser.parse_args()
    selected = list(CASES) if args.case == "all" else [args.case]
    try:
        summary = run(selected, args.out.resolve())
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"status": summary["status"],
                      "cases": [{"id": c["id"], "status": c["status"]} for c in summary["cases"]],
                      "report": str(args.out / "summary.json")}, ensure_ascii=False, indent=2))
    return 0 if summary["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
