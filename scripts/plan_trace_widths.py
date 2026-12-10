"""Calculate layer-specific PCB trace widths in mil from a board net inventory."""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from compare_netlists import normalize


def positive(data, key):
    value = data.get(key)
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{key} must be a finite positive number")
    return value


def inventory(names):
    if not isinstance(names, list) or not names:
        raise ValueError("nets must be a nonempty array of real net names")
    if any(not isinstance(name, str) or not name.strip() for name in names):
        raise ValueError("net names must be nonempty strings")
    if len(names) != len(set(names)):
        raise ValueError("duplicate entry in net inventory")
    return names


def snapshot_inventory(raw):
    """Merge source NET records, logical pins, and physical pads from read-pcb.js."""
    if not isinstance(raw, dict) or raw.get("ok") is not True:
        raise ValueError("expected a successful read-pcb.js snapshot or CLI receipt")
    snapshot = raw.get("value", raw)
    if not isinstance(snapshot, dict) or snapshot.get("ok") is not True:
        raise ValueError("PCB snapshot is incomplete")
    source = snapshot.get("source")
    components = snapshot.get("components")
    if not isinstance(source, str) or not source or not isinstance(components, list) or not components:
        raise ValueError("snapshot requires native PCB source and physical components")
    nets = set()
    for component in normalize(snapshot.get("netlist")).values():
        nets.update(pin["net"] for pin in component["pins"].values())
    for component in components:
        if not isinstance(component, dict) or not isinstance(component.get("pads"), list):
            raise ValueError("missing physical pad inventory")
        for pad in component["pads"]:
            if not isinstance(pad, dict) or "net" not in pad:
                raise ValueError("physical pad is missing its net field")
            nets.add(pad["net"])
    # Native NET records can exist before any pad or pin is attached.
    decoder = json.JSONDecoder()
    found_registry = False
    for record in source.splitlines():
        line = record.lstrip()
        if not line:
            continue
        header, end = decoder.raw_decode(line)
        if not isinstance(header, dict) or not line[end:].startswith("||"):
            raise ValueError("unrecognized native source format; supply a verified nets inventory")
        if header.get("type") == "NET":
            identity = json.loads(header["id"])
            if not isinstance(identity, list) or len(identity) != 2 or identity[0] != "NET":
                raise ValueError("invalid native NET record")
            nets.add(identity[1])
            found_registry = True
    if not found_registry:
        raise ValueError("native NET registry unavailable; supply a verified nets inventory")
    nets.discard(None)
    nets.discard("")
    return sorted(inventory(list(nets))), hashlib.sha256(source.encode("utf-8")).hexdigest()


