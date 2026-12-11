---
name: labcoat-audit
description: >
  Audit an experiment's data inputs and holdout: preprocessing fitted on training only, identical train and
  inference paths, fill values in range, missingness shift, units, undeclared nodata, group/spatial/temporal
  leakage, duplicates, target leakage. Use for "check for leakage", "audit the data", "is the holdout clean",
  "why did the model fail on the holdout", /labcoat-audit.
---

`lc audit E-###` also reports the plan rules (P1 to P5) when the experiment has a checklist, and works without a contract then: only the data, leakage and time-series checks that need one are skipped.

1. Find the experiment's `contract.json` (from `labcoat/experiments.md`). If none exists and the code uses the scaffold's `Preprocessor`, generate it with `write_contract()`; otherwise build it by reading the training and inference code: every imputation, scaling, selection and aggregation step, on which path, fitted on which data, in which order. Read the code; do not trust a README.
2. Profile every split: `python labcoat/lcprofile.py <file> --out <exp>/profile_<split>.csv` (CSV with the stdlib; parquet needs pandas).
3. Write `splits.csv` (`id, split, group[, x, y, t]`) if the holdout is group, spatial or temporal. A typed experiment whose checklist uses `audit:K` always needs it, whatever the holdout type: ids shared between training and holdout are caught even in a random holdout.
4. If the data are time series, declare them in the contract (`"series": [{"file", "id", "columns" or "time"+"values", "raw": {"file"}}]`, see the `lc.series` docstring). Pointing `raw` at the series before any filling or smoothing lets labcoat prove that observed values survived processing (T5). This catches a fitted trend or smoother that silently replaced the data.
5. Run `lc audit E-###`. It runs the data (D), leakage (K), time series (T) and model-input (M) checks and writes `labcoat/audits/E-###.json`.
6. Report each hit with its concrete case (column, rows, value, file:line) and the smallest fix:
   - D1/K5 fitted on the holdout: refit on training data only.
   - D2 paths differ: make inference call the same function with the training-fitted object.
   - D3 fill out of range: use a training statistic, mask the step, or train with the gap (month dropout).
   - D4 missingness shift: score observed and missing subsets separately before any claim about transfer.
   - K1 to K4: rebuild the split; K3 needs a buffer at least the spatial autocorrelation range.
   - M1/M2/M7 model inputs out of range, a fill spike, or a gap the model never saw in training: fix the fill, add a missing indicator, train with the gap.
   - T1 to T5 a series that is a trend line, interpolation, forward fill or copy, or whose observed values changed.
7. For every hit that needs the user's choice, ask with AskUserQuestion after the report: one question (tab) per issue, up to 4 per call. Options are the candidate fixes (for example: refit on training only and rerun; state it as a limitation; drop the rows), each with its cost, and the best one marked "(Recommended)". Warnings get an option to accept with a recorded decision. Apply the chosen fixes, write each choice to `labcoat/decisions.md`, and put the D-id in the contract's `ack` for accepted warnings.
8. Re-run until there are no errors. Warnings need a decision id in the contract's `ack`.

## Valid-input checklist (beyond the automatic rules)

Check these by hand when they apply. Write what you checked in the audit notes.
- Joins change row counts as expected (`len` before and after; one-to-many joins duplicate rows).
- Units are declared in `data_dictionary.csv`: reflectance 0 to 1 or 0 to 10000, temperatures in K or degrees C, areas in m2 or ha.
- Fill the `role` column of `data_dictionary.csv` (patterns such as `B*_*` cover a family of columns; a row naming one column beats a pattern). Inputs: `feature`, `covariate`, `treatment`, `fixed_effect` (unit or stratum codes in a causal or experimental model), `trend` (a time index). Never inputs: `id`, `group` (CV folds, clusters), `target`/`outcome`, `label`, `weight`, `meta`, `geometry` (field area, perimeter; coordinates only if the holdout makes them a leak). Pass groups and weights to the fit (`groups=`, `sample_weight=`), not in X, and capture X right before `fit` so a column a later step drops is not counted (M8). Row identifiers among the inputs are M9: drop them, or declare a real one on its own row.
- Dates parse in the intended order (day and month swaps are invisible when no day exceeds 12) and time zones are fixed.
- Coordinates are in the declared CRS, with no lat/long swap (K9 checks against a bbox).
- Sentinel and nodata codes (-9999, 0, 65535) are declared as `missing_codes`, not averaged.
- Labels: the class names are the same between splits, no class appears only in the holdout (K8), and the class shares are reported.
- Aggregation keys are unique (pixel within field, field within tile; T6 checks series ids).
