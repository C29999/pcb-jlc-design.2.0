#!/usr/bin/env python3
"""Run the installed JLCEDA Pro CLI with explicit targets and durable receipts.

Python 3.10+, standard library only. No model API or MCP server is required.
An invocation receipt is not an electrical or persistence certificate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime, timezone


def now():
    return datetime.now(timezone.utc).isoformat()


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def file_ref(path, root):
    return {"path": path.relative_to(root).as_posix(),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def executable_path(value=None):
    candidate = value or os.environ.get("LCEDA_PRO_CLI")
    if not candidate:
        found = [p for name in ("lceda-pro", "easyeda-pro") if (p := shutil.which(name))]
        if len(found) > 1:
            raise ValueError("Both editions are on PATH; select the intended executable with --cli")
        candidate = found[0] if found else None
    if not candidate:
        raise ValueError("CLI not found: set LCEDA_PRO_CLI or supply --cli with the installed executable")
    path = Path(candidate).expanduser()
    if not path.is_file():
        found = shutil.which(str(candidate))
        if not found:
            raise ValueError(f"CLI executable not found: {candidate}")
        path = Path(found)
    # subprocess must invoke a binary directly, not cmd.exe's batch interpreter.
    if os.name == "nt" and path.suffix.lower() in {".cmd", ".bat"}:
        raise ValueError("Use the lceda-pro executable, not a .cmd/.bat shell wrapper")
    return str(path.resolve())


def parse_envelope(raw):
    value = json.loads(raw.decode("utf-8-sig").strip())
    if not isinstance(value, dict) or type(value.get("ok")) is not bool:
        raise ValueError("expected CLI JSON object with boolean ok; inspect raw stdout")
    return value


class Receipt:
    def __init__(self, folder, executable, command):
        self.folder = folder.resolve()
        self.folder.mkdir(parents=True, exist_ok=False)
        self.executable = executable
        self.data = {"schema_version": 1, "record_kind": "lceda_cli_operation",
                     "command": command, "started_at": now(), "finished_at": None,
                     "status": "prepared", "steps": [], "inputs": [],
                     "scope": "Execution log only; inspect business results, saved files and electrical checks separately."}
        self.save()

    def save(self):
        # Replace atomically so interruption leaves either the old or new receipt.
        temporary = self.folder / "receipt.tmp"
        dump(temporary, self.data)
        temporary.replace(self.folder / "receipt.json")

    def capture(self, source, name):
        raw = source.read_bytes()
        target = self.folder / name
        target.write_bytes(raw)
        self.data["inputs"].append(file_ref(target, self.folder))
        self.save()
        return target

    def run(self, label, arguments, timeout, text_output=False, detector_output=False):
        prefix = f"{len(self.data['steps']) + 1:02d}-{label}"
        stdout = self.folder / f"{prefix}.stdout.txt"
        stderr = self.folder / f"{prefix}.stderr.txt"
        step = {"argv": [self.executable, *arguments], "started_at": now(),
                "finished_at": None, "exit_code": None, "status": "started"}
        self.data["steps"].append(step)
        self.data["status"] = "running"
        self.save()  # Persist intent before invoking; never automatically replay it.
        try:
            proc = subprocess.run(step["argv"], capture_output=True, timeout=timeout)
            out, err = proc.stdout, proc.stderr
            step["exit_code"] = proc.returncode
        except subprocess.TimeoutExpired as exc:
            out, err = exc.stdout or b"", exc.stderr or b""
            step.update(status="execution_unknown", detail="Host wait expired. EDA may still be running; read back before retrying.")
        except OSError as exc:
            out, err = b"", str(exc).encode("utf-8")
            step.update(status="spawn_failed", detail=str(exc))
        stdout.write_bytes(out)
        stderr.write_bytes(err)
        step.update(stdout=file_ref(stdout, self.folder), stderr=file_ref(stderr, self.folder), finished_at=now())
        payload = None
        if step["status"] == "started":
            if text_output:
                step["status"] = "returned" if step["exit_code"] == 0 and out.strip() else "failed"
            else:
                try:
                    envelope = parse_envelope(out)
                    payload = envelope if detector_output else envelope.get("value")
                    error = envelope.get("error")
                    if isinstance(error, dict) and error.get("code") == "REQUEST_TIMEOUT":
                        step.update(status="execution_unknown", detail="CLI wait expired; code is not interrupted. Read back before retrying.")
                    elif step["exit_code"] != 0 or envelope["ok"] is not True:
                        step.update(status="failed", detail=envelope.get("error"))
                    elif payload is False or isinstance(payload, dict) and payload.get("ok") is False:
                        step.update(status="operation_failed", detail="CLI ran, but the returned business result is false/ok:false")
                    else:
                        step["status"] = "returned"
                except (ValueError, UnicodeError, AttributeError) as exc:
                    step.update(status="protocol_error", detail=str(exc))
        self.data["status"] = step["status"]
        self.save()
        return step["status"], payload

    def finish(self, status, detail=None, result=None):
        self.data.update(status=status, finished_at=now())
        if detail:
            self.data["detail"] = detail
        if result is not None:
            path = self.folder / "result.json"
            dump(path, result)
            self.data["result"] = file_ref(path, self.folder)
        self.save()
        return {"status": status, "detail": detail, "receipt": str(self.folder / "receipt.json"),
                "result": str(self.folder / "result.json") if result is not None else None}


def invocation_source(source, arguments, project=None, document=None, source_target=None):
    # Guard in the SAME invocation as the edit, not a separate check-and-edit call.
    guard = ""
    if project:
        guard = ("const __pcbTarget = await eda.dmt_SelectControl.getCurrentDocumentInfo();\n"
                 f"if (!__pcbTarget || __pcbTarget.parentProjectUuid !== {json.dumps(project)}) "
                 "throw new Error('PCB_CLI_PROJECT_MISMATCH: activate the intended project document first');\n")
    if document:
        guard += (f"if (__pcbTarget.uuid !== {json.dumps(document)}) "
                  "throw new Error('PCB_CLI_DOCUMENT_MISMATCH: active document changed');\n")
    if source_target:
        guard = "const __pcbSource = " + json.dumps(source_target, ensure_ascii=True) + ";\n" + """
