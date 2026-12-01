# Study Types Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Five study types (prediction, causal, experiment, measurement, synthesis), each with a menu of best-practice
checks in core / recommended / optional tiers, declared per experiment before results and proven with traceable
evidence before gate 4.

**Architecture:** Types are JSON data files read by one loader (`lc/types.py`). A per-experiment `checklist.csv` is
created from the type's menu and the user's picks (`lc/checklist.py`), locked row by row at registration, and checked
by new P rules (`lc/plancheck.py`) that resolve each row's evidence against runs, sources, files, audits, decisions
and existing rule families. Gates 1, 3, 4 and 6 call these; skills present the menus as clickable questions.

**Tech Stack:** Python 3 stdlib only (existing constraint), unittest, the existing `lc` CLI, Claude Code skills (Markdown).

**Spec:** `docs/superpowers/specs/2026-12-01-study-types-design.md`

## Global Constraints

- Stdlib-only Python in `scripts/` (no new dependencies).
- One generic checker: no `if type == "<name>"` anywhere in `scripts/lc/`; per-type behaviour comes only from the
  type JSON files.
- Tiers are exactly `core`, `recommended`, `optional`. Core items cannot be declined; every core item in the spec
  stays core.
- Evidence kinds are exactly `run`, `source`, `file`, `audit:<D|K|M|T>`, `registration`, `decision`, `rule:<L|R|C>`.
- Decline reasons are exactly `irrelevant` ("not relevant to this design"), `infeasible` ("not feasible (data, time,
  budget)"), `limitation` ("will report as a limitation").
- A study with no `**Study type:**` line behaves exactly as today (prediction, `**Holdout type:**`, contract
  required). All existing tests pass unchanged.
- Each menu group has at most 4 non-core items (one AskUserQuestion multi-select holds 4 options).
- The user never types an id: every decision the tool needs is written by an `lc` command.

## Review Focus

- `checklist.csv` opened and saved in Excel (UTF-8 BOM, CRLF line endings): must still parse. Test in Task 2.
- Evidence cells with stray spaces, trailing `;` or empty segments (`RUN-1; ;D-002;`): empty segments ignored, the
  rest resolved. Test in Task 3.
- `**Study type:**` written as the label ("Causal inference") or in another case ("Causal"): resolves to `causal`.
  Test in Task 1.
- An experiment's `type:` in `experiments.md` edited after its checklist was created: P1 error naming both types.
  Test in Task 3.
- `lc checklist --decline` on a core item: refused with a message, file unchanged. Test in Task 2.

---

### Task 1: Type definitions and loader

**Files:**
- Create: `scripts/lc/types/prediction.json`, `causal.json`, `experiment.json`, `measurement.json`, `synthesis.json`
- Create: `scripts/lc/types.py`
- Modify: `scripts/labcoat_cli.py` (new `types` subcommand, help text)
- Test: `tests/test_types.py` (new file; reuse `wtxt`, `wcsv` from `tests/test_checks.py` as `tests/test_r_and_rmd.py` does)

**Interfaces:**
- Produces:
  - `types.TIERS = ("core", "recommended", "optional")`
  - `types.EVIDENCE = ("run", "source", "file", "audit", "registration", "decision", "rule")` (audit and rule take a
    `:<family>` suffix in type files)
  - `types.names() -> list[str]` (sorted file stems)
  - `types.load(name: str) -> dict` (raises `KeyError` with the valid names for an unknown type)
  - `types.resolve(text: str) -> str | None` (matches a name or label, case- and space-insensitive; `None` if no match)
  - `types.item(t: dict, item_id: str) -> dict`
  - `types.render_markdown(name: str) -> str` (menus as in the spec: groups, `C`/`R`/`O` marks, item text)
  - `types.study_type(study) -> str | None` (reads `**Study type:**` from `labcoat/question.md` via `resolve`)
