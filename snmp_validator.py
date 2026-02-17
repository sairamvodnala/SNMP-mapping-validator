import json
import argparse
from dataclasses import dataclass
from typing import Dict, Any, Tuple, List


@dataclass
class TelemetryRow:
    oid: str
    index: int
    voltage: float
    phase: str


def load_json(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def parse_walk(walk: Dict[str, Any]) -> List[TelemetryRow]:
    rows: List[TelemetryRow] = []
    for oid, payload in walk.items():
        try:
            idx = int(payload["index"])
            v = float(payload["voltage"])
            ph = str(payload["phase"]).strip().upper()
            rows.append(TelemetryRow(oid=oid, index=idx, voltage=v, phase=ph))
        except (KeyError, ValueError, TypeError) as e:
            raise ValueError(f"Bad record for OID {oid}: {payload} | error={e}")
    return rows


def validate_phases(rows: List[TelemetryRow]) -> List[str]:
    expected = {"A", "B", "C"}
    seen = {r.phase for r in rows}
    missing = expected - seen
    extra = seen - expected
    msgs = []
    if missing:
        msgs.append(f"Missing phases detected: {sorted(missing)}")
    if extra:
        msgs.append(f"Unexpected phases detected: {sorted(extra)}")
    return msgs


def validate_indexing(rows: List[TelemetryRow]) -> List[str]:
    msgs = []
    idxs = [r.index for r in rows]
    duplicates = sorted({i for i in idxs if idxs.count(i) > 1})
    if duplicates:
        msgs.append(f"Duplicate table indexes found: {duplicates}")

    # Optional: ensure indexes start at 1 and are contiguous
    if idxs:
        sorted_idxs = sorted(set(idxs))
        expected = list(range(sorted_idxs[0], sorted_idxs[0] + len(sorted_idxs)))
        if sorted_idxs != expected:
            msgs.append(f"Non-contiguous indexing: found={sorted_idxs}, expected_like={expected}")

    return msgs


def validate_voltage_imbalance(rows: List[TelemetryRow], threshold: float) -> List[str]:
    msgs = []
    if not rows:
        return msgs
    volts = [r.voltage for r in rows]
    vmin, vmax = min(volts), max(volts)
    diff = vmax - vmin
    if diff > threshold:
        msgs.append(f"Voltage imbalance: min={vmin:.1f}V max={vmax:.1f}V diff={diff:.1f}V > {threshold:.1f}V")
    return msgs


def compare_runs(baseline: List[TelemetryRow], new: List[TelemetryRow]) -> List[str]:
    """
    Detect OID->index/phase drift between baseline and new run.
    """
    msgs = []

    base_by_oid = {r.oid: r for r in baseline}
    new_by_oid = {r.oid: r for r in new}

    common_oids = set(base_by_oid) & set(new_by_oid)
    missing_in_new = set(base_by_oid) - set(new_by_oid)
    new_oids = set(new_by_oid) - set(base_by_oid)

    if missing_in_new:
        msgs.append(f"OIDs missing in new run: {sorted(missing_in_new)}")
    if new_oids:
        msgs.append(f"New OIDs appeared in new run: {sorted(new_oids)}")

    # For OIDs that exist in both, check mapping consistency
    drift = []
    for oid in sorted(common_oids):
        b = base_by_oid[oid]
        n = new_by_oid[oid]
        if b.index != n.index or b.phase != n.phase:
            drift.append(
                f"OID {oid} drifted: baseline(index={b.index}, phase={b.phase}) -> new(index={n.index}, phase={n.phase})"
            )

    if drift:
        msgs.append("OID indexing/phase mapping drift detected:")
        msgs.extend(["  - " + d for d in drift])

    # Also detect: index now points to a different phase than before
    base_by_index = {r.index: r for r in baseline}
    new_by_index = {r.index: r for r in new}
    common_idx = set(base_by_index) & set(new_by_index)

    idx_drift = []
    for idx in sorted(common_idx):
        b = base_by_index[idx]
        n = new_by_index[idx]
        if b.phase != n.phase or b.oid != n.oid:
            idx_drift.append(
                f"Index {idx} remapped: baseline(oid={b.oid}, phase={b.phase}) -> new(oid={n.oid}, phase={n.phase})"
            )

    if idx_drift:
        msgs.append("Table index remapping detected:")
        msgs.extend(["  - " + d for d in idx_drift])

    return msgs


def enrich_with_circuit(rows: List[TelemetryRow], circuit_map: Dict[str, Any]) -> List[Dict[str, Any]]:
    enriched = []
    for r in rows:
        circ = circuit_map.get(str(r.index), {})
        enriched.append(
            {
                "oid": r.oid,
                "index": r.index,
                "phase": r.phase,
                "voltage": r.voltage,
                "rack": circ.get("rack"),
                "pdu": circ.get("pdu"),
                "circuit": circ.get("circuit"),
            }
        )
    return enriched


def main():
    ap = argparse.ArgumentParser(description="Mini SNMP Data Mapping & Validation Tool (simulated walk)")
    ap.add_argument("--baseline", required=True, help="Path to baseline SNMP-walk JSON")
    ap.add_argument("--new", required=False, help="Path to new/firmware SNMP-walk JSON")
    ap.add_argument("--circuit-map", required=False, help="Path to circuit map JSON")
    ap.add_argument("--imbalance-threshold", type=float, default=8.0, help="Voltage imbalance threshold in volts")
    ap.add_argument("--report", default="report.json", help="Output report JSON file")
    args = ap.parse_args()

    baseline_walk = load_json(args.baseline)
    baseline_rows = parse_walk(baseline_walk)

    circuit_map = load_json(args.circuit_map) if args.circuit_map else {}

    issues = []
    issues += validate_phases(baseline_rows)
    issues += validate_indexing(baseline_rows)
    issues += validate_voltage_imbalance(baseline_rows, args.imbalance_threshold)

    comparison_issues = []
    new_rows = []
    if args.new:
        new_walk = load_json(args.new)
        new_rows = parse_walk(new_walk)
        comparison_issues = compare_runs(baseline_rows, new_rows)

    enriched_baseline = enrich_with_circuit(baseline_rows, circuit_map)
    enriched_new = enrich_with_circuit(new_rows, circuit_map) if new_rows else []

    report = {
        "summary": {
            "baseline_records": len(baseline_rows),
            "new_records": len(new_rows) if new_rows else 0,
            "baseline_issues": len(issues),
            "comparison_issues": len(comparison_issues),
        },
        "baseline_issues": issues,
        "comparison_issues": comparison_issues,
        "baseline_enriched": enriched_baseline,
        "new_enriched": enriched_new,
    }

    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    # Console output (interviewers love clean summaries)
    print("\n=== SNMP Mapping & Validation Summary ===")
    print(f"Baseline records: {len(baseline_rows)}")
    if issues:
        print("\nBaseline issues:")
        for m in issues:
            print(f" - {m}")
    else:
        print("\nBaseline issues: None ✅")

    if args.new:
        print(f"\nNew records: {len(new_rows)}")
        if comparison_issues:
            print("\nComparison issues:")
            for m in comparison_issues:
                print(f"{m}")
        else:
            print("\nComparison issues: None ✅")

    print(f"\nReport saved to: {args.report}\n")


if __name__ == "__main__":
    main()
