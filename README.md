# Berth and Quay Crane Joint Optimization Demo

This repository contains a reproducible course-design style implementation for a berth allocation and quay crane quantity assignment problem. The case background is an automated container terminal with a continuous quay, multiple container vessel calls, ETA/ETD time windows, vessel lengths, and a fixed quay crane capacity.

The project implements a hybrid genetic algorithm named `BA_QCGA` and compares it with simple FCFS and GA baselines. It also includes generated CSV outputs and browser-based visualization pages.

## Contents

- `src/berth_qc_scheduler.py`: core model, greedy decoder, baseline policies, and genetic algorithm.
- `scripts/run_berth_qc_experiments.py`: runs 7-day and 14-day scenarios and writes result CSV/SVG/HTML files.
- `scripts/validate_berth_qc_outputs.py`: checks berth overlap and quay crane capacity feasibility.
- `scripts/build_three_demo.py`: builds a Three.js visualization page from generated dashboard data.
- `data/`: anonymized/reproducible planning instances derived from public terminal facts, public service schedule evidence, public vessel particulars, and simulation assumptions.
- `docs/DATA_DESCRIPTION.md`: provenance and field definitions for the released dataset.
- `outputs/`: selected generated results, figures, and visualization pages.

## Data Notice

The included vessel calls are not terminal internal production records and are not Shipxy historical ATA/ATB/ATD exports. They are reproducible planning instances constructed from public terminal parameters, public service schedule evidence, public vessel particulars, and deterministic workload estimation rules.

No API keys, private credentials, screenshots of logged-in services, Word reports, PDFs, student identifiers, or local desktop paths are included.

## Run

Python 3.10+ is sufficient. The core experiment uses only the Python standard library.

```bash
python scripts/run_berth_qc_experiments.py
python scripts/validate_berth_qc_outputs.py
```

Open the visualization pages directly in a browser:

- `outputs/scheduler_dashboard.html`
- `outputs/demo/three_scheduler_demo.html`

For the Three.js page, network access is required because Three.js modules are loaded from a CDN.

## Model Summary

Each vessel call has an arrival time, due time, length overall, estimated workload, preferred berth position, and quay crane lower/upper bounds. The decoder schedules vessels on a continuous quay with no spatial overlap, fixed total quay crane capacity, integer quay crane assignment, and a processing time function with multi-crane interference.

The main objective penalizes waiting time, departure delay, and deviation from preferred berth position. Quay crane quantity affects the solution through processing time and capacity constraints rather than through an explicit crane-hour cost.

## License

Code is released under the MIT License. Data and generated figures are provided for academic demonstration only.
