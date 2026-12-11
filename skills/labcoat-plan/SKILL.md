---
name: labcoat-plan
description: >
  Stage 3 of a labcoat study: design experiments in plan mode as a plain-language design brief the user approves
  and can comment on (questions, inputs, methods, hypotheses); each experiment gets a falsifiable prediction, the study type's
  checklist (a data contract where it has audit items), uncertainty, baselines and the next step for either
  outcome; register them before running.
  Use for "plan experiments", "design the study", "what should we run", /labcoat-plan.
---

Stage 3: decide what would change our mind, before seeing any result.

## Steps

1. Enter plan mode (EnterPlanMode). Read `question.md`, `gaps.md`, `decisions.md` and the lit synthesis. Write nothing yet.
2. **The design brief is the plan.** Write it in the sections listed in `labcoat/design.md` (`lc init` adds the
   file to an older study): the problem, questions, inputs, methods, hypotheses, names (every label such as C1 with
   its plain name), what the outcomes would mean, experiments, still open. Use plain language a co-author outside
   the project could check. Each hypothesis carries what refutes it, as a number range on a named
   metric, and where it is tested. List the experiments ranked: needed, strengthens, future work. Exit plan mode
   for approval; revise and ask again until the user approves.
3. Write the approved brief to `labcoat/design.md`. Tell the user they can edit it or leave `> comment:` lines at
   any point before registration; answer each comment, fold the answer into the text, delete the comment, and carry
   any change into the specs. The brief and the specs must agree.
4. For each experiment write `experiments/<e###>/spec.md` with:
   - hypothesis (H-id) and the **result that would refute it**, as a number range on a named metric
   - the unit of analysis, and why this design tests the claim
   - one section per **spec field** of the experiment's type (`lc types <type>`: the study type, or the experiment's own `- type:`), answered for this experiment. For prediction these are the holdout, metric and uncertainty, baselines, and confounds; for causal the estimand, comparison, specification, uncertainty, and threats and checks; and so on
   - compute estimate, and what we do next if the result is positive, negative, or null
5. Add each to `labcoat/experiments.md` (`## E-### title`, status planned, spec, hypothesis; `- type:` only when it differs from the study type). Mark open-ended poking at the data `status: exploratory`: it needs no spec, no checklist and no registration, and it can never confirm a finding or feed the paper.
6. **Checklist.** For each experiment, with `<type>` the study type in `question.md` (or the experiment's own `- type:`):
   - Read the menu with `lc types <type> --markdown`. Two passes with AskUserQuestion; core items are always on and are only named in the question text.
     1. **Add optional checks.** List every optional item, each description naming its group. Ask multiSelect: "Which optional checks will you add?"
     2. **Skip recommended checks.** List every recommended item. Ask multiSelect: "Recommended checks are kept. Which will you skip?"
   - **Suggest, from this study.** Before asking, judge each item against the spec, `question.md` and the lit synthesis (the holdout, the data size, the claim, what reviewers in this field expect). In pass 1, label the optional items worth adding "(Recommended)" and start their description with the reason in a few words ("Recommended: under 500 rows, one split is noisy"). In pass 2, the default is to keep; label only items that do not fit this design "(Suggest skip)", with the reason. Put labelled items first within their question; otherwise keep menu order. Never label an item without a reason drawn from this study.
   - **Always a way out.** Every question ends with one extra option: "None of these" in pass 1, "Keep all of these" in pass 2. If the user picks it together with items, the items win.
   - Packing rule for each pass: split the list in order into questions of 1 to 3 items (plus the way-out option, so 2 to 4 options), up to 4 questions per call (more calls if needed), and spread the items evenly rather than leaving a question with one. A pass with 0 items is skipped.
   - Run `lc checklist E-### --optional <added optional ids>`; recommended items are always created.
   - For each skipped recommended item ask one question with three options: "not relevant to this design" (`irrelevant`), "not feasible (data, time, budget)" (`infeasible`), "will report as a limitation" (`limitation`), batched up to 4 per call. Run `lc checklist E-### --decline <id> --reason <reason>` for each. The user never types an id.
   - Items marked "one row each" (identifying assumptions, robustness checks) start as one placeholder row, instance `1`. Run `lc checklist E-### --add <id> --instance <name>` for each assumption or check, then plan or replace the `1` row.
   - Fill `plan` for every planned row of the checklist CSV (the `- checklist:` path in `experiments.md`, `experiments/<e###>/checklist.csv`): how this experiment will do that check.
   - If any planned row takes `audit:` evidence, write the data contract (below). A checklist that uses `audit:K` always needs `splits.csv` (`id, split, group[, x, y, t]`), whatever the holdout type.
   - If this experiment will cite runs another experiment makes (a shared baseline, seed spread, bootstrap or subset scores), add `- uses-runs-from: E-###` to its entry now. It is locked at registration; added later it is a P5, and those runs draw a P4 warning (an error at gate 6). Never re-run a script just to tag a copy to another experiment.
7. **Register.** If the checklist or the specs changed anything the brief says, update `design.md` and show the user the
   change. Once they approve the brief as it stands, run `lc register E-###` for each experiment. It records the spec
   sha and the design sha (`design.md`) and locks the checklist rows. A changed spec or brief is flagged by
   `lc check state` (S6), a changed row by P5. Gate 3 refuses an empty `design.md`.
8. `/labcoat-review` for gate 3 (design review: the type's reviewer focus, confounds, a test that cannot fail). Then `lc gate 3`.

## contract.json

Write the contract only when the checklist has an `audit:` item; otherwise skip this section. It lists every preprocessing step on both the training and the inference path.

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
