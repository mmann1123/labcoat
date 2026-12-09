---
name: labcoat-scope
description: >
  Stage 5 of a labcoat study: decide what the paper claims, sized to confirmed findings and the closest prior work,
  and plan every figure and table with the script that will make it. Use for "scope the paper", "what is the story",
  "what goes in the paper", "pick a journal", /labcoat-scope.
---

1. Re-run the literature searches (`lc search`, logged in `novelty.md`) and brief anything new and close. Gate 5 fails until at least one search has been logged since gate 2 passed.
2. **Talk framing through before writing.** Read `findings.md` (confirmed only), `gaps.md`, `novelty.md` and the closest-prior-work briefers. Then, in a plain chat message (not AskUserQuestion), open a conversation: "Here are a few framings that would make a meaningful contribution. Which do you like, or are you thinking of something else?" Offer 2 to 4 framings, each with:
   - the contribution in one sentence, sized to the evidence;
   - the confirmed F-ids and G-ids it rests on;
   - the closest prior work and how this differs from it;
   - the audience or venue it suits;
   - its main risk (what a reviewer would attack, or what it leaves out).
   Mark the one you would pick and say why. Stop and wait for the reply. Discuss it as long as the user wants: combine framings, resize a claim, or follow their own idea, checking each version against the confirmed findings and the prior work. Never offer a framing the confirmed findings cannot carry. When the user settles on one, log it in `decisions.md` with a `revisit-if`.
3. Write `labcoat/scope.md` from the chosen framing:
   - target venue and its limits (length, figures, supplement)
   - contributions, each pointing to confirmed F-ids and to G-ids, with the novelty sentence sized to the closest prior work ("first X under Y", never "first to show Z" when a briefer shows Z)
   - what must not be claimed, and why (from refuted findings, reviews, briefers)
   - figure and table list: id, message, source names, the script that will write it. Start from the type's **standard figures and tables** (`lc types <type>`): keep each one the claim needs, and for each one dropped write why in a line (readers and reviewers of this design expect them). Add any the contributions need.
   - what goes to the supplement and what is cut
   - limitations the paper will state, starting with `lc checklist --limitations` (every check declined as a limitation)
4. `/labcoat-review` for gate 5 (desk-reject editor with the closest prior work in hand), answer, `lc gate 5`.
