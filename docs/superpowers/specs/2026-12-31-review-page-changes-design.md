# Review page: open on what changed — design

Status: approved by the owner, 2026-12-31. Size: a small change (the page generator and its theme, plus one
line of the approval stamp's format).

## Why

People review on the HTML page. For an approved document that changes, the page opens on the whole document and names
only the commits and ids that moved, so the reviewer cannot find the change or see what a row said before. Edits to
text without an id are not reported at all. The larger the project, the worse it gets.

**Success:** the reviewer opens the page at a gate, sees every change with its old and new wording, and can decide
without scrolling through unchanged text.

**Not goals:** limiting how large documents grow; changing how changes are written, approved or stored; judging on the
page which changes need approval.

## Approaches

| | What | Trade-off |
|---|---|---|
| A. Markers only | the page opens as today, changed parts highlighted, a "next change" button | smallest, but still opens on the full document |
| **B. Changes first** (picked by the owner, 2026-12-31) | the same markers; opens on only the changed parts under their headings, the full document one click away | some more script in the theme |
| C. A "Changes" tab | every change of every document in one list | quick to scan, but each rule is cut off from its neighbours |

## What the reviewer sees

- **A tab with changes opens on "Only changes"**: the changed parts, each under its own headings and, for a row, its
  table's header. Every gap says how many parts are hidden and opens on a click. **"Everything"** shows the full
  document, markers kept. Choosing "Only changes" again closes what was opened. Previous / next buttons
  walk the changes in both views.
- **Each changed part carries a word, never colour alone**: `New`, `Changed`, `Moved` or `Removed`. In a changed part, removed
  words are struck through and added words highlighted. A removed part shows its old text where it stood.
- **A long changed row** shows the sentences that changed; the unchanged rest folds, open on a click.
- **Each tab shows its number of changes in words** (`18 changes`), in the colour of `Changed`, in place of today's dot.
  No badge means nothing changed. A tab that an active change touches says `Affected`.
- **Data files** (dictionary, DDL, OpenAPI) are marked by line, unchanged stretches folded.
- **A changed diagram** is labelled `Changed` and drawn as it is now, its changed source lines folded under the label;
  the old one is not drawn.
- **A link to a hidden part** opens that part.
- **A document never approved, or with no change since its approval**, opens in full, with no switch.
- **The Change tab** lists the files newest first, only the newest open.
- "Decisions owed" and the commit list stay as they are, but on a tab with changes the items due at later phases fold,
  so that a long list does not push the changes off the first screen. Without scripting, and in print, everything shows, marked.

## How changes are found

- The document as it is now against the document at its last approval: the net difference, uncommitted edits included.
  An edit later undone shows nothing.
- The unit is a table row, a list item, a paragraph, a heading, a code block or a diagram, **with or without an id**.
  Parts with the same id are compared with each other; the rest by position.
- **A part that moved to another section is `Moved`**, with what it was under (owner, 2026-12-31): under "Out of scope"
  the same words mean something else. Another parent item or table counts too; of a section or table that moved whole,
  only its heading or header row is marked. A new order within a section is not a change.
- The header lines (`Status`, `Form`, `Builds on`) are not marked or counted.
- The page's check against its source stays, run on the current text only, so struck-through words cannot hide a
  rendering fault.

## One fix to the approval stamp

The page finds the last approval by the commit that set the `Status:` line. The stamp holds only a date, so a second
approval on the same day changes nothing, and the page keeps counting what that approval already covered. With markers,
the reviewer would be shown approved changes as new.

**Fix:** a further approval on the same day adds its time — `Status: APPROVED · 2026-03-11 16:40 · approved by <name>`
— in every document it covers. `documents.md` and `SKILL.md` say so; `check_docs.py` and the generator accept it.
Documents already stamped are right again from their next approval.

## What it touches

- `skills/rendering-design-docs/`: `render.py`, `theme/` (CSS through `tools/theme/`), `SKILL.md`, `by-hand.md`
- `skills/building-backend-services/`: `documents.md`, `SKILL.md`, `check_docs.py` (the stamp only)
- `tools/tests/`; the demo's page, re-rendered
- `eval/rendering-design-docs/`: scenario 3 gains checks for the markers and the opening view; both skills' READMEs get
  a Pending validation entry

**Verified by** the test suite, and by rendering temporary copies of two real document sets and checking the result in
a browser: every line git reports as changed is marked, and nothing else is.

## Left to the builder

How the old and new parts are matched, how a sentence is cut, the length at which a row folds, class names, and how the
hand-built page (`by-hand.md`) describes the markers. If `render.py` outgrows one file, the comparison goes in its own
module beside it.
