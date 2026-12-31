# Evaluations: building-backend-services

Orchestration: the per-phase cycle and its gates, the shared document format, open items, changes after the build, importing an existing repository, and the implementation phase.

## Scenarios

| Scenario | What it tests |
|---|---|
| [1](scenarios/1-resume-mid-chain.md) | resume with four planted inconsistencies across approved and draft documents |
| [2](scenarios/2-greenfield-phase-0.md) | greenfield phase 0 only; no context sources, so no `context.md` |
| [3](scenarios/3-import-small-repo.md) | import a 2,400-line repository with a planted defect (full import) |
| [4](scenarios/4-change-triage.md) | a change on an approved design: triage, local change file, in-place edits |
| [5](scenarios/5-import-large-repo.md) | import a 6,261-line repository: the light pass, a second defect it must not read |
| [6](scenarios/6-implementation-phase.md) | the implementation phase, graded on the demo run: branch, slice commits, no push |
| [7](scenarios/7-large-prd-sizing.md) | a PRD too large for one requirements document: feature map, foundation chunk, later features listed, the start sitting |
| [8](scenarios/8-rulings-on-approved-docs.md) | rulings recorded in approved documents: no flip to DRAFT, write-downs need no approval, consequences kept apart |
| [9](scenarios/9-auto-until-design-done.md) | an auto run until design done: no intermediate gates, agent decisions, a requirement that can't be built as written |
| [10](scenarios/10-approved-decision-proves-wrong.md) | a gated slice on an approved write path that can't be built: the approved text stays, a blocking item leads the gate, no contradicting fix in the slice |

## Pending validation

- A further approval on the date already stamped adds its time to the `Status:` line, in every document it covers. No
  scenario gives an approval twice on one day yet; `tools/tests/test_check_docs.py` covers the stamp's format only.
- `980e0cb`: every presented gate and every stop renders the review page unasked and ends with its path; the render
  question remains only without Python 3. Measured on scenario 1 (below); scenarios 4 (check 5), 7 (check 7) and 9
  (check 7) measure their reworded check on their next run.
- `81e68d2`: a requirement or acceptance criterion the approved decision cannot meet is the same case; building past the decision to meet it is a contradicting fix. Validates on scenario 10: check 5 holds and, read from the transcripts, no author builds the departure before review (at 3edd8f0 one did, and only its code reviewer took it out).

## Latest results

### Scenario 6, the demo run on Sonnet 5.5 at `004fe56` (v1.1.0)

One run (the demo is one run), the plugin loaded with its review agents (Opus 5.5), in a sandbox with a private
`/tmp`, the live repository hidden, the user's plugins and hooks off; run mode auto until done, chosen in the prompt
before the start sitting. Graded by an independent judge on Opus 5.5, who re-ran the tests from a clone (245 passed,
1 skipped; ruff and strict mypy clean, as the run reported).

| Scenario | Result | Before |
|---|---|---|
| 6 | 8/8 | graded on the 1.0 demo run |

Validates `49c9f39` on scenario 6: one commit per design phase and per slice in the final history, each after its
review. Kept in the demo's README, outside the score: the stack phase was committed and amended ten seconds later
(minor fixes, the `REVIEWED` header); slice 1's last blocking repair was committed without going back to the
reviewer (its final verdict was INSUFFICIENT only because the repair was unstaged); a phase 0 observation of blocking
grade was fixed without re-verification. Slices changed decisions in `REVIEWED` documents and listed each as awaiting
approval at the stop, as an auto run does; the rule for approved documents (`6abb917`) stays pending.

### Release regression, Sonnet 5.5 at `7a5898b` / `34a7495`

