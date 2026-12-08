---
name: labcoat-scope
description: >
  Stage 5 of a labcoat study: decide what the paper claims, sized to confirmed findings and the closest prior work,
  and plan every figure and table with the script that will make it. Use for "scope the paper", "what is the story",
  "what goes in the paper", "pick a journal", /labcoat-scope.
---

1. Re-run the literature searches (`lc search`, logged in `novelty.md`) and brief anything new and close. Gate 5 fails until at least one search has been logged since gate 2 passed.
2. Write `labcoat/scope.md`:
   - target venue and its limits (length, figures, supplement)
   - contributions, each pointing to confirmed F-ids and to G-ids, with the novelty sentence sized to the closest prior work ("first X under Y", never "first to show Z" when a briefer shows Z)
   - what must not be claimed, and why (from refuted findings, reviews, briefers)
   - figure and table list: id, message, source names, the script that will write it. Start from the type's **standard figures and tables** (`lc types <type>`): keep each one the claim needs, and for each one dropped write why in a line (readers and reviewers of this design expect them). Add any the contributions need.
   - what goes to the supplement and what is cut
   - limitations the paper will state, starting with `lc checklist --limitations` (every check declined as a limitation)
3. `/labcoat-review` for gate 5 (desk-reject editor with the closest prior work in hand), answer, `lc gate 5`.