- Type file schema: `name`, `label`, `examples`, `question_fields: [{field, hint}]`,
  `items: [{id, text, tier, group, evidence: [kind...], many?: bool}]`, `review: {"3": str, "4": str}`.

Item ids, tiers and evidence (the spec's menus; groups regrouped where a group had more than 4 non-core items).
`a+b` lists the evidence kinds an item accepts: any one valid token of an accepted kind satisfies it.

| Type | Group | id: tier, evidence |
|---|---|---|
| prediction | Validation | `holdout`: core, file+audit:K · `leakage`: core, audit:K · `contract`: R, audit:D · `inputs`: R, audit:M · `nested_cv`: O, run · `external`: O, run |
| | Baselines | `dumb_baseline`: R, run · `published_baseline`: R, run · `ablation`: O, run |
| | Uncertainty | `unit_uncertainty`: R, run · `seeds`: R, run · `calibration`: O, run |
| | Robustness | `missing_subsets`: R, run · `subgroups`: O, run · `label_noise`: O, run |
| causal | Identification | `spec`: core, run · `assumptions` (many): core, run · `pretreatment_controls`: R, decision+run · `dag`: O, file |
| | Inference | `clustered_se`: R, decision+run · `spatial_se`: O, run · `multiple_testing`: R, run · `randomization_inference`: O, run |
| | Robustness | `placebo`: R, run · `robustness` (many): R, run · `unobserved_confounding`: R, run · `alt_estimators`: O, run |
| | Reporting | `heterogeneity`: O, run · `preregistration`: O, registration · `spec_curve`: O, run |
| experiment | Design | `randomization`: core, decision+run · `power`: R, run+file · `preregistration`: O, registration · `blocking`: O, decision |
| | Integrity | `balance`: core, run · `attrition`: R, run · `manipulation_check`: O, run · `blinding`: O, decision |
| | Analysis | `itt`: core, run · `multiple_outcomes`: R, run · `complier`: O, run · `covariate_adjusted`: O, run |
| | Reporting | `deviations`: R, decision · `consort`: O, file · `heterogeneity`: O, run |
| measurement | Reference data | `independent_reference`: core, audit:K · `sampling_design`: R, decision+file · `second_interpreter`: O, run+file |
| | Accuracy | `design_accuracy`: core, run · `class_accuracy`: R, run · `independent_product`: O, run |
| | Estimation | `estimate_uncertainty`: R, run · `survey_design`: O, run · `model_vs_design`: O, run |
| | Trends | `autocorrelated_trend`: O, run · `change_validation`: O, run |
| synthesis | Protocol | `search`: core, rule:L+file · `screening`: core, rule:L · `protocol`: R, registration |
| | Screening | `second_screener`: R, file+decision · `grey_literature`: O, file · `citation_chasing`: O, file |
| | Appraisal | `risk_of_bias`: R, file · `grade`: O, file |
| | Analysis | `effect_sizes`: R, source · `heterogeneity`: R, run · `publication_bias`: O, run · `sensitivity`: O, run |
| | Further analysis | `subgroups`: O, run |

`question_fields`: prediction `Holdout type`; causal `Estimand`, `Treatment`, `Outcome`, `Identification strategy`;
experiment `Randomization unit`, `Arms`, `Primary outcome`; measurement `Quantity measured`, `Reference data`,
`Sampling design`; synthesis `Review question`, `Databases`. Each gets a one-line hint.

`review` briefs (one or two sentences each, the implementer writes them). Gate 3 attacks the design, gate 4 is the
blind read:
- prediction: today's leakage and baseline focus.
- causal: the assumption most likely to fail and the confounder that would produce the estimate.
- experiment: randomization integrity, attrition and analysis drift from the plan.
- measurement: whether the reference data is truly independent and probability-sampled.
- synthesis: missing databases, screening bias, and study quality driving the pooled estimate.

Every brief ends with "Scrutinise every declined item."

- [ ] **Step 1: Write the failing tests** in `tests/test_types.py`, class `TestTypes`:
  - `test_all_types_load`: `types.names() == ["causal", "experiment", "measurement", "prediction", "synthesis"]`.
    Each loads, item ids are unique, every tier is in `TIERS`, and every evidence kind's base (before `:`) is in
    `EVIDENCE`.
  - `test_each_type_has_core_and_fields`: each type has ≥1 core item, ≥1 question field, and review keys `{"3", "4"}`.
  - `test_groups_fit_one_question`: for every type and group, the number of non-core items is ≤ 4.
  - `test_spec_core_items`: the core id sets equal the table above (for example causal == `{"spec", "assumptions"}`).
  - `test_resolve`: `resolve("Causal inference") == "causal"`, `resolve(" CAUSAL ") == "causal"`,
    `resolve("prediction") == "prediction"`, `resolve("vibes") is None`.
  - `test_study_type_from_question`: a question.md with `**Study type:** Causal inference` returns `"causal"`, and one
    with no such line returns `None`.
  - `test_render_markdown`: `render_markdown("experiment")` contains `"Pre-registration"` and the core mark `C` next to
    `balance`'s text.
  - `test_cli_types`: `lc types` lists all five names, and `lc types causal` prints the fields, the menu and both
    briefs.
- [ ] **Step 2: Run** `python -m unittest discover -s tests -p 'test_types.py' -v`. Expected: FAIL (`No module named 'lc.types'`).
- [ ] **Step 3: Write the five JSON files and `scripts/lc/types.py`** with the interfaces above. `types.py` locates
  files relative to `__file__`. Add `lc types [NAME] [--markdown]` to the CLI, plus a help-text line.
- [ ] **Step 4: Run** the same command. Expected: PASS. Then run `python -m unittest discover -s tests`. Expected: all pass.
- [ ] **Step 5: Commit** `git commit -m "Study types: type definitions, loader, lc types"`.

### Task 2: Checklist files, picks, declines and locking

**Files:**
- Create: `scripts/lc/checklist.py`
- Modify: `scripts/lc/util.py` (add `next_id`, `set_field`), `scripts/lc/state.py` (`register` uses `set_field` and
  locks the checklist), `scripts/labcoat_cli.py` (`checklist` subcommand)
- Test: `tests/test_types.py` (class `TestChecklist`)

**Interfaces:**
- Consumes: `types.load`, `types.item`, `types.study_type`.
- Produces:
  - `util.next_id(path: str, prefix: str) -> str`: the next free `PREFIX-###` among `parse_entries(path)`
    (`"D-001"` for an empty log).
  - `util.set_field(path: str, eid: str, field: str, value: str) -> None`: replace or insert `- field: value` in that
    entry (logic moved out of `state.register`).
  - `checklist.COLS = ["item", "instance", "tier", "status", "plan", "decision", "evidence", "added"]`. `status` is
    `planned` or `declined`, and `added` is the ISO date a row was added after registration (empty before).
  - `checklist.path_for(study, eid) -> str`: `experiments/<eid lowercased without dash>/checklist.csv`, or the
    `checklist:` field when present.
  - `checklist.create(study, eid, optional: list[str] = (), type_name: str | None = None) -> str`: writes a row for
    every core and recommended item and for each optional id given (one row with `instance` `1` for `many` items).
    It sets `- type:` and `- checklist:` on the experiment entry and returns the path. It refuses when the file exists.
  - `checklist.read(path) -> list[dict]` (tolerates a UTF-8 BOM and CRLF) and `checklist.write(path, rows)`.
  - `checklist.decline(study, eid, item_id, reason) -> str`: refuses core items (`SystemExit` naming the item).
    It appends a decision to `decisions.md`: title `<eid> declines <item>`, `decision:`,
    `reason: irrelevant|infeasible|limitation`, `checklist-decline: <eid>/<item>`, and
    `revisit-if: the design changes so that <item text> applies`. It sets the row's `status=declined` and
    `decision=<D-id>`, and returns the D-id.
  - `checklist.add(study, eid, item_id, instance: str = "") -> None`: appends a row. If the experiment is
    registered, `added` is set to today.
  - `checklist.lock(study, eid) -> None`: writes `<checklist dir>/checklist.lock.json` as
    `{"date": ..., "rows": {"<item>#<instance>": sha12(item|instance|status|plan|decision)}}`.
  - `checklist.limitations(study) -> list[str]`: the item texts of declines with reason `limitation` (read by
    `/labcoat-scope`).
- CLI: `lc checklist E-### [--type NAME] [--optional ID ...]` creates the file. `--decline ID --reason R`,
  `--add ID [--instance NAME]` and `--limitations` work on an existing checklist.
- `state.register(study, eid)`: unchanged return value. When the entry has `checklist:`, it also calls
  `checklist.lock`.

- [ ] **Step 1: Write the failing tests** in class `TestChecklist`. Set up as `Base` in `test_checks.py`, write
  `**Study type:** causal` into question.md, and add an `## E-001` entry with `spec:`.
  - `test_create_core_and_recommended`: `create(st, "E-001", optional=["dag"])` writes rows for `spec`,
    `assumptions`, every causal recommended id and `dag`, and nothing else optional. All statuses are `planned`.
    `experiments.md` gains `- type: causal` and `- checklist:`.
  - `test_type_override`: `create(..., type_name="measurement")` uses the measurement items and writes
    `- type: measurement`.
  - `test_decline_writes_decision`: `decline(st, "E-001", "placebo", "infeasible")` returns `"D-001"`. The row reads
    `status=declined, decision=D-001`. `decisions.md` has an entry with `reason: infeasible` and a non-empty
    `revisit-if:`, and `state.check_state` reports no S3.
  - `test_decline_core_refused`: `decline(..., "spec", "irrelevant")` raises `SystemExit`, and the file bytes are
    unchanged.
  - `test_bad_reason_refused`: reason `"bored"` raises `SystemExit`.
  - `test_excel_saved_csv_reads`: rewrite the file with a BOM and `\r\n`, and `read` returns the same rows.
  - `test_register_locks_rows`: fill `plan` and `state.register(st, "E-001")`, and `checklist.lock.json` has one hash
    per row.
  - `test_add_after_registration_dated`: after registering, `add(st, "E-001", "robustness", "drop 2020")` gives a
    row with `added == today()`.
  - `test_limitations`: after declining with reason `limitation`, `limitations(st)` contains that item's text.
- [ ] **Step 2: Run** `python -m unittest discover -s tests -p 'test_types.py' -v`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement** `util.next_id` and `util.set_field`, refactor `state.register` onto `set_field` (behaviour
  unchanged), then write `checklist.py` and the CLI subcommand as specified.
- [ ] **Step 4: Run** the full suite `python -m unittest discover -s tests`. Expected: all pass, including the
  existing registration tests.
- [ ] **Step 5: Commit** `git commit -m "Study types: checklist files, declines as decisions, row locks"`.

### Task 3: Evidence resolution and the P rules

**Files:**
- Create: `scripts/lc/plancheck.py`
- Modify: `scripts/labcoat_cli.py` (`check plan [--experiment E-###]`, and `plan` included in `check all`)
- Test: `tests/test_types.py` (class `TestPlanCheck`)

**Interfaces:**
- Consumes: `checklist.read`, `checklist.path_for`, `types.load`, `types.item`, `runs.runs`,
  `screen.check`/`runs.check`/`cites.check` for `rule:`, `util.parse_entries`, `util.git`.
- Produces:
  - `plancheck.resolve(study, eid, token: str) -> tuple[str, str | None]`: returns `(kind, problem)` with
    `problem=None` when the token is valid. The kind is inferred from the token:
    - `RUN-…` is `run`: the record exists, `exit == 0` and it isn't dirty. A run whose `experiment` names a
      different experiment is valid but noted as a warning.
    - `D-###` is `decision`: the entry exists in `decisions.md`.
    - `audit:X` is `audit`: `labcoat/audits/<eid>.json` exists and has no error items whose code starts with `X`.
      For `K` and `D`, the experiment's contract must have the needed section (`splits` for K; `profiles` or
      `pipelines` for D).
    - `rule:X` is `rule`: that family's check returns no errors.
    - `http(s)://… (registered YYYY-MM-DD)` is `registration`: the date is earlier than the experiment's first run
      `start`.
    - A name in `sources.json` is `source`: the name is in `sources.lock` and its hash matches.
    - Any other token is `file`: tracked (`git ls-files --error-unmatch`) and not modified (`git status --porcelain`).
      For an item accepting `registration`, the file's first commit date (`git log --diff-filter=A --format=%cs`)
      must also predate the experiment's first run.
  - `plancheck.check(study, eid: str | None = None, stage: int | None = None, level=None) -> Report`. It covers the
    experiments in `experiments.md` that have a `checklist:` and a status other than exploratory or abandoned.
    `stage=3` runs P1, P2 and P5 only. `stage=4`, `stage=6` and `stage=None` run every rule; P3 and P4 apply only
    to experiments whose status starts with `done`.