def calculate_width(rule, minimum):
    if not isinstance(rule, dict):
        raise ValueError("missing or invalid net classification")
    kind = rule.get("kind")
    if kind not in ("signal", "impedance", "power", "return"):
        raise ValueError("classify net as signal, impedance, power or return")
    fields = {"kind", "layerId", "source"}
    if kind in ("signal", "impedance"):
        fields.add("widthMil")
    else:
        fields.update(("layerType", "currentA", "temperatureRiseC", "copperUm",
                       "lengthMm", "maxDropV", "ambientC"))
    unknown = rule.keys() - fields
    if unknown:
        raise ValueError(f"unexpected fields for {kind}: {sorted(unknown)}")
    layer = rule.get("layerId")
    if kind != "signal" or "layerId" in rule:
        if type(layer) is not int or (layer not in (1, 2) and not 15 <= layer <= 46):
            raise ValueError("layerId must identify an EasyEDA Pro routing copper layer (1, 2, or 15..46)")
    result = {"layerId": layer} if layer is not None else {}
    if kind in ("signal", "impedance"):
        if kind == "signal" and "widthMil" not in rule:
            return {**result, "widthMil": max(6, minimum), "method": "ordinary signal / fab minimum"}
        width = positive(rule, "widthMil")
        source = rule.get("source")
        if not isinstance(source, str) or not source.strip():
            raise ValueError("source is required for a specified width")
        if width < minimum:
            raise ValueError("specified width is below the manufacturing minimum")
        return {**result, "widthMil": width, "method": "specified width", "source": source}

    layer_type = rule.get("layerType")
    if layer_type not in ("external", "internal"):
        raise ValueError("layerType must be external or internal")
    if (layer in (1, 2)) != (layer_type == "external"):
        raise ValueError("layerId and layerType disagree for EasyEDA Pro top/bottom copper")
    current = positive(rule, "currentA")
    rise = positive(rule, "temperatureRiseC")
    thickness = positive(rule, "copperUm")
    length = positive(rule, "lengthMm")
    drop = positive(rule, "maxDropV")
    ambient = rule.get("ambientC")
    if type(ambient) not in (float, int) or not math.isfinite(ambient) or ambient <= -273.15:
        raise ValueError("ambientC must be a finite temperature above absolute zero")

    # IPC-2221 empirical screening relation, A in square mils and ΔT in °C.
    k = 0.048 if layer_type == "external" else 0.024
    area_mil2 = (current / (k * rise ** 0.44)) ** (1 / 0.725)
    thermal_width = area_mil2 / (thickness / 25.4)
    # SI units, copper at the estimated hot-trace temperature.
    rho = 1.724e-8 * (1 + 0.00393 * (ambient + rise - 20))
    if rho <= 0:
        raise ValueError("temperature outside the copper resistivity model")
    drop_width = rho * current * (length * 1e-3) / (drop * thickness * 1e-6) / 25.4e-6
    width = math.ceil(max(thermal_width, drop_width, minimum))
    return {**result, "widthMil": width, "thermalMil": thermal_width, "voltageDropMil": drop_width,
            "method": "IPC-2221 estimate and copper DC drop, rounded up to whole mil"}


def plan(config, snapshot=None):
    if not isinstance(config, dict):
        raise ValueError("expected a JSON object of routing conditions")
    minimum = positive(config, "minWidthMil")
    result = {"minWidthMil": minimum, "nets": []}
    if snapshot is None:
        names = inventory(config.get("nets"))
    else:
        names, result["sourceSha256"] = snapshot_inventory(snapshot)
        if "nets" in config and set(inventory(config["nets"])) != set(names):
            raise ValueError("supplied net inventory differs from current PCB snapshot")
    constraints = config.get("constraints", {})
    if not isinstance(constraints, dict):
        raise ValueError("constraints must be an object keyed by net")
    extra = constraints.keys() - set(names)
    if extra:
        raise ValueError(f"constraints refer to unknown nets: {sorted(extra)}")
    for name in names:
        rule = constraints.get(name)
        row = {"net": name, "kind": rule.get("kind") if isinstance(rule, dict) else None}
        try:
            row.update(calculate_width(rule, minimum))
        except (ValueError, ArithmeticError) as error:
            row.update(widthMil=None, reason=str(error))
        result["nets"].append(row)
    result["ok"] = all(row["widthMil"] is not None for row in result["nets"])
    return result


def distinct_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key: {key}")
        obj[key] = value
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("conditions", type=Path)
    parser.add_argument("--pcb", type=Path, help="complete read-pcb.js snapshot / receipt")
    parser.add_argument("--out", type=Path, help="plan JSON (defaults to stdout)")
    args = parser.parse_args()
    try:
        inputs = [path for path in (args.conditions, args.pcb) if path is not None]
        if args.out and any(args.out.resolve() == path.resolve() for path in inputs):
            raise ValueError("output would overwrite an input file")
        records = [json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=distinct_keys)
                   for path in inputs]
        result = plan(*records)
        output = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
        if args.out:
            temp = NamedTemporaryFile("w", encoding="utf-8", dir=args.out.parent, delete=False)
            temp_path = Path(temp.name)
            try:
                with temp:
                    temp.write(output)
                temp_path.replace(args.out)
            finally:
                temp_path.unlink(missing_ok=True)
        else:
            print(output, end="")
    except (ValueError, KeyError, TypeError, OSError, ArithmeticError) as error:
        print(error, file=sys.stderr)
        return 2
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
