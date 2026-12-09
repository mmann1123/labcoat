---
title: How labcoat works
description: The ideas behind labcoat in plain language. Stages and gates, blind reviews and BLOCKs, traced numbers and citations, and the checks that run on every edit.
---

# How labcoat works

labcoat rests on four ideas. You don't need to remember any commands to use it; Claude runs them. But knowing the ideas tells you why labcoat sometimes says *no*.

## 1. Research moves in stages, and a gate closes each one

A study goes through six stages, in order. Each stage ends at a **gate**: a check that the stage's work is really finished before the next one starts.

```mermaid
flowchart TB
  subgraph r1 [" "]
    direction LR
    S1["1 · Question"]
    S1 -->|gate 1| S2["2 · Literature"]
    S2 -->|gate 2| S3["3 · Plan"]
  end
  subgraph r2 [" "]
    direction LR
    S4["4 · Run"]
    S4 -->|gate 4| S5["5 · Scope"]
    S5 -->|gate 5| S6["6 · Write"]
    S6 -->|gate 6| D(["Submit"])
  end
  r1 -->|gate 3| r2
  style r1 fill:none,stroke:none
  style r2 fill:none,stroke:none
```

The order matters because each stage protects the next:

- You read the literature **before** planning, so you don't plan a study that already exists.
- You write down what would prove you wrong **before** running anything, so results can't quietly reshape the hypothesis.
- You confirm results **before** sizing the claims, and you size the claims **before** writing.

Research isn't really linear, and labcoat allows for that. **Exploratory** experiments can run at any stage; they can suggest things but can never confirm a finding or feed the paper. And you can **reopen** an earlier stage, with the reason written down.

[The six stages](stages.md) walks through each one.

## 2. Every gate has a reviewer who doesn't know your story

At each gate, Claude launches a separate **reviewer** with a specific attack brief. The reviewer sees the files, never the chat or your expectations, so its judgement is blind.

| Gate | Reviewer | Its question |
|---|---|---|
| 1 | self-check (review optional) | Can this question be answered with this data and this design? |
| 2 | **prior-art hunter** | Has someone already done this study? Does a paper fill each claimed gap? |
| 3 | design review | Where could data leak? What confound is uncontrolled? Is there a test that can't fail? |
| 4 | **blind read** | What do these results show, and what else could produce them? It never sees your findings list. |
| 5 | desk-reject editor | Why isn't this new, given the closest prior work? |
| 6 | Reviewer 2 | Claims beyond the evidence, numbers or citations that don't trace, missing limitations. |

### BLOCKs

The reviewer files objections. A serious one is a **BLOCK**, and the gate refuses to open until every BLOCK has an answer of one of three kinds:

```mermaid
flowchart TD
  B["BLOCK raised by the reviewer"] --> F["<b>fixed</b><br/>the commit or file that fixes it"]
  B --> R["<b>refuted</b><br/>a check that shows it's wrong, with its output"]
  B --> L["<b>limitation</b><br/>where the paper says so"]
  F --> G{{gate opens}}
  R --> G
  L --> G
```

There is no fourth answer. "We'll deal with it later" is not available.

## 3. Every number and every citation must trace

This is the core of labcoat. A reviewer, a co-author or you in two years should be able to follow any number or citation back to its source.

![How labcoat traces a paper: every number goes back through a generated macro and a recorded run to locked data; every citation goes back through a claim check and a briefer with quotes to a PDF on disk.](assets/trace.svg)

**Numbers.** No result is typed into the paper by hand. A script reads the locked result files and writes each number as a named value, such as `\nBestF` in LaTeX or `{{BestF}}` in Markdown or Quarto. If the paper and the result file disagree, labcoat says so at once, and recomputes the number from its source to prove it. Every script runs through `lc run`, which records the exact version of the code, the random seed and the software environment, so any result can be replayed later with `lc replicate`.

**Citations.** Every cited paper needs a **briefer**: a short note written from the PDF itself, never from the abstract or from memory, with verbatim quotes and page numbers. labcoat checks that each quote is really in the PDF, on the page given. Every citation also needs a **claim check**: a quote from the PDF that supports your sentence, its page, and a verdict (supports, partial, contradicts, not found). Before submission a second checker, who never sees the first verdict, checks each citation again, and any disagreement is settled by re-reading the page. A sentence that leans on three or more papers at once is flagged, so each claim gets its own citation.

## 4. Checks run all the time, not only at the end

Each kind of mistake labcoat knows about has a **rule code**: N for numbers, C for citations, Q for quotes, K for leakage, D for data, R for replication, and so on. Every rule has a test that plants the mistake and checks the rule catches it.

The checks run at three moments:

```mermaid
flowchart LR
  E["Claude edits the paper"] -->|seconds later| H["number and citation checks<br/>on the edited file"]
  A["Before you look at scores"] --> AU["lc audit:<br/>leakage, data and input checks"]
  G["At each gate"] --> GC["every check for that stage"]
```

When a check fails, Claude sees the message too and usually fixes the problem itself: it regenerates a stale number, or rewrites a sentence the cited paper doesn't support. Whatever it can't fix comes back to you.

### How strict

labcoat has three levels. `/labcoat-start` asks which one you want; lite is the default. Switch any time with `/labcoat full` (or `lite`, `strict`).

| Level | What happens |
|---|---|
| `lite` (default) | labcoat only warns, and gates need no review. Good for trying it or for a project already under way. |
| `full` | Errors stop a gate, and each gate needs its review. |
| `strict` | Warnings count as errors too, and edits that break a check are blocked. Gate 6 always runs at strict. |

## What labcoat won't do

- **Read papers for you.** It fetches the open-access PDFs and lists the rest for you to download. Then someone reads them.
- **Write the paper for you.** It can draft sections, but you read every claim and sign the paper.
- **Move or overwrite your files without asking.** In an existing project it proposes moves in a table and waits for your approval.
- **Make the study good.** It makes it *traceable* and catches known mistakes. The question, the design and the judgement are yours.
