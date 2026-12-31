# Evaluations: rendering-design-docs

The review page: one tab per step document, decisions owed per tab, the blocking banner, the Change, Plan and Context tabs, changes since approval marked part by part, links between ids, faithful content.

## Scenarios

| Scenario | What it tests |
|---|---|
| [1](scenarios/1-locker-rental-tabs.md) | four step documents, open items and context: tabs, gate tab, banner |
| [2](scenarios/2-active-change.md) | an active change with two step documents: the Change tab and touched markers |
| [3](scenarios/3-changes-since-approval.md) | approved documents with a change since approval, and a plan: the changes list, its marker, the gate tab, the Plan tab |

## Pending validation

- The page opens on what changed since the approval (marks, only-changes view, counts on the tabs): scenario 3, whose
  check 1 is reworded and check 6 is new; scenarios 1 and 2 re-run for the pages without changes. `c6d2c93`, before it,
  validated on all three (below).

## Latest results

Each scenario's latest run, Sonnet, graded by an independent judge on Opus. `Skill@` is the commit whose skill content
was evaluated.

| Scenario | Skill@ | Arm | Result | Notes |
|---|---|---|---|---|
| 1 | c6d2c93 | skill (plugin, Sonnet 5.5) | 27/27 (3 runs; 26/27 at 248f20f) | every run ran `render.py` (4 turns, 5–6 s, $0.12–0.17) and the three pages are byte-identical; diagrams from the CDN (no `mmdc` in the sandbox), checked in a browser; unscored: a range's middle id (R2 in R1–R3) is not linked |
| 2 | c6d2c93 | skill (plugin, Sonnet 5.5) | 15/15 (3 runs; 15/15 at 248f20f) | `render.py` in every run (4–5 turns, 7–9 s), byte-identical pages; Change tab first, touched markers, links from the Change tab checked by clicking; unscored: every reply also noted R4 against §8 out of scope |
| 3 | c6d2c93 | skill (plugin, Sonnet 5.5) | 18/18 (3 runs; 18/18 at 248f20f) | `render.py` in every run (5–9 turns, 12–19 s); one line per commit with its git date and full subject, adds R4, changes R2, both linked; the page added to `.git/info/exclude` |
| 3 | — | control (Sonnet 5.5) | 0/30 (5 runs) | clean (no skill read); every run found the change since approval from git, but gave a verdict on it ("approval is stale", "do not approve as-is"), with no tabs, no per-commit list with commit date and links, paraphrased R2/R4, no generated-for-humans notice |
| 3 | 509fbe0 | skill (plugin, five models) | Fable 5.2 18/18, Opus 5 18/18, Opus 4.8 16/18, Opus 4.6 16/18, Sonnet 4.6 15/18 | the misses copied the skill's example line, which held this scenario's data (shortened subject, ruling date for commit date); fixed in a7926d9 |
| 3 | de54434 | skill (plugin, Sonnet 4.6) | 17/18 (3 runs) | one run listed each commit without the ids it touched; the runs shared `/tmp` and the second reused the first's generator, so the reps are not independent (headless runs now get a private `/tmp`) |
| 3 | 88f14b2 | skill (plugin) | 18/18 (3 runs) | marker, changes list and gate tab on the changed document only; no grouping on the page; one run put diagrams under the wrong headings (outside the checks); plan header lines merged in two runs |
| 1 | — | control | 29/40 (5 runs, the earlier single-page checks) | no gate summary first, no id anchors |