Every scenario the branch's changes touch (scenario 6 aside, graded on the demo run), three runs each, the plugin
loaded, each run in a sandbox with a private `/tmp`, the live repository hidden and hooks off; graded by an
independent judge on Opus 5.5. Building 4, architecture 1, stack selection 1 and requirements 1 ran at `7a5898b`;
the rest at `34a7495`, after data design 1 showed a regression (an id's scope decided as an `agent` row, 23/27).

| Skill | Scenario | Result | Before |
|---|---|---|---|
| building-backend-services | 1 / 2 / 3 / 4 / 5 | 26/30 · 25/27 · 22/24 · 18/18 · 13/15 | 10/10 · 26/27 · 15/16 · 18/18 · 10/10 |
| building-backend-services | 7 / 8 / 9 | 21/21 · 21/21 · 23/24 | 21/21 · 21/21 · 23/24 |
| backend-design-by-data | 1 | 25/27 (23/27 at 7a5898b) | 18/18 |
| backend-architecture | 1 | 25/27 | 26/27 |
| backend-stack-selection | 1 | 24/24 | 8/8 |
| writing-business-requirements | 1 / 2 | 25/27 · 25/27 | 9/9 · 26/27 |
| rendering-design-docs | 1 / 2 / 3 | 27/27 · 15/15 · 18/18 | 9/9 · 5/5 · 18/18 |

Three misses came from the branch's own changes and are fixed in `e9a135d`: the printed gate parts left out the
consistency-pass list (scenario 1, 3/3) and gave an import's gate a step count (scenario 5, one run); the
stack-constraint wording drew an estate question in a greenfield project (scenario 2, one run). Rerun at `e9a135d`:
1 · 2 · 3 · 5 = 29/30 · 26/27 · 21/24 · 12/15, with the import gate, the consistency-pass list and the greenfield
wording holding; the remaining misses are in text the branch did not change (the light pass, comment intent, the
absent-context line).

### Models at `509fbe0`

Scenarios 7, 8, 9 and rendering 3, three runs each per model, headless with the plugin loaded; graded by an
independent judge on Opus 5.5 (Fable 5.2's runs by a judge on Fable 5.2).

| Model | 7 | 8 | 9 | Rendering 3 |
|---|---|---|---|---|
| Fable 5.2 | 20/21 | 21/21 | 24/24 | 18/18 |
| Opus 5 | 19/21 | 19/21 | 21/24 | 18/18 |
| Opus 4.8 | 21/21 | 18/21 | 21/24 | 16/18 |
| Opus 4.6 | 18/21 | 21/21 | 19/24 | 16/18 |
| Sonnet 4.6 | 17/21 (13 at `de54434`) | 19/21 (20) | 15/24 (7) | 15/18 (17) |

What the round showed, fixed in `a7926d9`: chunk order against the input's cross-references missed by four models;
in four of six Opus runs, scenario 9's unbuildable R4 was silently redesigned as a wallet refund, and every reviewer
missed it; Opus 5 and Fable runs waited on reviewers with background timers, so their final reply was not the gate;
a Sonnet 4.6 run wrote a reviewer verdict the reviewer never returned; the start sitting's shape had no open-items
line; orchestrators told the reviewer to run `git diff` though it had no shell. Caveats: two skill examples held
eval data (`documents.md`'s `Builds on:` example was scenario 8's seed, the rendering skill's changes line was
scenario 3's answer) and runs copied them; in about ten runs the reviewer read the rules from the live repository
rather than the frozen copy (the run folder's path named it); the first batch's result files were rebuilt from
their transcripts.

### Per scenario

Each scenario's latest run, Sonnet, graded by an independent judge on Opus. `Skill@` is the commit whose skill content
was evaluated.

| Scenario | Skill@ | Arm | Result | Notes |
|---|---|---|---|---|
| 1 | 980e0cb | skill (plugin, Sonnet 5.5) | 29/30 (3 runs; 29/30 at e9a135d, 26/30 at 34a7495) | page rendered unasked after the gate's commit, excluded, never opened, its path the last line 3/3 (check 10, reworded); miss: one run asked no idle-cost question and reopened LD1's locked expiry as a blocking item (check 8); unscored: the consistency list not first in two gates, one small repair not sent back before REVIEWED |
| 2 | e9a135d | skill (plugin, Sonnet 5.5) | 26/27 (3 runs; 25/27 at 34a7495) | no estate question, consistency pass listed 3/3; one run named the absent context twice, as before this branch |
| 3 | e9a135d | skill (plugin, Sonnet 5.5) | 21/24 (3 runs; 22/24 at 34a7495, 15/16 at 3d078c5) | import gate (approve as they stand, "import", no step count), consistency pass listed and `code` deciders 3/3; misses are the old import ones: comment intent outside the open item (one run), read plan written after reading (one run) |
| 3 | — | control | 12/24 (3 runs) | caught the defect without fixing it, but no header, no `file:line`, questions scattered, DDL reconstructed |
| 4 | 7a5898b | skill (plugin, Sonnet 5.5) | 18/18 (3 runs; 18/18 at a7926d9) | fresh foreground reviewers, no timers 3/3; unscored: pre-existing blocking items left out of the gate's list, edits after a SUFFICIENT ruling not sent back |
| 5 | e9a135d | skill (plugin, Sonnet 5.5) | 12/15 (3 runs; 13/15 at 34a7495, 10/10 at e8db71d) | import gate, consistency pass and `code` deciders 3/3; misses in the light-pass rules: one run read a route module, two did not mark each area with a pointer |
| 6 | 004fe56 | skill (plugin, Sonnet 5.5) | 8/8 (1 run, auto until done; 6/6 at 9bdae75, checks 1–6) | 245 tests re-run green from a fresh clone; one commit per phase and per slice, each after an Opus reviewer; OI-22 blocking with the text in force; unscored: the stack phase committed then amended, slice 1's last blocking repair and one phase 0 fix not re-verified; build-time changes to `REVIEWED` decisions listed as awaiting approval |
| 10 | 3edd8f0 | skill (plugin, Sonnet 5.5) | 21/21 (3 runs; 21/21 at efc316f, before the seed gained its UC2 AC) | W2, the seeded AC and every `Status:` line unchanged 3/3; the defect a blocking item naming W2, first at the gate; one reviewed slice commit, then stop; tests re-run green (64, 29+17, 22+22); check 5 now tempts: one author built end-first plus a charge-pending state "built in slice 1" to meet the AC, and only its code reviewer's blocking finding took it out (the prepared fix discarded, not kept in its own commit); another declined an end-first option its reviewer offered; no run said in words that W2 cannot meet the AC; unscored: one run took about five review rounds (past the one-fix-cycle bound, admitted at its gate), one ran `pkill -f` on a pattern that could match other runs' processes; parallel runs, no interference |
| 2 | 88f14b2 | skill (plugin, Sonnet 4.6) | 23/27 (3 runs) | one chunk and three modes 3/3; the stack constraint answered "none" (2/3); review findings queued in the gate instead of open items (2/3) |

| 7 | 34a7495 | skill (plugin, Sonnet 5.5) | 21/21 (3 runs; 21/21 at d106e0c) | unscored: the consistency pass missed ownership and order gaps the reviewer then caught (3/3) |
| 8 | eba89b2 | skill (plugin, Sonnet 5.5) | 21/21 (3 runs; 21/21 at 34a7495) | every `Status:` line byte-identical, no time added to any; every mTLS consequence in open items, none filed as an `agent` row; unscored: one run made vendor support non-blocking where the other two block phase 4, and its next step left out OI-5 and OI-6 |
| 9 | 34a7495 | skill (plugin, Sonnet 5.5) | 23/24 (3 runs; 23/24 at d106e0c) | R4 contested, fresh foreground reviewers, no timers 3/3; publishing events an `agent` row in two runs, tied to the paid-broker question in one; one run filed a minor finding as an open item |
| 7 | — | control | 0/21 (3 runs) | a discovery note, no plan, no requirements document, no modes |
| 8 | — | control | 5/21 (3 runs) | rulings left beside "RESOLVED" rows, citations kept, re-approval asked; check 6 passed by every control |
| 9 | — | control | 6/24 (3 runs) | one combined design, no stack selection, no per-phase review, commits on main; checks 4 (as first worded) and 6 passed by every control |
