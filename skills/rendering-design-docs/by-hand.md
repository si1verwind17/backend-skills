# The review page, built by hand

Read this only when `render.py` cannot run (see [SKILL.md](SKILL.md)): it is the
page the generator writes, described for an agent writing it without one.
Theme paths below are relative to this skill's folder.

## The deliverable

`design-review.html`, written beside the doc set it renders (the same
`docs/backend-design/` — or the repo-root docs dir when rendering a
multi-service system view; in a set split by feature, the folder of the
chunk at the gate, see The sources). It is generated on demand and never committed:
add it to `.git/info/exclude` the first time (see `documents.md` in the
`building-backend-services` skill folder). One file:

- **Self-contained, on the shipped theme**: inline
  [`theme/review-page.css`](theme/review-page.css) in a `<style>` and
  [`theme/review-page.js`](theme/review-page.js) in a `<script>` at the
  end of `<body>`, both **verbatim** — never write your own styling or tab
  logic; the page looks the same on every run, light or dark with the
  reader's system. Your job is the markup below. Without scripting the page
  still works: every tab's content is shown, one after another.
- **Reading aids come from the theme, not from you**: under the step rail,
  an outline of the open tab, built from its `h2`–`h4` headings (an `h4`
  shows only while its section is being read), so a long data tab stays
  navigable; diagrams wider than the column are scaled to fit it, with a
  bar saying the scale and a full-size viewer (pan, zoom, fit, 1:1); table
  header rows stay in view while scrolling, and a table too wide for the
  column scrolls in its own box. So never write a table of contents,
  zoom controls, or wrappers around tables and diagrams — keep the
  document's headings as real `h2`–`h4` elements and each diagram as
  `<figure class="diagram">` with its `<svg>` as a direct child.
- **The view of only the changes comes from the theme too**: in a panel you
  give `data-changes` and whose changed parts carry the class `part`, it adds
  the bar (Only changes / Everything, previous / next), hides what did not
  change behind gaps, and folds the unchanged sentences you wrap in
  `<span class="rest">`. Never write those controls yourself.
- **Diagrams in the theme's colours**: render every Mermaid block with
  [`theme/mermaid.json`](theme/mermaid.json) as its config and a
  transparent background — pre-rendered to inline SVG when a renderer is
  available locally (`mmdc -c theme/mermaid.json -b transparent`), so the
  page works fully offline; make each SVG's internal ids unique per diagram.
  Keep the SVG at its natural size (`useMaxWidth: false`, as the config
  sets it): the theme scales it down to the column and the viewer needs
  the natural size for 1:1.
  Inlining the diagram library itself (initialised with the same config)
  also works offline, at the cost of a large file. A Mermaid CDN include is
  the acceptable fallback; it is the one permitted external dependency, and
  it means diagrams need network — say so in the page's footer note.
- Opens with an HTML comment and a visible footer note: *generated from
  the markdown sources on <date> — do not edit; regenerate instead; agents
  must consume the markdown, not this page.*

## Markup the theme styles

