# Experiment registry

<!-- Register before running. The spec sha is recorded at registration (lc register E-###),
so a spec edited after its results were locked is flagged as a post-hoc change.
Every value is read as written, so keep notes off the field lines. Set `type` by hand only when this
experiment differs from the study type in question.md; lc checklist E-001 records it either way, so the
checklist keeps its menu if the study type changes later. `checklist` is written by lc checklist E-001 (next
to the spec), and `spec_sha` and `design_sha` (the sha of labcoat/design.md, the brief the user approved) by lc register E-001 (do not copy them by hand). `status` is planned, running, done, exploratory or abandoned;
set done when the experiment is finished, as gate 4 requires. `uses-runs-from` names the experiments whose runs this
one cites as its own evidence (a shared baseline, seed spread or bootstrap); set it before lc register, which locks it.
## E-001 short title
- status: planned
- hypothesis: H1
- type: causal
- checklist: experiments/e001/checklist.csv
- spec: experiments/e001/spec.md
- contract: experiments/e001/contract.json
- uses-runs-from: E-ids whose runs this experiment cites (omit when none)
- results: source names in labcoat/sources.json
- motivated-by: F-ids or R-ids for follow-ups
-->
