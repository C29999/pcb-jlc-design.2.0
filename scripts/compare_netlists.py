#!/usr/bin/env python3
"""Read-only comparison for common JSON netlist/connection-table shapes.

The tool intentionally compares logical identities and pin-to-net mappings only.
It does not claim that footprints, PCB geometry, ERC/DRC, or manufacturing data
are valid; those require the native EDA project and its own checks.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


IDENTITY_KEYS = (
    "ref",
    "designator",
    "Designator",
    "DesignRef",
    "uniqueId",
    "UniqueId",
    "Unique ID",
    "device",
    "Device",
    "symbol",
    "Symbol",
    "footprint",
    "Footprint",
    "assembly",
    "Assembly",
    "dnp",
    "DNP",
    "value",
    "Value",
    "mpn",
    "MPN",
    "Manufacturer Part",
    "Supplier Part",
    "Add into BOM",
    "Convert to PCB",
    "virtual",
    "Virtual",
)

REF_KEYS = ("ref", "designator", "Designator", "DesignRef")
UNIQUE_KEYS = ("uniqueId", "UniqueId", "Unique ID")
PIN_NUMBER_KEYS = ("number", "pin", "pinNumber", "Pin Number")
NET_KEYS = ("net", "network", "Net", "Network")


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read JSON {path}: {exc}") from exc


def first_value(obj: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for key in keys:
        if key in obj:
            return obj[key]
    return None


def identifier(value: Any, label: str) -> str:
    if isinstance(value, bool) or not isinstance(value, (str, int)) or not str(value).strip():
        raise ValueError(f"{label} must be a nonempty string or integer")
    return str(value)


def properties(component: dict[str, Any]) -> dict[str, Any]:
    props = component.get("props", {})
    if not isinstance(props, dict):
        raise ValueError("component props must be an object")
    return {**component, **props}


def component_ref(component: dict[str, Any], fallback: str | None) -> str:
    props = properties(component)
    for key in REF_KEYS + UNIQUE_KEYS:
        value = props.get(key)
        if value not in (None, ""):
            return identifier(value, "component identity")
    if fallback is not None:
        return identifier(fallback, "component map key")
    raise ValueError("component list entries need a ref/designator or unique ID")


def stable_identity(component: dict[str, Any]) -> str:
    props = properties(component)
    values = [identifier(props[k], "stable component ID") for k in UNIQUE_KEYS if props.get(k) not in (None, "")]
    if not values:
        raise ValueError("stable-id matching requires an explicit uniqueId/UniqueId/Unique ID on every component")
    if len(set(values)) != 1:
        raise ValueError("conflicting stable component IDs")
    return values[0]


def pin_map(component: dict[str, Any]) -> dict[str, dict[str, Any]]:
    keys = [key for key in ("pinInfoMap", "pins", "pin_map", "pinMap") if key in component]
    if len(keys) != 1:
        raise ValueError("component must have exactly one pinInfoMap/pins/pin_map/pinMap")
    value = component[keys[0]]
    if isinstance(value, dict):
        entries = value.items()
    elif isinstance(value, list):
        entries = ((None, pin) for pin in value)
    else:
        raise ValueError("pin container must be an object or list")
    out: dict[str, dict[str, Any]] = {}
    for key, raw_pin in entries:
        if isinstance(raw_pin, dict):
            pin = raw_pin
        elif key is not None and (raw_pin is None or isinstance(raw_pin, str)):
            pin = {"net": raw_pin}
        else:
            raise ValueError("pin must be an object, or a map entry containing a net string/null")
        number = first_value(pin, PIN_NUMBER_KEYS)
        if key is None:
            key = identifier(number, "pin list entry number")
        else:
            key = identifier(key, "pin key")
            if number is not None and identifier(number, "pin number") != key:
                raise ValueError(f"pin map key {key} disagrees with number {number}")
        if key in out:
            raise ValueError(f"duplicate pin number: {key}")
        out[key] = pin
    return out


def net_name(pin: dict[str, Any]) -> Any:
    values = [pin[key] for key in NET_KEYS if key in pin]
    if not values:
        raise ValueError("each pin needs an explicit net field; use null for an unconnected pin")
    if any(value != values[0] for value in values[1:]):
        raise ValueError("conflicting net fields on the same pin")
    value = values[0]
    if value is not None and not isinstance(value, str):
        raise ValueError("net must be a string or null")
    return value


def normalize(data: Any, match_by: str = "reference") -> dict[str, dict[str, Any]]:
    if match_by not in ("reference", "stable-id"):
        raise ValueError("match_by must be reference or stable-id")
    if isinstance(data, dict) and isinstance(data.get("components"), dict):
        raw = data["components"]
        items = raw.items()
    elif isinstance(data, dict) and isinstance(data.get("components"), list):
        items = ((None, item) for item in data["components"])
    elif isinstance(data, list):
        items = ((None, item) for item in data)
    else:
        raise ValueError("JSON must contain a components object/list or be a component list")

    result: dict[str, dict[str, Any]] = {}
    seen_references: set[str] = set()
    for fallback, item in items:
        if not isinstance(item, dict):
            raise ValueError("each component must be an object")
        display_ref = component_ref(item, fallback)
        ref = stable_identity(item) if match_by == "stable-id" else display_ref
        if ref in result:
            raise ValueError(f"duplicate component identity: {ref}")
        if display_ref in seen_references:
            raise ValueError(f"duplicate component reference: {display_ref}")
        seen_references.add(display_ref)
        props = properties(item)
        identity = {key: props.get(key) for key in IDENTITY_KEYS if key in props}
        pins = {
            str(pin): {"net": net_name(value), **({"name": value.get("name")} if "name" in value else {})}
            for pin, value in pin_map(item).items()
        }
        result[ref] = {"identity": identity, "pins": pins}
        if match_by == "stable-id":
            result[ref]["matching"] = {"basis": match_by, "display_ref": display_ref}
    if not result:
        raise ValueError("no components found")
    return result


def reverse_nets(components: dict[str, dict[str, Any]]) -> dict[str, list[str]]:
    nets: dict[str, list[str]] = {}
    for ref, component in components.items():
        for pin, value in component["pins"].items():
            net = value.get("net")
            if net in (None, "", "NC", "N.C."):
                continue
            nets.setdefault(str(net), []).append(f"{ref}.{pin}")
    return {net: sorted(endpoints) for net, endpoints in sorted(nets.items())}


def compare(before: dict[str, dict[str, Any]], after: dict[str, dict[str, Any]]) -> dict[str, Any]:
    modes = {item.get("matching", {}).get("basis", "reference") for side in (before, after) for item in side.values()}
    if len(modes) != 1:
        raise ValueError("both netlists must use the same matching mode")
    added = sorted(set(after) - set(before))
    removed = sorted(set(before) - set(after))
    identity_changes = []
    pin_changes = []
    renamed = []
    for ref in sorted(set(before) & set(after)):
        old_ref = before[ref].get("matching", {}).get("display_ref", ref)
        new_ref = after[ref].get("matching", {}).get("display_ref", ref)
        if old_ref != new_ref:
            renamed.append({"stable_id": ref, "before_ref": old_ref, "after_ref": new_ref})
        if before[ref]["identity"] != after[ref]["identity"]:
            identity_changes.append({"ref": ref, "before": before[ref]["identity"], "after": after[ref]["identity"]})
        pins_before, pins_after = before[ref]["pins"], after[ref]["pins"]
        for pin in sorted(set(pins_before) | set(pins_after)):
            old = pins_before.get(pin)
            new = pins_after.get(pin)
            if old != new:
                kind = "added" if old is None else "removed" if new is None else "changed"
                pin_changes.append({"ref": ref, "pin": pin, "kind": kind, "before": old, "after": new})

    nets_before, nets_after = reverse_nets(before), reverse_nets(after)
    net_changes = []
    for net in sorted(set(nets_before) | set(nets_after)):
        old, new = nets_before.get(net, []), nets_after.get(net, [])
        if old != new:
            net_changes.append({"net": net, "before": old, "after": new})

    warnings = []
    empty_before = sorted(ref for ref, item in before.items() if not item["pins"])
    empty_after = sorted(ref for ref, item in after.items() if not item["pins"])
    if empty_before or empty_after:
        warnings.append("explicit empty pin containers found; confirm mechanical/virtual components or export coverage")
    if added or removed:
        warnings.append("component identities changed; inspect PCB association and BOM separately")
    if identity_changes:
        warnings.append("component properties changed; compare real library bindings in the native EDA project")
    if pin_changes:
        warnings.append("logical connections changed; run native ERC/DRC and review the intended diff")
    if renamed:
        warnings.append("same stable IDs have renamed references; update design/BOM/placement associations separately")
    return {
        "match_by": next(iter(modes)),
        "before_component_count": len(before),
        "after_component_count": len(after),
        "added": added,
        "removed": removed,
        "renamed": renamed,
        "reference_map": {
            "before": {key: item.get("matching", {}).get("display_ref", key) for key, item in before.items()},
            "after": {key: item.get("matching", {}).get("display_ref", key) for key, item in after.items()},
        },
        "identity_changes": identity_changes,
        "pin_changes": pin_changes,
        "net_changes": net_changes,
        "empty_pin_components": {"before": empty_before, "after": empty_after},
        "warnings": warnings,
        "changed": bool(added or removed or renamed or identity_changes or pin_changes or net_changes),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare two JSON logical netlists without modifying them")
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--out", type=Path, help="write the JSON report to this path")
    parser.add_argument("--match-by", choices=("reference", "stable-id"), default="reference",
                        help="stable-id preserves correspondence across ref renames; requires explicit IDs in both inputs")
    args = parser.parse_args()
    try:
        if args.out:
            for input_path in (args.before, args.after):
                if args.out.resolve() == input_path.resolve() or (
                    args.out.exists() and input_path.exists() and args.out.samefile(input_path)
                ):
                    raise ValueError("report output must not overwrite either input netlist")
        report = compare(normalize(load_json(args.before), args.match_by), normalize(load_json(args.after), args.match_by))
        rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(rendered, encoding="utf-8")
    except (ValueError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(rendered, end="")
    return 1 if report["changed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