- Rules (exact codes):
  - **P1:** a core item missing or declined; a core or recommended item of the type with no row; a planned row with
    an empty `plan`; the experiment's `type:` differs from the type its checklist rows came from (rows carry
    `tier`; compare item ids against the type file).
  - **P2:** a declined row whose `decision` is empty or not in `decisions.md`.
  - **P3:** a planned row of a done experiment with no evidence (an empty cell after splitting on `;` and stripping).
  - **P4:** a token that fails `resolve`, or whose kind is not in the item's `evidence` list. For an `audit` token,
    compare `audit:X` with the item's exact `audit:X`.
  - **P5:** compared against `checklist.lock.json`.
    - A locked row removed, or its hashed fields changed: a warning while the experiment isn't done, an error once
      it is.
    - A locked row now declined with a valid decision: always a warning (the reviewer must see it).
    - Rows with `added` set aren't compared.
  - **P4** also warns (not errors) on a run tagged to another experiment.
- Evidence cell parsing: split on `;`, strip, drop empty tokens.

- [ ] **Step 1: Write the failing tests** in class `TestPlanCheck`. The setup is a causal study with E-001
  registered, all core and recommended rows planned, `status: done`, one real committed run made with
  `runs.run(st, [sys.executable, "-c", "pass"], experiment="E-001", outputs=[])`, and a decision D-001 in
  `decisions.md`.
  - `test_clean_passes`: every row's evidence is the run id, plus `D-001` for decision-accepting items. `check` has no
    errors.
  - `test_missing_plan_P1`: an empty `plan` fires P1.
  - `test_core_declined_P1`: a hand-edited `spec` row set to `declined` fires P1.
  - `test_missing_recommended_row_P1`: deleting the `placebo` row fires P1.
  - `test_type_changed_P1`: setting `- type: experiment` in experiments.md fires P1, and the message names `causal`
    and `experiment`.
  - `test_decline_without_decision_P2`: `status=declined` with an empty decision fires P2.
  - `test_no_evidence_P3`: an empty evidence cell on a done experiment fires P3, and the same row while the
    experiment is `running` does not.
  - `test_bad_evidence_P4`: `RUN-nope`, a run with `exit` 1, `D-999`, an uncommitted file and a source missing from
    the lock each fire P4.
  - `test_wrong_kind_P4`: `D-001` on `placebo` (run only) fires P4.
  - `test_messy_evidence_cell`: `" RUN-x ; ;D-001;"` with a valid run resolves both tokens with no P3 or P4.
  - `test_registration_must_predate`: a URL dated after the first run fires P4, and one dated before passes.
  - `test_locked_row_changed_P5`: editing a locked `plan` warns while the experiment is running and errors once it's
    done. Declining a locked row with a decision is a warning. An added row is not reported.
  - `test_audit_family`: an audit file with a `K1` error fails `audit:K` and passes `audit:D`.
  - `test_mixed_study`: the main type is measurement, and E-002 has `type: causal`. Each experiment is checked
    against its own type's items.
  - `test_cli_check_plan`: `lc check plan --experiment E-001` exits 0 on the clean setup and 1 after the P3 edit.
