---
name: rendering-design-docs
description: >-
  Use when turning a set of design/requirements documents (requirements.md,
  data-design.md, architecture-design.md, stack-selection.md, or any domain's
  equivalent doc set) into a single HTML review page for a human reader —
  typically to present a review gate. The page is for people only; agents
  keep consuming the markdown.
---

# Rendering design docs

Produce one polished HTML page a human can open and act on at a review
gate — one tab per design phase, so the reviewer reads the phase they are
deciding, not one long scroll through everything. The markdown documents
remain the **only source of truth**: the page is generated from them,
regenerated on any change, never hand-edited, and never read by agents.

## Run the generator

For a document set in the `building-backend-services` format, run:

```sh
python3 <this skill's folder>/render.py docs/backend-design
```

It writes `design-review.html` beside the documents — in a set split by
feature, one page per chunk — adds each page to `.git/info/exclude` the
first time (the page is never committed), and prints each page's path and
the tab it opens on, then one line per finding. It never touches the
markdown. Diagrams are drawn offline with the Mermaid CLI (`mmdc`) when it
is installed; otherwise the page loads Mermaid from a CDN and its footer
says so — never install anything to avoid that. Run it again after every
change to the documents: a page older than its sources misleads the
reviewer.

**A document changed since its approval opens on only its changes**: each
changed part is labelled New, Changed, Moved (to another section) or
Removed, with its old and new words, against the version its last approval
covered; one click shows everything, and each tab carries its number of
changes. The baseline is the
commit that last changed the document's `Status:` line, so the marks are
right only when every approval moved that line (`documents.md`, Changes
since an approval). The page never says which changes need approval.

Act on every finding (exit status 1):

- **A document problem** — an id mentioned but defined nowhere, an id
  defined twice, a step document with no `Status:` line, an
  `open-items.md` without its table: name it in your reply; fix the
  markdown only when the document is yours to edit in this run, then run
  the generator again.
- **"the page's text differs from the source"** — the generator
  mis-rendered that document: quote the finding in your reply. Never patch
  the page by hand; the markdown is right.
- **"mmdc failed"** — the diagrams fell back to the CDN: say that they
  need network.

Exit status 2 wrote nothing: report its message. Reply with each page's
path and every finding.

## Without the generator

When Python 3 is not available, or the documents are not in the
`building-backend-services` format (the generator reads `requirements.md`,
`data-design.md`, `architecture-design.md`, `stack-selection.md`,
`open-items.md`, `plan.md`, `context.md` and `changes/`), build the page by
hand as [by-hand.md](by-hand.md) describes — the same page, on the same
theme.
