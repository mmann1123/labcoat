---
name: labcoat-plan
description: >
  Stage 3 of a labcoat study: design experiments in plan mode, each with a falsifiable prediction, a leakage-proof
  split, a data contract, uncertainty, baselines and the next step for either outcome; register them before running.
  Use for "plan experiments", "design the study", "what should we run", /labcoat-plan.
---

Stage 3: decide what would change our mind, before seeing any result.

## Steps

1. Enter plan mode (EnterPlanMode). Read `question.md`, `gaps.md`, `decisions.md`.
2. For each experiment write `experiments/<e###>/spec.md` with:
   - hypothesis (H-id) and the **result that would refute it**, as a number range on a named metric
   - data and split: unit, holdout type, buffer or time cut, how groups are formed; why this split tests the claim
   - **data contract** `contract.json` (below): every preprocessing step on both the training and the inference path
   - metric, uncertainty (bootstrap CIs over the unit that is independent, seeds), and the comparison test
   - baselines, including the dumb one (majority class, linear model) and the strongest published one
   - controls for the obvious confound (a missingness or distribution difference between train and holdout gets an observed vs missing subset score)
   - compute estimate, and what we do next if the result is positive, negative, or null
3. Add each to `labcoat/experiments.md` (`## E-### title`, status planned, spec, contract, hypothesis) and run `lc register E-###`. Mark open-ended poking at the data `status: exploratory`: it needs no spec and no registration, and it can never confirm a finding or feed the paper. A spec changed after results exist is flagged by `lc check state` (S6).
4. Write the plan to the user as a ranked list: needed, strengthens, future work. Exit plan mode for approval.
5. `/labcoat-review` for gate 3 (design review: leakage, confounds, missing baselines, a test that cannot fail). Then `lc gate 3`.

## contract.json

```json
{
  "train_splits": ["train"], "test_splits": ["holdout"],
  "profiles": {"train": "profile_train.csv", "holdout": "profile_holdout.csv"},
  "pipelines": [{"name": "model A", "steps": [
    {"op": "impute", "path": "train",     "operator": "median", "fit_on": "train", "order": 1, "columns": "*"},
    {"op": "impute", "path": "inference", "operator": "median", "fit_on": "train", "order": 1, "columns": "*"},
    {"op": "scale",  "path": "train",     "operator": "standard", "fit_on": "train", "order": 2},
    {"op": "scale",  "path": "inference", "operator": "standard", "fit_on": "train", "order": 2}]}],
  "splits": "splits.csv",
  "holdout": {"type": "spatial", "buffer": 1000},
  "features": "features.csv", "id_col": "id", "target": "label",
  "data_dictionary": "labcoat/data_dictionary.csv",
  "inputs": "E-001",
  "series": [{"file": "data/processed/evi.parquet", "id": ["fid", "point"], "columns": ["EVI_Jan", "EVI_Feb"],
              "raw": {"file": "data/interim/evi_raw.parquet"}}],
  "ack": {}
}
```
Do not hand-write `pipelines` when the code uses the scaffold's `Preprocessor`: call `preprocessor.write_contract("experiments/E-###/contract.json", name="model A")` after `fit()`, and the contract then describes the code that ran. Hand-write it only for code that does not use it, reading the code line by line, and declare each step on both paths even if it never fires in training. `splits.csv`: `id, split, group[, x, y, t]`. Profiles: `python labcoat/lcprofile.py <split file> --out <profile csv>`. `ack` maps a warning (`"D4:B2_09"`) to the decision id that accepts it.