if (!(await eda.dmt_Project.waitForReady(__pcbSource.projectId, 20000)))
  throw new Error('PCB_CLI_PROJECT_MISMATCH: target project is not ready');
const __pcbSchematics = await eda.dmt_Schematic.getAllSchematicsInfo();
const __pcbMatches = __pcbSchematics.filter(s => s.parentProjectUuid === __pcbSource.projectId && s.name === __pcbSource.schematicName);
if (__pcbMatches.length !== 1 || !Array.isArray(__pcbMatches[0].page) ||
    __pcbMatches[0].page.filter(p => p.name === __pcbSource.pageName).length !== 1)
  throw new Error('PCB_CLI_SOURCE_TARGET_MISMATCH: schematic/page is missing or ambiguous');
"""
    # JSON.parse preserves JSON keys such as __proto__. Keeping args in the file
    # avoids Windows command-line limits and PowerShell quoting/interpolation.
    args = json.dumps(json.dumps(arguments, ensure_ascii=True), ensure_ascii=True)
    target = "__pcbSource" if source_target else "null"
    return guard + "return await (async (__CLI__) => {\n" + source + "\n})({args: JSON.parse(" + args + "), target: " + target + "});\n"


def select_session(receipt, session_id, allow_project_change):
    status, sessions = receipt.run("sessions", ["session", "list"], 20)
    if status != "returned":
        return status, None
    if not isinstance(sessions, list) or any(not isinstance(s, dict) for s in sessions):
        return "blocked", "Invalid session list; inspect current CLI help"
    matches = [s for s in sessions if str(s.get("sessionId")) == session_id]
    if len(matches) != 1 or matches[0].get("status", "alive") not in (None, "alive"):
        return "blocked", "Selected session is missing, ambiguous or not alive; no script was invoked"
    selected = matches[0]
    receipt.data["selected_session"] = selected
    receipt.save()
    if allow_project_change and selected.get("origin") != "cli":
        return "blocked", "Project creation/import/open requires an explicitly selected CLI-created session"
    return "returned", selected


def detector_command():
    folder = Path(__file__).resolve().parents[1] / "third_party/easyeda-cli"
    if os.name == "nt":
        shell = shutil.which("powershell.exe") or shutil.which("pwsh")
        if not shell:
            raise ValueError("PowerShell is required for the Windows installation detector")
        return shell, ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(folder / "detect-easyeda-cli.ps1"), "-TimeoutSec", "5"]
    shell = shutil.which("bash")
    if not shell:
        raise ValueError("bash is required for the macOS/Linux installation detector")
    return shell, [str(folder / "detect-easyeda-cli.sh"), "--timeout", "5"]


def strict_json(path):
    def reject(value):
        raise ValueError(f"non-JSON numeric constant: {value}")
    return json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=reject)


def execute(args):
    if args.command == "detect":
        executable, command = detector_command()
        receipt = Receipt(args.out, executable, args.command)
        status, result = receipt.run("detect", command, args.timeout_ms / 1000 + 10, detector_output=True)
        if status == "returned" and (not isinstance(result.get("installations"), list) or
                                      not result["installations"]):
            status = "protocol_error"
        return receipt.finish(status, result=result)
    executable = executable_path(args.cli)
    # Validate input before making an output directory or contacting EDA.
    source = None
    arguments = {}
    source_target = None
    if args.command == "invoke":
        source = args.code_file.read_text(encoding="utf-8-sig")
        if not source.strip():
            raise ValueError("--code-file must be nonempty UTF-8 JavaScript")
        if args.expect_document and not args.expect_project:
            raise ValueError("--expect-document requires --expect-project")
        if args.args_file:
            arguments = strict_json(args.args_file)
            if not isinstance(arguments, dict):
                raise ValueError("--args-file must contain a JSON object")
        if args.source_target:
            source_target = strict_json(args.source_target)
            keys = {"projectId", "schematicName", "pageName"}
            if (not isinstance(source_target, dict) or set(source_target) != keys or
                    any(not isinstance(v, str) or not v.strip() for v in source_target.values())):
                raise ValueError("--source-target requires exactly projectId, schematicName, pageName as nonempty strings")
    if args.command == "open" and args.path and not args.path.exists():
        raise ValueError("--path must exist; use a project copy, or omit it for a bare editor")
    if args.command == "api" and (not (args.search or args.class_name) or args.search and (args.class_name or args.method_name)
                                   or args.method_name and not args.class_name):
        raise ValueError("use --search OR --class-name [--method-name]")
    receipt = Receipt(args.out, executable, args.command)
    try:
        if args.command in {"invoke", "inspect"}:
            if args.command == "invoke":
                # Capture once, then execute these exact bytes even if source changes.
                path = receipt.folder / "input.js"
                path.write_text(source, encoding="utf-8")
                receipt.data["inputs"].append(file_ref(path, receipt.folder))
                dump(receipt.folder / "args.json", arguments)
                receipt.data["inputs"].append(file_ref(receipt.folder / "args.json", receipt.folder))
                receipt.data["target"] = {"project": args.expect_project, "document": args.expect_document,
                                          "source": source_target, "allow_project_change": args.allow_project_change}
                if source_target:
                    dump(receipt.folder / "source-target.json", source_target)
                    receipt.data["inputs"].append(file_ref(receipt.folder / "source-target.json", receipt.folder))
                receipt.save()
            status, selection = select_session(receipt, args.session,
                                               args.command == "invoke" and args.allow_project_change)
            if status != "returned":
                return receipt.finish(status, selection if isinstance(selection, str) else "Session query failed")
            if args.command == "inspect":
                source = ("return {project: (await eda.dmt_Project.getCurrentProjectInfo()) ?? null, "
                          "document: (await eda.dmt_SelectControl.getCurrentDocumentInfo()) ?? null};")
                project, document = None, None
            else:
                project, document = args.expect_project, args.expect_document
            code = receipt.folder / "executed.js"
            code.write_text(invocation_source(source, arguments, project, document, source_target), encoding="utf-8")
            receipt.data["inputs"].append(file_ref(code, receipt.folder))
            receipt.save()
            budget = args.timeout_ms
            command = ["invoke", "--session", args.session, "--ext-uuid", "eda",
                       "--timeout", str(budget), "--code-file", str(code)]
            status, result = receipt.run("invoke", command, budget / 1000 + 10)
            if status == "returned" and args.command == "invoke":
                if args.require_ok:
                    status = "asserted_ok" if isinstance(result, dict) and result.get("ok") is True else "operation_failed"
                else:
                    status = "executed_unverified"
            return receipt.finish(status, result=result)

        text_output = False
        if args.command == "help":
            command, text_output = [*args.topic, "--help"], True
        elif args.command == "sessions":
            command = ["session", "list"]
        elif args.command == "mode":
            command = ["mode", "query"]
        elif args.command == "api":
            command = ["doc", "api"]
            for key in ("search", "class_name", "method_name"):
                if getattr(args, key):
                    command += ["--" + key.replace("_", "-"), getattr(args, key)]
        elif args.command == "schema":
            command = ["doc", "format", "--class-name", args.type_name]
        elif args.command == "validate":
            source_file = receipt.capture(args.file, "source" + args.file.suffix)
            command = ["format", "validate", "--file", str(source_file)]
        elif args.command == "open":
            command = ["open"]
            if args.path:
                command += ["--path", str(args.path.resolve())]
            if not args.visible:
                command += ["--headless"]
        else:
            command = ["doctor"]
        status, result = receipt.run(args.command, command, args.timeout_ms / 1000 + 10, text_output)
        if status == "returned" and args.command == "doctor":
            if (not isinstance(result, dict) or any(result.get(k) is not True for k in ("connected", "versionMatch"))
                    or result.get("resultChannel") is False):
                status = "blocked"
        if status == "returned" and args.command == "validate":
            if not isinstance(result, dict) or result.get("ok") is not True:
                status = "operation_failed"
        if status == "returned" and args.command == "open":
            if not isinstance(result, dict) or not result.get("sessionId"):
                status = "protocol_error"
        return receipt.finish(status, result=result)
    except (OSError, ValueError) as exc:
        return receipt.finish("failed", str(exc))


def budget(value):
    number = int(value)
    if not 1 <= number <= 86400000:
        raise argparse.ArgumentTypeError("timeout must be 1..86400000 milliseconds")
    return number


def parser():
    root = argparse.ArgumentParser(description=__doc__)
    sub = root.add_subparsers(dest="command", required=True)
    for name in ("detect", "help", "doctor", "sessions", "mode", "api", "schema", "validate", "open", "inspect", "invoke"):
        p = sub.add_parser(name)
        p.add_argument("--cli", help="installed executable; fallback: LCEDA_PRO_CLI then PATH")
        p.add_argument("--out", type=Path, required=True, help="new log directory; never overwritten")
        p.add_argument("--timeout-ms", type=budget, default=60000)
        if name == "help":
            p.add_argument("topic", nargs="*", choices=None, help="e.g. invoke, doc api, format validate")
        if name == "api":
            p.add_argument("--search")
            p.add_argument("--class-name")
            p.add_argument("--method-name")
        if name == "schema":
            p.add_argument("--type-name", required=True)
        if name == "validate":
            p.add_argument("--file", type=Path, required=True)
        if name == "open":
            p.add_argument("--path", type=Path)
            p.add_argument("--visible", action="store_true", help="default is a separate hidden session")
        if name in {"inspect", "invoke"}:
            p.add_argument("--session", required=True, help="exact sessionId from a fresh sessions call")
        if name == "invoke":
            target = p.add_mutually_exclusive_group(required=True)
            target.add_argument("--expect-project", help="guard current document's parentProjectUuid before executing")
            target.add_argument("--source-target", type=Path, help="JSON projectId/schematicName/pageName; no active-page requirement")
            target.add_argument("--allow-project-change", action="store_true", help="bootstrap/import/open in a CLI-created session")
            p.add_argument("--expect-document", help="also guard the active document UUID")
            p.add_argument("--code-file", type=Path, required=True)
            p.add_argument("--args-file", type=Path, help="JSON object supplied as __CLI__.args")
            p.add_argument("--require-ok", action="store_true", help="require the script to return an object with ok:true")
    return root


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        result = execute(args)
    except (OSError, ValueError) as exc:
        print(json.dumps({"status": "input_error", "detail": str(exc)}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["status"] == "execution_unknown":
        return 3
    return 0 if result["status"] in {"returned", "asserted_ok", "executed_unverified"} else 1


if __name__ == "__main__":
    sys.exit(main())
