# SNMP Mapping & Validation Tool

A mini-project that simulates SNMP walk data processing to validate PDU phase mappings, voltage levels, and detect configuration drift between firmware updates.

## Features

- **MIB-style Mapping**: Maps OIDs to meaningful data points.
- **Circuit Mapping**: Enriches raw SNMP data with rack/circuit/pdu context.
- **Drift Detection**: Compares baseline vs. new firmware runs to spot indexing or phase swaps.
- **Validation**: Checks for missing phases, duplicate indexes, and voltage imbalances.
- **Reporting**: Generates a JSON report and a clean console summary.

## Directory Structure

```
snmp-mapping-validator/
  data/
    baseline_walk.json   # Simulated initial SNMP walk
    firmware_walk.json   # Simulated walk after firmware update (with drift)
    oid_aliases.json     # OID to name mapping
    circuit_map.json     # Circuit/Rack info mapping
  snmp_validator.py      # Main validation logic
  README.md              # This file
```

## How to Run

Run the validator with the included sample data:

```bash
python snmp_validator.py \
  --baseline data/baseline_walk.json \
  --new data/firmware_walk.json \
  --circuit-map data/circuit_map.json \
  --imbalance-threshold 8 \
  --report report.json
```

## Sample Output

```text
=== SNMP Mapping & Validation Summary ===
Baseline records: 3

Baseline issues: None ✅

New records: 3

Comparison issues:
OID indexing/phase mapping drift detected:
  - OID 1.3.6.1.4.1.1000.1.1.1.1 drifted: baseline(index=1, phase=A) -> new(index=3, phase=C)
  - OID 1.3.6.1.4.1.1000.1.1.1.2 drifted: baseline(index=2, phase=B) -> new(index=1, phase=A)
  - OID 1.3.6.1.4.1.1000.1.1.1.3 drifted: baseline(index=3, phase=C) -> new(index=2, phase=B)
Table index remapping detected:
  - Index 1 remapped: baseline(oid=1.3.6.1.4.1.1000.1.1.1.1, phase=A) -> new(oid=1.3.6.1.4.1.1000.1.1.1.2, phase=A)
  - Index 2 remapped: baseline(oid=1.3.6.1.4.1.1000.1.1.1.2, phase=B) -> new(oid=1.3.6.1.4.1.1000.1.1.1.3, phase=B)
  - Index 3 remapped: baseline(oid=1.3.6.1.4.1.1000.1.1.1.3, phase=C) -> new(oid=1.3.6.1.4.1.1000.1.1.1.1, phase=C)

Report saved to: report.json
```