- [ ] **Step 2: Run** `python -m unittest discover -s tests -p 'test_types.py' -v`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement `plancheck.py`** and the CLI wiring as specified. The family map for `rule:` is
  `{"L": screen.check, "R": runs.check, "C": cites.check}`.
- [ ] **Step 4: Run** the full suite. Expected: all pass.
- [ ] **Step 5: Commit** `git commit -m "Study types: evidence resolution and P rules"`.

### Task 4: Gates, compatibility and audit

**Files:**
- Modify: `scripts/lc/state.py` (`gate_checks` for n = 1, 3, 4 and 6; `check_state` S6 includes P5;
  `NEXT[3]` wording), `scripts/labcoat_cli.py` (`audit` works without a contract when a checklist exists), and
  `templates/question.md` and `templates/experiments.md` (new fields as comments)
- Test: `tests/test_types.py` (class `TestGates`); the existing `tests/test_checks.py` stays unchanged

**Interfaces:**
- Consumes: `types.study_type`, `types.load`, `plancheck.check`.
- Behaviour:
  - **G1.** If `study_type` is `None`, today's rule applies (`**Holdout type:**` required). If a type is declared,
    every `question_fields` entry must appear as `**<field>:** <non-placeholder>`. A `**Study type:**` line that
    `resolve` can't read is a G1 error listing the valid names.
  - **G3.**
    - Legacy study (no type): unchanged, plus a warning per experiment without `checklist:` suggesting
      `lc checklist`.
    - Typed study: every confirmatory experiment needs `checklist:` (G3 error), and `plancheck.check(stage=3)`
      runs. A contract is required only when the experiment's checklist has a planned `audit:` item.
  - **G4.** Unchanged audits for experiments with a contract, plus `plancheck.check(stage=4)`.
  - **G6.** As today, plus `plancheck.check(level="strict")`.
  - **`lc audit E-###`.** Runs `audit_contract` when the experiment has a contract, and always runs
    `plancheck.check(eid=E-###)`. It writes the combined report to `labcoat/audits/E-###.json`. It exits with a
    message only when the experiment has neither a contract nor a checklist.
  - **Templates.** `question.md` gains the comment
    `<!-- **Study type:** prediction | causal | experiment | measurement | synthesis (lc types) -->` above the holdout
    line. `experiments.md`'s example gains `- type:` and `- checklist:`.

