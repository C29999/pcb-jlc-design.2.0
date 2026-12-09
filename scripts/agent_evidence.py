#!/usr/bin/env python3
"""Prepare frozen Agent cases, probe EDA read-only, and check evidence completeness.

This tool never invokes a model, edits an EDA project, or certifies a design.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath

ROOT = Path(__file__).resolve().parents[1]
STATES = {"passed", "failed", "blocked", "not_run"}
NATIVE_FILES = ("library_and_pin_mapping", "save_receipt", "readback_netlist",
                "netlist_comparison", "rule_check", "reopen_evidence")


def now():
    return datetime.now(timezone.utc).isoformat()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def ref(path, root):
    return {"path": path.relative_to(root).as_posix(), "sha256": sha256(path)}


def tree_files(directory):
    """Do not follow symlinks/junctions into unrelated or mutable inputs."""
    directory = directory.resolve()
    files = []
    for path in sorted(directory.rglob("*")):
        if (path.is_symlink() or getattr(path, "is_junction", lambda: False)()
                or not path.resolve().is_relative_to(directory)):
            raise ValueError(f"linked input is not supported: {path.name}")
        if path.is_file():
            files.append(path)
    return files


def source_snapshot():
    def git(*args):
        try:
            result = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True,
                                    encoding="utf-8", errors="replace", timeout=10)
            return result.stdout.strip() if result.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired):
            return None

    top = git("rev-parse", "--show-toplevel")
    is_repo = top is not None and Path(top).resolve() == ROOT.resolve()
    status = git("status", "--porcelain") if is_repo else None
    files = [ROOT / "SKILL.md"]
    for name in ("scripts", "references", "assets", "agents", "competition", "third_party"):
        files.extend(p for p in tree_files(ROOT / name)
                     if "__pycache__" not in p.parts and p.suffix not in {".pyc", ".pyo"})
    return {"commit": git("rev-parse", "HEAD") if is_repo else None,
            "dirty": bool(status) if status is not None else None,
            "files": [ref(p, ROOT) for p in files]}


def prepare(case_id, inputs, output):
    inputs, output = inputs.resolve(), output.resolve()
    if not inputs.is_dir():
        raise ValueError("--inputs must be a dedicated case input directory")
    if output.is_relative_to(inputs) or inputs.is_relative_to(output):
        raise ValueError("inputs and output must not contain one another")
    files = tree_files(inputs)
    required = ["prompt.txt", "replay.md", {"A": "design-input.md", "B": "change-request.md",
                                           "C": "fault-task.md"}[case_id]]
    for name in required:
        path = inputs / name
        if not path.is_file() or not path.read_text(encoding="utf-8-sig").strip():
            raise ValueError(f"case {case_id} requires nonempty UTF-8 input: {name}")
    before = {p.relative_to(inputs).as_posix(): sha256(p) for p in files}
    source = source_snapshot()
    checks = read_json(ROOT / "assets/agent-case-checks.json")
    expected = checks["common"] + checks[case_id]
    record = read_json(ROOT / "assets/competition-run.json")
    output.mkdir(parents=True, exist_ok=False)
    frozen = output / "inputs"
    frozen.mkdir()
    for path in files:
        dest = frozen / path.relative_to(inputs)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
    # Fail without producing a runnable record if the source changed during capture.
    after = {p.relative_to(inputs).as_posix(): sha256(p) for p in tree_files(inputs)}
    captured = {p.relative_to(frozen).as_posix(): sha256(p) for p in tree_files(frozen)}
    if before != after or before != captured:
        raise ValueError("input changed while freezing; retained partial directory, use a new output")
    task = output / "task"
    task.mkdir()
    write_json(task / "criteria.json", expected)
    write_json(task / "skill-source.json", source)
    record.update(case_id=case_id, prepared_at=now(), expected_checks=expected,
                  prompt_file=ref(frozen / "prompt.txt", output),
                  replay_instructions_file=ref(frozen / "replay.md", output),
                  criteria_file=ref(task / "criteria.json", output))
    record["source"].update(commit=source["commit"], dirty=source["dirty"],
                            snapshot=ref(task / "skill-source.json", output),
                            input_files=[ref(p, output) for p in tree_files(frozen)])
    write_json(output / "run.json", record)
    return {"status": "prepared", "case_id": case_id, "source_commit": source["commit"],
            "source_dirty": source["dirty"], "model_execution": "not_run",
            "native_eda_execution": "not_run", "record": str(output / "run.json")}


def probe(output, cli=None):
    output.mkdir(parents=True, exist_ok=False)
    executable = cli or shutil.which("lceda-pro")
    result = {"status": "blocked", "checked_at": now(), "commands": [], "issues": [],
              "model_execution": "not_run", "native_eda_execution": "not_run"}
    payloads = {}
    if not executable:
        result["issues"].append("lceda-pro executable not found; use --cli with its actual path")
    else:
        for name, args in (("doctor", ["doctor"]), ("sessions", ["session", "list"])):
            try:
                completed = subprocess.run([executable, *args], capture_output=True,
                                           encoding="utf-8", errors="replace", timeout=15)
            except (OSError, subprocess.TimeoutExpired) as exc:
                # Preserve partial output even when the client wait expires.
                def decode(raw):
                    return raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else raw or ""
                stdout, stderr = output / f"{name}.stdout.txt", output / f"{name}.stderr.txt"
                stdout.write_text(decode(getattr(exc, "stdout", None)), encoding="utf-8")
                stderr.write_text(decode(getattr(exc, "stderr", None)), encoding="utf-8")
                result["commands"].append({"argv": [executable, *args], "exit_code": None,
                                           "stdout": ref(stdout, output), "stderr": ref(stderr, output)})
                result["issues"].append(f"{name}: {exc}")
                continue
            stdout, stderr = output / f"{name}.stdout.txt", output / f"{name}.stderr.txt"
            stdout.write_text(completed.stdout, encoding="utf-8")
            stderr.write_text(completed.stderr, encoding="utf-8")
            result["commands"].append({"argv": [executable, *args], "exit_code": completed.returncode,
                                       "stdout": ref(stdout, output), "stderr": ref(stderr, output)})
            try:
                envelope = json.loads(completed.stdout.strip().lstrip("\ufeff"))
                if completed.returncode != 0 or not isinstance(envelope, dict) or envelope.get("ok") is not True:
                    raise ValueError("CLI exit/ok was unsuccessful")
                payloads[name] = envelope.get("value")
            except (ValueError, TypeError) as exc:
                result["issues"].append(f"{name}: {exc}; inspect saved raw output")
    doctor = payloads.get("doctor")
    if not isinstance(doctor, dict):
        result["issues"].append("missing doctor.value object")
    else:
        for name in ("connected", "versionMatch"):
            if doctor.get(name) is not True:
                result["issues"].append(f"doctor.value.{name} is not true")
        if doctor.get("resultChannel") is False:
            result["issues"].append("doctor.value.resultChannel is explicitly false")
    sessions = payloads.get("sessions")
    if not isinstance(sessions, list) or not sessions:
        result["issues"].append("no sessions available; open the intended project before selecting a session")
    elif any(not isinstance(s, dict) or not s.get("sessionId") for s in sessions):
        result["issues"].append("unexpected session shape; inspect current CLI help")
    if not result["issues"]:
        result["status"] = "ready_for_selection"
    result["doctor"] = doctor
    result["sessions"] = sessions
    write_json(output / "probe.json", result)
    return result


def check(record_path):
    root = record_path.resolve().parent
    data = read_json(record_path)
    if not isinstance(data, dict) or data.get("schema_version") != 2 or data.get("record_kind") != "agent_eda_run":
        raise ValueError("expected a version 2 agent_eda_run record, not an offline-tool summary")
    issues = []

    def require(condition, message):
        if not condition:
            issues.append(message)

    def obj(value, label):
        require(isinstance(value, dict), f"{label}: expected object")
        return value if isinstance(value, dict) else {}

    def array(value, label, nonempty=True):
        require(isinstance(value, list) and (bool(value) or not nonempty), f"{label}: expected {'nonempty ' if nonempty else ''}array")
        return value if isinstance(value, list) else []

    def local_path(value, label):
        if (not isinstance(value, str) or not value or "\\" in value
                or PurePosixPath(value).is_absolute() or PureWindowsPath(value).drive
                or ".." in PurePosixPath(value).parts):
            issues.append(f"{label}: use a relative path inside the run directory")
            return None
        path = root / value
        if not path.resolve().is_relative_to(root) or path.resolve() == root:
            issues.append(f"{label}: path escapes the run directory")
            return None
        return path

    def file_ref(value, label, allow_empty=False):
        item = obj(value, label)
        path = local_path(item.get("path"), label)
        digest = item.get("sha256")
        if path is None:
            return None
        if not path.is_file() or (not allow_empty and path.stat().st_size == 0):
            issues.append(f"{label}: missing or empty file: {item['path']}")
            return None
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest) or sha256(path) != digest:
            issues.append(f"{label}: SHA-256 mismatch: {item['path']}")
            return None
        return path

    def manifest(value, label, allow_empty=False):
        entries = array(value, label)
        paths = []
        for i, entry in enumerate(entries):
            path = file_ref(entry, f"{label}[{i}]", allow_empty=allow_empty)
            if path:
                paths.append(path.resolve())
        require(len(paths) == len(set(paths)), f"{label}: duplicate file paths")
        return set(paths)

    require(data.get("case_id") in {"A", "B", "C"}, "case_id: expected A, B or C")
    require(data.get("status") in STATES, "status: unsupported value")
    require(data.get("status") == "passed", "case: not recorded as passed; retain its actual state")
    dates = []
    for field in ("prepared_at", "started_at", "finished_at"):
        try:
            date = datetime.fromisoformat(data.get(field) or "")
            if date.tzinfo is None:
                raise ValueError("timezone required")
            dates.append(date)
        except (ValueError, TypeError):
            issues.append(f"{field}: missing valid ISO timestamp with timezone")
    if len(dates) == 3:
        require(dates == sorted(dates), "timestamps: preparation/start/finish are out of order")
    source = obj(data.get("source"), "source")
    require(isinstance(source.get("commit"), str) and bool(re.fullmatch(r"[0-9a-f]{40,64}", source["commit"])),
            "source: missing full source commit")
    require(source.get("dirty") is False, "source: a clean committed baseline is required for a comparison-ready run")
    snapshot = file_ref(source.get("snapshot"), "source.snapshot")
    if snapshot:
        snap = obj(read_json(snapshot), "source snapshot")
        require(snap.get("commit") == source.get("commit") and snap.get("dirty") == source.get("dirty"),
                "source: frozen snapshot disagrees with record")
        array(snap.get("files"), "source snapshot files")
    frozen = manifest(source.get("input_files"), "source.input_files", allow_empty=True)
    actual_inputs = {p.resolve() for p in tree_files(root / "inputs")} if (root / "inputs").is_dir() else set()
    require(bool(actual_inputs) and frozen == actual_inputs, "inputs: manifest must exactly cover the frozen inputs directory")
    for field in ("prompt_file", "replay_instructions_file"):
        path = file_ref(data.get(field), field)
        if path:
            require(path.resolve() in frozen, f"{field}: must be part of the frozen input manifest")
    criteria = file_ref(data.get("criteria_file"), "criteria_file")
    expected = array(data.get("expected_checks"), "expected_checks")
    if criteria:
        require(read_json(criteria) == expected, "expected_checks: differ from frozen criteria")
    expected_ids = []
    for entry in expected:
        entry = obj(entry, "expected check")
        if isinstance(entry.get("id"), str) and entry["id"] and isinstance(entry.get("expected"), str) and entry["expected"].strip():
            expected_ids.append(entry["id"])
        else:
            issues.append("expected_checks: each entry needs id and expected text")
    require(len(expected_ids) == len(set(expected_ids)), "expected_checks: duplicate ids")
    case_checks = read_json(ROOT / "assets/agent-case-checks.json")
    required_ids = {c["id"] for c in case_checks["common"] + case_checks.get(data.get("case_id"), [])}
    require(required_ids.issubset(set(expected_ids)), "expected_checks: mandatory case checks are missing")
    observed_ids = []
    for entry in array(data.get("observed_checks"), "observed_checks"):
        entry = obj(entry, "observed check")
        label = entry.get("id")
        require(isinstance(label, str) and bool(label), "observed_checks: missing id")
        if isinstance(label, str):
            observed_ids.append(label)
        require(entry.get("status") == "passed", f"check {label}: not passed")
        require(isinstance(entry.get("detail"), str) and bool(entry["detail"].strip()), f"check {label}: missing observation detail")
        manifest(entry.get("evidence"), f"check {label} evidence")
    require(set(observed_ids) == set(expected_ids) and len(observed_ids) == len(set(observed_ids)),
            "observed_checks: must cover exactly the frozen checks once each")
    model = obj(data.get("model"), "model")
    require(model.get("execution_status") == "completed", "model: execution was not completed")
    for field in ("provider", "name", "version", "host", "host_version"):
        value = model.get(field)
        require(isinstance(value, str) and bool(value.strip()) and value.lower().strip() not in {"unknown", "待确认", "未知"},
                f"model.{field}: missing known identity; leave unknown rather than inventing it")
    for field in ("identity_evidence", "execution_log"):
        file_ref(model.get(field), f"model.{field}")
    tool_info = obj(data.get("tools"), "tools")
    for field in ("eda_version", "cli_version", "run_mode"):
        require(isinstance(tool_info.get(field), str) and bool(tool_info[field].strip()), f"tools.{field}: missing actual value")
    for entry in array(data.get("commands"), "commands"):
        entry = obj(entry, "command")
        argv = array(entry.get("argv"), "command.argv")
        require(all(isinstance(arg, str) for arg in argv), "command.argv: expected string arguments")
        require(type(entry.get("exit_code")) is int, "command.exit_code: missing integer result")
        file_ref(entry.get("log"), "command.log")
    native = obj(data.get("native_evidence"), "native_evidence")
    require(native.get("status") == "passed", "native evidence: not recorded as passed")
    for field in NATIVE_FILES:
        file_ref(native.get(field), f"native.{field}")
    project = local_path(native.get("project_path"), "native.project_path")
    project_files = manifest(native.get("project_file_hashes"), "native.project_file_hashes", allow_empty=True)
    if project and project.is_dir():
        require(project_files == {p.resolve() for p in tree_files(project)},
                "native.project_file_hashes: must exactly cover the saved project directory")
    else:
        issues.append("native.project_path: missing saved project directory")
    manifest(native.get("screenshots"), "native.screenshots")
    manifest(data.get("artifacts"), "artifacts")
    array(data.get("limitations"), "limitations", nonempty=False)
    return {"evidence_check": "complete" if not issues else "incomplete", "case_id": data.get("case_id"),
            "recorded_case_status": data.get("status"), "issues": issues,
            "scope": "Checks presence, declared statuses and file hashes only. Authenticity, electrical correctness, model compatibility and contest eligibility still require review."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("probe", help="read-only doctor and session list; never opens or edits EDA")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--cli", help="actual executable path, otherwise discover lceda-pro on PATH")
    p = sub.add_parser("prepare", help="freeze dedicated case inputs and initialize a not_run record")
    p.add_argument("--case", choices=["A", "B", "C"], required=True)
    p.add_argument("--inputs", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("check", help="read-only evidence completeness/hash check, not acceptance certification")
    p.add_argument("record", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            result = prepare(args.case, args.inputs, args.out)
            code = 0
        elif args.command == "probe":
            result = probe(args.out.resolve(), args.cli)
            code = 0 if result["status"] == "ready_for_selection" else 1
        else:
            result = check(args.record)
            code = 0 if result["evidence_check"] == "complete" else 1
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
