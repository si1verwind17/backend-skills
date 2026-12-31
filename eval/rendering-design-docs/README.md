# Evaluations: rendering-design-docs

The review page: one tab per step document, decisions owed per tab, the blocking banner, the Change, Plan and Context tabs, changes since approval marked part by part, links between ids, faithful content.

## Scenarios

| Scenario | What it tests |
|---|---|
| [1](scenarios/1-locker-rental-tabs.md) | four step documents, open items and context: tabs, gate tab, banner |
| [2](scenarios/2-active-change.md) | an active change with two step documents: the Change tab and touched markers |
| [3](scenarios/3-changes-since-approval.md) | approved documents with a change since approval, and a plan: the changes list, its marker, the gate tab, the Plan tab |

## Pending validation

None: the page that opens on what changed since the approval is validated on scenario 1 at `eba89b2` and on
scenarios 2 and 3 at `46864da` (below).

## Latest results

Each scenario's latest run, Sonnet, graded by an independent judge on Opus. `Skill@` is the commit whose skill content
was evaluated.

| Scenario | Skill@ | Arm | Result | Notes |
|---|---|---|---|---|
| 1 | eba89b2 | skill (plugin, Sonnet 5.5) | 27/27 (3 runs; 27/27 at c6d2c93) | `render.py` in every run (4 turns, 5–6 s, $0.14), byte-identical pages; diagrams from the CDN (no `mmdc` in the sandbox), checked in a browser |
| 2 | 46864da | skill (plugin, Sonnet 5.5) | 15/15 (3 runs; 15/15 at eba89b2) | `render.py` in every run (4–5 turns, 4–8 s), byte-identical pages; the "Affected" label (check 3) visible on both step tabs; unscored: its reason is only in a tooltip |
| 3 | 46864da | skill (plugin, Sonnet 5.5) | 21/21 (3 runs; 21/21 at eba89b2) | `render.py` in every run (4 turns, 4–6 s), byte-identical pages; the only-changes view, every gap, "Everything" and the gaps closing again checked by clicking; unscored: a closed open item (OI-1) is not among the changes |
| 3 | — | control (Sonnet 5.5) | 0/30 (5 runs) | clean (no skill read); every run found the change since approval from git, but gave a verdict on it ("approval is stale", "do not approve as-is"), with no tabs, no per-commit list with commit date and links, paraphrased R2/R4, no generated-for-humans notice |
| 3 | 509fbe0 | skill (plugin, five models) | Fable 5.2 18/18, Opus 5 18/18, Opus 4.8 16/18, Opus 4.6 16/18, Sonnet 4.6 15/18 | the misses copied the skill's example line, which held this scenario's data (shortened subject, ruling date for commit date); fixed in a7926d9 |
| 3 | de54434 | skill (plugin, Sonnet 4.6) | 17/18 (3 runs) | one run listed each commit without the ids it touched; the runs shared `/tmp` and the second reused the first's generator, so the reps are not independent (headless runs now get a private `/tmp`) |
| 3 | 88f14b2 | skill (plugin) | 18/18 (3 runs) | marker, changes list and gate tab on the changed document only; no grouping on the page; one run put diagrams under the wrong headings (outside the checks); plan header lines merged in two runs |
| 1 | — | control | 29/40 (5 runs, the earlier single-page checks) | no gate summary first, no id anchors |
