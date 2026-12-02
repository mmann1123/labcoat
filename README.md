<p align="center">
  <img src="assets/labcoat.png" alt="labcoat: a long-haired, unimpressed scientist in glasses and a lab coat, pens in the pocket" width="260">
</p>

<p align="center"><em>Research that has to survive peer review.</em></p>

<p align="center">
  <a href="https://github.com/mmann1123/labcoat/stargazers"><img src="https://img.shields.io/github/stars/mmann1123/labcoat?style=flat-square&color=111111" alt="stars"></a>
  <a href="https://docs.claude.com/en/docs/claude-code"><img src="https://img.shields.io/badge/works%20with-Claude%20Code-111111?style=flat-square" alt="works with Claude Code"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-111111?style=flat-square" alt="MIT license"></a>
</p>

---

You know the one. Long hair, pulled back. Round glasses. Three pens in the coat pocket. Has been in the lab longer than the cluster. You hand over a results table. A long look. No comment. Then one question: which script made row three?

labcoat puts that scientist inside your AI agent.

From then on:

- every number in the paper is traced to a script and a locked result file;
- every citation is traced to a PDF someone actually read;
- every holdout is tested for leakage;
- every stage ends with an adversarial review.

**If it can't be traced, it doesn't go in the paper.**

## Why

You have been here:

1. The table in the paper says 0.87. The results file says 0.84. Nobody knows which run made either.
2. A citation supports your claim. You open the paper during revisions. It says the opposite.
3. The model looks great until you find the test set leaked into preprocessing.
4. A reviewer links a paper from three years ago that already did your study.
5. The bibliography has DOIs that point to someone else's work.
6. A reviewer asks for your code. It no longer produces the figures.

None of these come from bad science. They come from long projects, many files, and no one checking. Agents make it faster to produce all of them.

labcoat turns each one into a rule with a code, and each rule has a test that plants the fault and watches it fire. It was built after one real study hit most of this list ([examples/dogfood-missingness.md](examples/dogfood-missingness.md)).

## What it looks like

You ask your agent to update the results paragraph. labcoat checks the edit before you see it:

```
ERROR [N6] BestF: numbers file says 0.871 but labcoat/numbers.json says 0.842; regenerate
WARNING [N4] paper/article.tex:212 result-looking literal(s) ['0.87'] in prose; use a macro, or % lit-ok: <reason>
ERROR [C6] paper/article.tex:230 smith2021: claim check says contradicts: "transfer accuracy fell sharply when..."
lc check all: 2 error(s), 1 warning(s)
```

The agent fixes what it can: it regenerates the number from the script and rewrites the sentence the paper doesn't support. Anything it can't fix comes back to you. You find out now, not in the reviews.

## Quick start

```
/plugin marketplace add mmann1123/labcoat
/plugin install labcoat@labcoat
```

**Starting a new paper?** Run `/labcoat-start` in an empty repo. You get a standard layout, a `question.md` with hypotheses that say what would prove them wrong, and the six stages below.

**Halfway through a paper?** Most people are. Run `/labcoat-start` and choose to map the existing project: labcoat proposes moves in a table and you approve them one group at a time, or you add its folders alongside yours without moving anything. Or skip setup and run `/labcoat-audit` to see what fails today. It never moves or overwrites a file without asking.

## Who it fits

| | Works today | Notes |
|---|---|---|
| **Analysis code** | Python, R | Any script runs through `lc run`, which records the commit, seed and environment. Results become manuscript numbers through `prov` in Python or `prov.R` in R: same calls, same checks. |
| **Manuscripts** | LaTeX, Markdown, R Markdown, Quarto | LaTeX gets `\nBestF` macros; the others use `{{BestF}}` placeholders, filled before you knit. Code chunks are skipped, figures from `include_graphics()` are checked, and inline `` `r x` `` results are flagged because they bypass the trace. |
| **Word, Google Docs** | No | Numbers and citations can't be traced inside them. Write in one of the formats above and convert at the end. |
| **Study types** | Prediction, causal inference, experiments, measurement and evidence synthesis, each with a menu of best-practice checks (some always on, the rest your choice) that must be backed by recorded evidence. | Citation, number and replication checks apply to any empirical paper. Leakage and data checks matter less if you don't predict anything. |

## Who writes the paper

You do. `/labcoat-draft` can draft sections, but every number in them comes from a script and every citation in Results and Discussion from a quote you can check. You read the claims, you sign the paper, and you disclose AI use the way your venue asks. labcoat makes that statement easy to write: the replication package lists what ran and where each number came from.

## Words you'll see

- **Gate:** the check that closes a stage. `lc gate N` refuses while a review has an unanswered BLOCK.
- **BLOCK:** a reviewer objection serious enough to stop the stage. It needs an answer first: fixed, refuted with a check, or stated in the paper as a limitation.
- **Briefer:** a short note on one paper, written from its PDF, with quotes and page numbers.
- **Finding:** a result labcoat has confirmed through an audit. Only confirmed findings go in the paper.
- **Registered spec:** an experiment written down before it runs. Editing it afterwards is flagged.
- **Checklist:** the study type's menu of checks for one experiment, with a plan before it runs and evidence after. `lc check plan` fails a finished experiment's check that has none.
- **Data contract:** a small file describing how one experiment's data was split and preprocessed, so leakage can be checked.

## Six stages, each closed by a gate

| Stage | Command | Produces | Gate checks |
|---|---|---|---|
| 1 Question | `/labcoat-start` | repository layout, `question.md` (hypotheses with "wrong if"), a question-specific briefer template | self-check: question, refutable hypotheses, holdout (review optional) |
| 2 Literature and gaps | `/labcoat-lit` | search log, screening trail, open-access PDFs fetched, a download list for the rest, briefers with quotes and pages, verified `.bib`, `gaps.md` | **prior-art hunter** searches independently for the paper that already did this |
| 3 Experiment plan | `/labcoat-plan` (plan mode) | registered specs and data contracts | design review: leakage, confounds, missing baselines |
| 4 Run and confirm | `/labcoat-run` | audits before results, locked sources, findings ledger, follow-ups | **blind read**: the reviewer sees results, not our findings |
| 5 Scope | `/labcoat-scope` | claims sized to confirmed findings and closest prior work | desk-reject editor |
| 6 Write | `/labcoat-draft` | generated numbers, tables and figures; claim checks in Results and Discussion; copyedit; clean rebuild; `REPLICATION.md` | Reviewer 2, every check at strict |

`/labcoat-review` and `/labcoat-audit` work at any time, and `lc status` says where things stand. Only `lc gate N` advances a stage, and it refuses while a review has an unanswered BLOCK.

## FAQ

**Will it slow me down?** Yes. So does a desk reject.

**Do I have to use all six stages?** No. `/labcoat-review` and `/labcoat-audit` work on any project, any time. `lite` mode only warns.

**Does it read papers for me?** It fetches the open-access ones and makes a list of the rest. Then someone reads them. No paper is summarized from an abstract or from memory.

**My advisor uses Word.** Send them the PDF. Or render to .docx with Pandoc or Quarto at the end; labcoat only needs the source.

**Why the face?** That is the face of Reviewer 2 reading your Table 3.

## Everything else

Every rule and its code, the `lc` commands for literature search, runs and replication, the hooks, and notes for contributors are in [docs/reference.md](docs/reference.md).

The design borrows from [Ponytail](https://github.com/DietrichGebert/ponytail): one terse always-on skill, a handful of commands, hooks that keep the rules alive through long sessions, and checkers that make the rules hard to skip.

## License

MIT.
