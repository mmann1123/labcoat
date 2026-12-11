---
name: labcoat-scope
description: >
  Stage 5 of a labcoat study: decide what the paper claims, sized to confirmed findings and the closest prior work,
  and plan every figure and table with the script that will make it. Use for "scope the paper", "what is the story",
  "what goes in the paper", "pick a journal", /labcoat-scope.
---

1. Re-run the literature searches (`lc search`, logged in `novelty.md`) and brief anything new and close. Gate 5 fails until at least one search has been logged since gate 2 passed.
2. **Talk framing through before writing.** Read `findings.md` (confirmed only), `gaps.md`, `novelty.md` and the closest-prior-work briefers. A paper is a choice of what leads, what supports it and what is cut, so work with contributions, not competing framings. Do not start from an existing `scope.md`: start from the widest paper the confirmed findings can carry, then narrow with the user.
   - **The message.** Open with "Here are the contributions this study can make, and how I would combine them." Then:
     - **Contributions**, labelled A, B, C… (2 to 4; merge or drop the weakest beyond that), each with the claim in one sentence sized to the evidence, the confirmed F-ids and G-ids it rests on, the closest prior work and how this differs, the audience it suits, and its main risk.
     - **How they relate**: which depend on, strengthen or conflict with each other ("B and C rest on the post hoc fill; A is what defends them"; "D needs the preprint cited").
     - **Combinations**: 2 or 3 papers, each naming the lead (or co-leads), the supporting contributions and what is cut, with a working title. Mark the one you recommend and say why.
   - **Then two short questions** in one AskUserQuestion call, so the user can click or just reply:
     1. multiSelect "Which contributions should the paper include?": one option per contribution (label "A: <few words>", the description its claim), plus "Something else (I'll describe it)" as the way out. Mark the ones in your recommended combination "(Recommended)". The limit is 4 options, so with 4 contributions put the two most closely linked in one option ("B + C: benchmark and selection").
     2. single-select "Which should lead?": one option per contribution plus "Co-lead, as in my recommended combination" when it has co-leads. Put the recommended lead first, marked "(Recommended)". At most 4 options: drop the least likely lead beyond that (the user can still type it). If the user picks a lead they did not include, include it.
   - **Keep talking.** Draft the title and an abstract outline for the chosen combination and adjust until the user is satisfied: resize a claim, promote or demote a contribution, or follow their own idea. Check every version against the confirmed findings and the prior work; never offer a paper the confirmed findings cannot carry. When the user settles, log the lead, the supporting contributions and the cuts in `decisions.md` with a `revisit-if`.
3. Write `labcoat/scope.md` from the chosen framing:
   - target venue and its limits (length, figures, supplement): a candidate; `/labcoat-draft` confirms it and records the journal's rules in `labcoat/venue.json`
   - contributions, each pointing to confirmed F-ids and to G-ids, with the novelty sentence sized to the closest prior work ("first X under Y", never "first to show Z" when a briefer shows Z)
   - what must not be claimed, and why (from refuted findings, reviews, briefers)
   - figure and table list: id, message, source names, the script that will write it. Start from the type's **standard figures and tables** (`lc types <type>`): keep each one the claim needs, and for each one dropped write why in a line (readers and reviewers of this design expect them). Add any the contributions need.
   - what goes to the supplement and what is cut
   - limitations the paper will state, starting with `lc checklist --limitations` (every check declined as a limitation)
4. `/labcoat-review` for gate 5 (desk-reject editor with the closest prior work in hand), answer, `lc gate 5`.
