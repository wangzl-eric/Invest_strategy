---
name: failure-review
description: >
  Work out why an idea failed in the actual data, and turn that into a better hypothesis, before anyone
  recommends closing it. Use whenever a screen or condition test returns FAIL, an EDA is heading for
  "Recommendation: close", a formal review does not pass its gates, or the user says "failure review",
  "why did X fail", "why didn't it work", "what would make it better", "复盘", "为什么没过", "为什么不 work",
  "哪里没过标准", "加什么逻辑能更好". Six steps and three fixed sections (Where it failed / Why, in the data /
  What to add) plus a comparison of the choices the hypothesis assumed. From card IDEA-094 on,
  `python -m knowledge.shared.eda check` refuses a close without them. Never re-runs a recorded spec.
---

# /failure-review — a failure is where the work starts

The owner, 2026-12-13: "如果检测出来…不 work，你要去实际的数据里面去找…没过标准是哪个地方是重点？为什么没过标准？…再去
back out…应该加入什么逻辑，让它变得更好。而不是说这个信号没用，然后就下一个信号。" And on scope: "你要证明你为什么选出这几个…做对比".

"Refuted, next" is not a conclusion. Do the six steps, write the sections, then recommend.

## The six steps

1. **Idea and why it could work.** Restate the chain in two or three sentences: who is forced to act, the pressure, the
   trace it leaves, the return it should pay.
2. **Where it failed.** Name the link that broke, the number, and the line it was held against. If several failed, name
   the one that decided the result. "IC too low" is not a link.
3. **Why, in the data.** Go case by case: every alarm, episode or worst stretch, the successes as well as the failures.
   Read prices, positions and loss by holding with `/event-study`, never a hand-drawn chart. End with what tells the
   two groups apart, and how many cases stand on each side.
4. **Choices the hypothesis fixed by assumption.** List them: what is protected (whole book, each sleeve, a subset),
   which action (cash, half, a hedge), which trigger. Show the **same events** under the alternatives not picked, with
   the same yardstick and costs. This is description, not a search for the best row. A choice that was never compared is a
   preconception.
5. **Back out what is missing.** One to three refined hypotheses, ranked. Each has its mechanism, what it changes, who
   would pay for it and the data it needs.
6. **Guards.** Below. They hold for every refinement.

## What to write

For an EDA: `eda.md` section 9 (the template has it). For a screen, condition test or review: the same headings in the
notebook's Exploration section, in cells tagged `report`, so they reach the report as a post-hoc addendum.

| Heading, word for word | Holds |
|---|---|
| `### Where it failed` | step 2 |
| `### Why, in the data` | step 3 |
| `### Scope comparison` | step 4: a table with the chosen scope and at least one alternative; or one line, `Scope comparison: not applicable - <why no choice was fixed by assumption>` |
| `### What to add` | step 5, or why no next hypothesis exists |

Write real numbers and dates. A sentence that would fit any failed idea says nothing.

## Guards

- **A refinement is a new idea, counted in the same family.** After a recorded test, start it with
  `python -m alpha_research.ideas fork <IDEA> --from <spec> --stage <stage>/<name> …`. An EDA closed before any recorded
  test has no saved stage to fork: write the card with `/idea-card`, in the parent's family, linked to it, and say
  "derived after results".
- **The recorded spec is never re-run** with a tweak (DX52), and its verdict stays.
- **Read the training period only,** to 2021-12-31. The holdout stays untouched, also "just to look".
- **The case-by-case reading adds no P7 look.** Pairing a signal with later returns to judge its power is a look: it
  counts, and the cap is three.
- **Do not fit one event.** A rule that only repairs March 2020 is a description of March 2020. Say what it does in the
  other cases.
- **Too few events to tell is an honest answer.** Say so, give the count, and name the data that would change it.

## What is enforced

`python -m knowledge.shared.eda check IDEA-0NN` exits 1 when an `eda.md` says `Recommendation: close` and a section is
missing or empty, or the comparison is missing (`knowledge/shared/eda/failure_review.py`; cards from IDEA-094).
`python -m alpha_research.lead deliverable IDEA-0NN --level eda`, the lead's check before the decision, runs the same
gate. Both read the form. Whether the diagnosis is right is for the lead to judge.

After a screen, condition test or review no command checks these sections yet. The rule is the same.
