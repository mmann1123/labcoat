---
name: labcoat-run
description: >
  Stage 4 of a labcoat study: show the user the registered design, run registered experiments, audit inputs and leakage before reading results, lock
  result files, record findings as candidates, confirm them, and propose follow-ups. Use for "run the experiment",
  "what do the results show", "is this real", "add a finding", /labcoat-run.
---

Stage 4: results earn their status.

## Steps

1. **Show the design before running.** For each experiment about to run, show the user a short brief drawn from
   `labcoat/design.md` and its spec, not re-derived: the hypotheses it tests and what refutes each, the inputs and
   holdout, the methods compared, the compute estimate, and anything changed since registration (`lc check state`
   S6 lines). Ask with AskUserQuestion: run it, or stop to revise. Revising means back to `/labcoat-plan` for the
   brief and spec, a decision entry, and `lc register` again. Ask once per batch of experiments, not per seed.
2. Run only registered experiments (`experiments.md`, spec sha recorded). Changing the spec first means a decision entry and `lc register` again. Exploring is fine at any stage: give the experiment `status: exploratory`; its results can suggest but never confirm a finding or feed the paper (S4, R7).
3. Commit, then run every step that produces a result through `lc run`. It works for any language: `lc run --experiment E-### --seed 1 --in data/processed/x.parquet --out experiments/E-###/results -- python run.py` (or `-- Rscript run.R`, `-- conda run -n env python ...`). It records the commit, seed (exported as `LABCOAT_SEED`; read it in the code), inputs, outputs, timing and a snapshot of the environment (pip, conda, R sessionInfo and renv.lock, Julia, OS, GPU). Uncommitted code is refused.
4. When the checklist has an `audit:` item (always for prediction), profile what the model actually receives: `prov.capture("E-###", "train", X_train)` before fitting, then the same for each evaluation split (the scaffold's `Preprocessor.transform(..., capture=(tag, split))` does it). Declare `"inputs": "E-###"` in the contract. Write each split's raw profile with `labcoat/lcprofile.py`. Then run **`lc audit E-###` before looking at scores.** Fix every error; acknowledge a warning only through a decision (`ack` in the contract).
5. Add result files to `labcoat/sources.json` (`{"name": {"path": ..., "script": ..., "feeds": ..., "experiment": "E-###"}}`), review them, `lc lock`. `lc check runs` fails any source that no recorded run produced on committed code.
6. Replicate before you believe: `lc replicate <RUN-id>` replays the run in a clean worktree at its commit and compares outputs (bytes, or numbers within 1e-6 for CSV). A result that does not replicate is not a finding; fix the nondeterminism (seeds, thread counts, unordered sets) first.
7. Record each claim in `labcoat/findings.md` as `candidate`, with evidence `source@sha12`, experiment, date. Write the number as a source reference, not typed.
8. **Surprise check.** For a reversed ranking, a large gap or effect, a result better than the literature, or a suspiciously clean result: run the type's **surprise checks** (`lc types <type>`; for prediction, diff training and inference preprocessing, score observed vs missing subsets, look for one feature or fill that explains it; for causal, look for post-treatment controls, pre-trends and a placebo), and compare with the briefed literature. Log what you checked.
9. Confirm: a finding becomes `confirmed` when its audit passes (`lc check state` enforces S4); a headline finding also needs a review id. Refuted and retracted findings stay in the ledger with the reason.
10. **Follow-ups.** For each finding, propose the next experiment that would most change confidence (the type's **follow-ups** in `lc types <type>`, e.g. a control, an ablation or a second dataset for prediction; a placebo or an alternative comparison group for causal) and register the ones the user accepts, with `motivated-by:` the F-id.
11. **Checklist evidence.** As runs finish, fill each row's `evidence` in the checklist CSV (the `- checklist:` path in `experiments.md`): a `RUN-…` id, a source name, a file path, a `D-###`, or `audit:X`. When an experiment is finished, set `- status: done` in `experiments.md`, then run `lc check plan --experiment E-###` and fix every P error. Gate 4 refuses a confirmatory experiment that is not done, exploratory or abandoned. To add a check, `lc checklist E-### --add <id>` (for an item marked "one row each", also `--instance <name>`). To drop one after registration, ask the three reason buttons (not relevant to this design, not feasible (data, time, budget), will report as a limitation) and run `lc checklist E-### --decline <id> --reason <irrelevant|infeasible|limitation>`.
12. `/labcoat-review` for gate 4: a **blind read**. The reviewer sees results and code, not `findings.md`, and says what the results show and what else could produce them. Every disagreement with our findings is an objection to answer. Then `lc gate 4`.