- [ ] **Step 1: Write the failing tests** in class `TestGates`:
  - `test_g1_typed_fields`: with `**Study type:** experiment` and all three fields filled, gate 1 has no G1 error.
    With `**Primary outcome:**` left as `<...>`, there's a G1 error naming it.
  - `test_g1_unknown_type`: `**Study type:** vibes` gives a G1 error listing `causal`.
  - `test_g1_legacy`: a question.md without a study type but with a holdout passes G1 as today.
  - `test_g3_typed_needs_checklist`: a typed study whose registered experiment has no `checklist:` gets a G3 error.
  - `test_g3_typed_no_contract_needed`: a causal experiment with a checklist and no contract has no G3
    contract error.
  - `test_g3_legacy_warns`: a legacy experiment with a contract and no checklist gets no G3 error, only a warning.
  - `test_g4_runs_plancheck`: a done typed experiment with an empty evidence cell fails `gate_checks(st, 4)` with P3.
  - `test_audit_without_contract`: `lc audit E-001` on the clean causal setup writes `labcoat/audits/E-001.json` with
    `errors == 0`.
- [ ] **Step 2: Run** `python -m unittest discover -s tests -p 'test_types.py' -v`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement** the behaviour above in `state.py` and the CLI, and update both templates.
- [ ] **Step 4: Run** `python -m unittest discover -s tests` and `node tests/hooks.test.js`. Expected: all pass
  (`# fail 0`).
