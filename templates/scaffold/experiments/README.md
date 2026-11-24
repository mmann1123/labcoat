# Experiments

One folder per registered experiment, `E-###-short-slug/`, matching `labcoat/experiments.md`:
`spec.md` (written before running), `contract.json` (data contract), `splits.csv`, profiles, `run.py`, `results/`, `README.md`.
Result files that feed the paper are listed in `labcoat/sources.json` and locked with `lc lock`.
Superseded results move to `archive/` with a decision entry; they are never left beside current ones.