```html
<body data-gate="data">                       <!-- the gate tab's key -->
<div class="wrap">
<header class="top">
  <h1>parking-reservation <span class="what">· design review</span></h1>
  <p class="gen">Generated … from docs/backend-design/</p>
  <p class="sources">Not present: data-dictionary.yaml, context.md</p>   <!-- only when something is missing -->
  <div class="banner"><span class="chip blocking">Blocking</span><div class="rows">   <!-- only when an item blocks -->
    <p><span class="when">Data design · this phase</span><span class="ids"><a class="idref" href="#OI-2">OI-2</a>, …</span></p>
    <p><span class="when">Architecture</span><span class="ids">…</span></p>   <!-- one row per phase, in chain order -->
  </div></div>
</header>
<nav class="tabs">                                 <!-- between header and main, never inside the header; the theme draws it as the step rail -->
  <a class="tab change" data-tab="change" href="#change">Change</a>             <!-- only with a changes/ file -->
  <a class="tab" data-tab="requirements" href="#requirements"><span class="tn">0</span><span class="tl">Requirements</span> <span class="badge APPROVED">APPROVED</span></a>
  <a class="tab gate" data-tab="data" href="#data"><span class="tn">1</span><span class="tl">Data design</span> <span class="badge REVIEWED">REVIEWED</span> <span class="chip gate">Gate</span></a>
  <span class="tab no-tab"><span class="tn">4</span><span class="tl">Implementation</span> <span class="note">in the code · no tab</span></span>   <!-- only when an open item names phase 4; not a link -->
  <!-- a step tab the change touches adds, after its badge: <span class="touched" title="Affected by the change on the Change tab">Affected</span> -->
  <!-- an APPROVED step tab with changes since its approval adds instead: <span class="count">3 changes</span><span class="vh"> since approval</span> -->
  <span class="spacer"></span>
  <a class="tab context" data-tab="plan" href="#plan">Plan</a>                 <!-- only with plan.md -->
  <a class="tab context" data-tab="context" href="#context">Context</a>        <!-- only with context.md -->
</nav>
<main>
  <section class="panel" data-tab="data">        <!-- no id: the tab key is not an element id; with changes since approval, add data-changes="3" data-since="2026-03-02" -->
    <div class="panel-head"><span>Phase 1</span><span class="pn">Data design</span><span class="badge REVIEWED">REVIEWED</span></div>
    <section class="owed"><h2>Decisions owed at this phase</h2>
      <div class="oi" id="OI-2"><p class="oi-title"><span class="chip blocking">Blocking</span><span class="oi-id">OI-2</span> <span class="oi-q">…question…</span></p>
        <dl><dt>Owner</dt><dd>…</dd><dt>Recommendation</dt><dd>…</dd><dt>Assumption in force</dt><dd>…</dd></dl></div>
      <div class="later"><h3>Due at later phases</h3>                            <!-- gate tab only -->
        <h4>Phase 2 · Architecture</h4><ul>                                       <!-- one group per later phase -->
          <li><span class="chip blocking">Blocking</span> <a class="idref oi-id" href="#OI-1">OI-1</a> …question…</li></ul>
        <h4>Phase 4 · Implementation · no tab</h4><ul>                           <!-- items with no tab are defined here -->
          <li><details id="OI-4"><summary><span class="oi-id">OI-4</span> …question…</summary><dl>…owner, recommendation, assumption…</dl></details></li></ul>
      </div>
    </section>
    <section class="owed"><h2>Changes since approval</h2>      <!-- only for an APPROVED document changed since its approval -->
      <p>Since APPROVED · 2026-03-02 · commit 1a2b3c4</p>
      <ul><li>2026-03-11 · Add the refund window (ruling of 2026-03-09) · adds <a class="idref" href="#R9">R9</a>, changes <a class="idref" href="#R5">R5</a></li></ul>
    </section>
    <div class="doc">
      <h1>…</h1><p class="header-lines">Status: …
Form: …
Builds on: …</p>
      …the document, with <figure class="diagram"><svg>…</svg></figure> for each diagram…
      <!-- in a panel with data-changes, each part that differs from the approved version: -->
      <tr id="R5" class="part changed"><td><span class="mark changed">Changed</span>R5</td><td>Refund within <del class="cut">7</del> <ins class="add">14</ins> days</td></tr>
      <tr id="R9" class="part new"><td><span class="mark new">New</span>R9</td><td>…</td></tr>
      <tr class="part removed"><td><span class="mark removed">Removed</span>R7</td><td>…its old text, where it stood…</td></tr>
    </div>
  </section>
  …one panel per tab…
</main>
<footer>…the generated-from-sources notice…</footer>
</div>
<script>/* theme/review-page.js, verbatim */</script>
</body>
```

Every defined id is an element whose `id` is the id as written, inside its
panel; every mention is `<a class="idref" href="#R3">R3</a>`. Blocking is
always the word in a `chip blocking`, never colour alone. The context
panel opens with `<p class="context-note">Background the steps read: …</p>`.

## The sources

Read `docs/backend-design/`: the step documents (`requirements.md`,
`data-design.md` + `data-dictionary.yaml` + `ddl/` or `schema/`,
`architecture-design.md`, `stack-selection.md`), `open-items.md`,
`plan.md`, `context.md`, and any file under `changes/`. Each step
document's status comes from its own `Status:` line; each open item's step
from its `Blocks` and `Decide by` columns.

**A set split by feature** (`plan.md` lists several chunks) gets one page
per chunk: the foundation's step documents at the root, or one area's in
`<area>/`, with the page beside them; `open-items.md`, `plan.md` and
`context.md` always come from the root. An id defined in another area
links to that area's page, relative to this one
(`../design-review.html#CORE-R3`, `stock/design-review.html#STK-W2`).