- [ ] **Step 5: Commit** `git commit -m "Study types: gates, legacy compatibility, audit without contract"`.

### Task 5: Skills, README and reference

**Files:**
- Modify: `skills/labcoat-start/SKILL.md`, `skills/labcoat-plan/SKILL.md`, `skills/labcoat-run/SKILL.md`,
  `skills/labcoat-review/SKILL.md`, `skills/labcoat-audit/SKILL.md`, `skills/labcoat-scope/SKILL.md`,
  `skills/labcoat/SKILL.md`, `README.md`, `docs/reference.md`
- Test: `tests/test_types.py` (class `TestDocs`)

**Interfaces:**
- Consumes: the `lc types`, `lc checklist` and `lc check plan` CLI from Tasks 1–3.
- Skill changes. Each skill calls the CLI and never embeds per-type content:
  - **start:** after the research question, ask the study type with AskUserQuestion. Show the four likeliest types
    for the question (the fifth is reachable through "Other"), and give each option a description from the type's
    `examples`. Then write `**Study type:**` and the type's fields (from `lc types <name>`) into `question.md`. For
    a mixed study, record the main type and note that experiments can set their own.
  - **plan:** per experiment:
    - Run `lc types <type> --markdown` and show each group as one multi-select AskUserQuestion. Recommended items
      are pre-labelled "(Recommended)", and core items are named in the question text as always on. Up to 4 groups
      per call.
    - Run `lc checklist E-### --optional <ticked optional ids>`.
    - For each unticked recommended item, ask one AskUserQuestion with the three reasons, then run
      `lc checklist E-### --decline <id> --reason <r>`.
    - Fill `plan` for every planned row, then `lc register`.
    - The contract section applies only when the checklist has an `audit:` item.
  - **run:** fill `evidence` as runs finish (`RUN-…`, a source name, a path, `D-###`, `audit:X`), then run
    `lc check plan` before gate 4. Adding a check uses `lc checklist --add`. Dropping one after registration uses
    the same reason buttons and `--decline`.
  - **review:** for gates 3 and 4, include the checklist with evidence and the type's brief (`lc types <name>`).
    The reviewer is told to scrutinise every declined row.
  - **audit:** `lc audit` also reports the P rules, and works without a contract.
  - **scope:** read `lc checklist --limitations` into `scope.md`'s limitations.
  - **labcoat (main):** the stage table's gate 1 and gate 3 cells mention the study type and the checklist. One line
    under "Never cut": declared checks need evidence.
- README: in "Who it fits", the "Study types" row reads: "Prediction, causal inference, experiments, measurement and
  evidence synthesis, each with a menu of best-practice checks (some always on, the rest your choice) that must be
  backed by recorded evidence." Add one line to "Words you'll see": **Checklist**.
- `docs/reference.md`: a "Study types" section with the P rules, the evidence kinds, and each type's menu, generated
  between the markers `<!-- types:begin -->` and `<!-- types:end -->` from `types.render_markdown` (a small
  `lc types --markdown --all` output pasted in).

- [ ] **Step 1: Write the failing test** `TestDocs.test_reference_matches_type_files`: the text between the markers in
  `docs/reference.md` equals `"\n".join(types.render_markdown(n) for n in types.names())` (whitespace-trimmed). Add
  `--all` to `lc types --markdown`.
- [ ] **Step 2: Run** it. Expected: FAIL (no markers).
- [ ] **Step 3: Edit** the skills, README and reference as specified, and paste the generated menus between the
  markers.
- [ ] **Step 4: Run** the full suite and the hook tests. Expected: all pass.
- [ ] **Step 5: Commit** `git commit -m "Study types: skills, README, generated reference menus"`.
