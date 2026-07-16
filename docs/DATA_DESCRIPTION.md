# Data Description

This repository releases a public, reproducible planning dataset for a berth allocation and quay crane quantity assignment case study.

## Data scope

- `data/planning_instance_7d.csv`
- `data/planning_instance_14d.csv`
- `data/service_schedule_calls_7d.csv`
- `data/service_schedule_calls_14d.csv`

## Provenance

The released vessel calls are not terminal internal production records and are not Shipxy historical ATA/ATB/ATD exports.
They are reproducible planning instances built from public terminal facts, public service-schedule evidence, public vessel particulars, and deterministic workload estimation rules.

## Main fields

- `call_id`: vessel call identifier
- `vessel_name`: vessel name
- `arrival_h`: planned arrival time in hours from scenario start
- `due_h`: target completion deadline in hours from scenario start
- `loa_m`: length overall in meters
- `teu`: nominal vessel capacity
- `workload_moves`: estimated handling workload in moves
- `preferred_pos_m`: preferred berth position along the quay in meters
- `qc_min` / `qc_max`: lower and upper bounds for quay-crane assignment
- `terminal_code`: terminal identifier used in the case study
- `schedule_type`: source class for the scenario construction
- `data_status`: provenance note for public release

## Release note

No API keys, private credentials, student identifiers, local desktop paths, or private screenshots are included in this public folder.