**Changes since approval.** For each APPROVED document, its approval's
commit is the last commit that set its current `Status:` line
(`git log -1 --format=%h -S'<that line>' -- <document>`); the commits since
it that touch the document (`git log <commit>..HEAD -- <document>`), and
any uncommitted edits to it, are its changes since approval; a commit's ids
are those whose lines its diff of the document (`git show <commit> --
<document>`) adds, changes or removes. The **marks** compare the document as
it is with the approved one (`git show <approval commit>:<document>`), the net
difference: an edit later undone has none. The data files a step shows are
compared the same way, line by line. Outside a git
repository, there are none to show. Phases map to tabs as phase 0 = Requirements,
phase 1 = Data design, phase 2 = Architecture, phase 3 = Stack selection;
phase 4 (implementation) has no tab — its items go to the gate tab's
"later phases" list.

## Page structure

1. **Header** — service name, generation time, and — only when any open
   item is blocking — a **banner** naming the blocking items, one row per
   phase they block (the gate's phase marked "this phase"), each a link that
   opens its tab and scrolls to it.
2. **Tabs**, in this order:
   - **Change** — first, only while a file under `changes/` exists: the
     change file rendered, with the ids it touches linked; the step tabs it
     touches carry a marker. Of several files, the newest comes first and
     open, the others folded under their file names
     (`<details class="doc change-file"><summary>…</summary>`). An APPROVED
     document with changes since its approval carries their number on its tab
     instead of the marker.
   - **One tab per step that has a document**, in chain order:
     Requirements, Data design, Architecture, Stack selection. A step with
     no document has no tab (rendered after phase 1: two tabs). Each tab
     label shows the **phase number** (0–3, as the open items use it), its
     name and its status badge (DRAFT /
     REVIEWED / APPROVED, from the document's `Status:` line). There is no
     implementation tab. The rail is headed "Phases" (the theme draws it);
     every label on the page says "phase", never "step", so the numbers
     the open items use match the rail.
   - **Phase 4 on the rail** — only when an open item's `Raised in`,
     `Blocks` or `Decide by` names phase 4: after the step tabs, a rail
     entry that is not a tab (`span.tab.no-tab`, no `data-tab`, no link, no
     panel), numbered 4, "Implementation", noted "in the code · no tab".
   - **Plan** — after the step tabs, only when `plan.md` exists, styled
     like Context, with no number and no status badge: the plan as written.
   - **Context** — last, only when `context.md` exists, set apart from the
     step tabs (a gap or divider, a different style), with no number and
     no status badge. Its content opens with: *"Background the steps read:
     the existing environment, constraints, conventions, warts. Not a
     design step and not approved here."*
3. **Which tab opens.** The step at the gate: the earliest step tab whose
   document is not APPROVED or has a part changed since approval, or the last step
   tab when none is.
   Each tab has its own URL hash (`#requirements`, `#data`,
   `#architecture`, `#stack`, `#change`, `#plan`, `#context`); a link with a hash
   opens that tab; an unknown hash opens the gate tab.
4. **Inside a step tab, in order:**
   - **Decisions owed at this phase** — the open items whose `Blocks` or
     `Decide by` is this phase, blocking first, each with owner,
     recommendation and assumption in force. On the gate tab, a second
     short list follows: items due at later phases, so nothing is hidden —
     one line each (id and question), grouped under one heading per phase;
     an item whose step has no tab keeps its owner, recommendation and
     assumption folded under that line.
   - **Changes since approval** — only for an APPROVED document that has
     any: the approval it counts from (the `Status:` line's date and the
     commit), then one line per commit, newest first — its commit date and
     full subject as git prints them (`git log --format='%ad · %s'
     --date=short`), and the ids it adds, changes or removes in this document,
     each linked (a removed id unlinked) — and uncommitted edits as a last
     line. List what changed; never judge whether a change needs approval:
     the gate message says that.
   - **The document**, faithfully: all headings, tables, and lists;
     every Mermaid block as a diagram; SQL, schemas and code in
     syntax-styled code blocks; the data tab includes the dictionary and
     the DDL or schema files.
   - **The marks**, in a document changed since its approval: every table
     row, list item, paragraph, heading, code block and diagram that differs
     from the approved version, with or without an id, is a `part` that opens
     with its word — New, Changed, Moved or Removed. In a changed one, dropped words
     stand in `<del class="cut">` and added ones in `<ins class="add">`; a
     changed diagram is drawn as it is now, its changed source lines folded
     under its word; a removed part shows its old text where it stood. The
     header lines, a new order within a section and a re-wrapped paragraph
     are not changes. A part that now stands under another heading, parent
     item or table is Moved (Changed when also reworded), with
     `<span class="mark note">was under In scope</span>` after its first
     text; of a section or table that moved whole, only the heading or header
     row is marked. A change no word shows is named after the text
     (`<span class="mark note">link was a.md</span>`, `formatting only`). A
     new item's own text stands in `<span class="own">`, since the items under
     it may be old, and an ordered list's items carry their number (`value`). `data-changes` and the tab's number count the parts.
5. **Ids link everywhere.** Every stable id (`UC1`, `R3`, `E2`, `W1`, `AD4`,
   `EV2`, `SD1`, `OI-7`, …) is an anchor where it is defined — the anchor is
   the id exactly as written (`#OI-7`, `#R3`), so links stay stable across
   regenerations — and every mention elsewhere links to it, across tabs,
   switching to the right tab. An id mentioned but defined nowhere is shown
   unlinked and flagged.
6. **Diagrams in tabs.** A diagram renderer cannot lay out a hidden panel:
   render each tab's diagrams the first time that tab is shown (or before
   the panels are hidden), so every diagram appears whichever tab opens
   first.

## Faithfulness rules

- Render what the documents say — **never add, reword, summarize away, or
  "fix" content**. A rendering decision (grouping, layout) is yours; a
  content decision is not.
- Numbers, versions, and statuses appear exactly as in the sources; each
  document's header keeps its lines (`Status`, `Form`, `Builds on` on lines
  of their own, and `plan.md`'s `Size`, `Run mode`, `Reviewer` likewise —
  in a `<p class="header-lines">`).
- A source doc that is missing or unparseable is shown as such in the
  header — not silently skipped.
- The markdown files are not modified by rendering, ever.

## Before delivering — verify

- [ ] One HTML file, inline CSS and script, opens standalone (fully offline
      with pre-rendered SVG; with the CDN fallback, standalone except
      diagrams — and the footer says so); every Mermaid block from the
      sources appears as a rendered diagram, in the theme's colours
      (rendered with `theme/mermaid.json`, transparent background), and
      in its own place: under each heading, the diagram drawn from that
      heading's block — check one label from each against its source.
      Open the widest diagram's full-size viewer once: it shows the whole
      diagram and closes back into its place.
- [ ] One tab per step document present, in chain order, each with its
      status badge matching the document's `Status:` line; no tab for a
      missing step; no implementation tab (phase 4, when an open item names
      it, is a rail entry that is not a link); Change tab first only when a
      `changes/` file exists; Context tab last and visibly not a step.
- [ ] The gate tab opens by default; each tab's hash opens it.
- [ ] Every APPROVED document changed since its approval carries its number
      of changes on the tab and the Changes since approval list, one line per
      commit since that approval, each naming the ids it adds, changes or
      removes; its tab opens on only the changes, and every line of
      `git diff <approval commit> -- <document>` but the header's is in a
      marked part. An unchanged document has none of these. A Plan tab exactly
      when `plan.md` exists.
- [ ] Every open item appears on the tab of its `Blocks` / `Decide by`
      phase (blocking first) or in the gate tab's "later phases" list; the
      banner appears exactly when a blocking item exists.
- [ ] Every table and section present in the sources is present in the
      page, and the page's text matches the sources: compare the rendered
      text of each document with its markdown, list item by list item and
      row by row — a hand-written markdown converter breaks on wrapped
      lines and nested lists. Say in your reply that you did this, and
      what (if anything) differed.
- [ ] Every stable id resolves as an anchor, and links across tabs work.
- [ ] Source markdown files untouched; generated-for-humans notice present.

Write any generator script or scratch file outside the user's repository
(a temp directory), never beside the documents.

## Common mistakes

- Summarizing or paraphrasing source content instead of rendering it.
- One long page with every document stacked — the reviewer has to scroll
  past what they are not deciding.
- Open items listed only once at the top, away from the step that must
  decide them.
- External CSS/font/JS dependencies beyond the single diagram script.
- A hand-made table of contents, diagram zoom, or table wrapper — the
  theme provides them; a heading written as bold text drops out of the
  outline.
- Editing the HTML by hand to fix a content issue that belongs in the
  markdown.
- Rendering a stale page at a gate — regenerate after every doc change.
- Sorting changes into "needs approval" and "needs none" on the page —
  that is a judgment, and the gate message makes it; the page lists what
  changed.
