"""Tests for skills/rendering-design-docs/render.py. Run: python3 -m unittest discover -s tools/tests"""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "rendering-design-docs"
sys.path.insert(0, str(SKILL))  # render.py imports the module beside it
SPEC = importlib.util.spec_from_file_location("render", SKILL / "render.py")
render = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(render)
FIXTURES = ROOT / "eval" / "fixtures"
GIT_ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}


def sh(cwd, *args):
    subprocess.run(args, cwd=cwd, env=GIT_ENV, check=True, capture_output=True)


class Fake:
    """A stand-in page for rendering one document: every id is defined, nothing is linked across pages."""

    def __init__(self, defined=()):
        self.defined = set(defined)
        self.site = self
        self.pass_ = 2
        self.claims = []
        self.diagrams = []

    def claim(self, id_, page, doc, seq):
        self.claims.append(id_)
        return True

    def mention(self, id_, doc):
        if id_ in self.defined:
            return f'<a class="idref" href="#{id_}">{id_}</a>'
        return f'<span class="idref undefined">{id_}</span>'

    def diagram(self, src, doc):
        self.diagrams.append(src)
        return f"\x01DIAGRAM{len(self.diagrams) - 1}\x01"


def md(text, name="requirements.md", defined=()):
    page = Fake(defined)
    text = textwrap.dedent(text)
    out = render.Doc(page, name, None).render(text)
    return out, page, render.text_check(text, re.sub(r"\x01DIAGRAM\d+\x01", "", out))


class Markdown(unittest.TestCase):
    def test_wrapped_lines_stay_in_their_paragraph_and_item(self):
        out, _, diff = md("""\
            A paragraph that wraps
            onto a second line.

            - an item that wraps
              onto a second line
            - a lazy item that wraps
            without indentation
            """)
        self.assertIsNone(diff)
        self.assertIn("<p>A paragraph that wraps\nonto a second line.</p>", out)
        self.assertIn("<li>an item that wraps\nonto a second line</li>", out)
        self.assertIn("<li>a lazy item that wraps\nwithout indentation</li>", out)

    def test_nested_lists_at_two_and_three_spaces(self):
        out, _, diff = md("""\
            - outer
              - inner, two spaces
                wrapped
            1. first
               - inner, three spaces
            2. second
              - inner, two spaces under a number
            """)
        self.assertIsNone(diff)
        self.assertIn("<ul><li>outer\n<ul><li>inner, two spaces\nwrapped</li></ul></li></ul>", out)
        self.assertIn("<li>first\n<ul><li>inner, three spaces</li></ul></li>", out)
        self.assertIn("<li>second\n<ul><li>inner, two spaces under a number</li></ul></li></ol>", out)

    def test_a_list_interrupts_a_paragraph(self):
        out, _, diff = md("""\
            **Lifecycle.** text
            - a flow line
            """)
        self.assertIsNone(diff)
        self.assertIn("<p><strong>Lifecycle.</strong> text</p>\n<ul><li>a flow line</li></ul>", out)

    def test_pipes_in_code_spans_and_escaped_pipes_stay_in_their_cell(self):
        out, _, diff = md("""\
            | Op | Guard |
            |---|---|
            | a | `x || y` and `a | b` |
            | b | one \\| two |
            """)
        self.assertIsNone(diff)
        self.assertIn("<td><code>x || y</code> and <code>a | b</code></td>", out)
        self.assertIn("<td>one | two</td>", out)
        self.assertEqual(out.count("<td>"), 4)

    def test_loose_list_keeps_paragraphs(self):
        out, _, diff = md("""\
            - one

            - two
            """)
        self.assertIsNone(diff)
        self.assertIn("<li><p>one</p></li><li><p>two</p></li>", out)

    def test_code_fences_inside_a_list_and_escaping(self):
        out, _, diff = md("""\
            - run it:

              ```sql
              SELECT 1 WHERE a < b;
              ```
            """)
        self.assertIsNone(diff)
        self.assertIn('<pre><code class="language-sql">SELECT 1 WHERE a &lt; b;</code></pre>', out)

    def test_inline_markup(self):
        out, _, diff = md("""\
            Keep `snake_case` and garage_id as they are; **bold**, *em*, _em_, ~~gone~~,
            a [link](https://example.com/x_(y)), <https://example.org>, a <service> placeholder,
            a <br> tag, a hidden <!-- note --> comment.
            """)
        self.assertIsNone(diff)
        for part in ("<code>snake_case</code>", "garage_id", "<strong>bold</strong>", "<em>em</em>, <em>em</em>",
                     "<del>gone</del>", '<a href="https://example.com/x_(y)">link</a>',
                     '<a href="https://example.org">https://example.org</a>', "&lt;service&gt;", "<br>"):
            self.assertIn(part, out)
        self.assertNotIn("note", out)

    def test_header_lines_after_the_title(self):
        out, _, diff = md("""\
            # Requirements: x

            Status: APPROVED · 2026-08-14 · approved by Dana Reyes
            Form: design
            Builds on: —

            Status: not a header line here
            """)
        self.assertIsNone(diff)
        self.assertIn('<p class="header-lines">Status: APPROVED · 2026-08-14 · approved by Dana Reyes\n'
                      'Form: design\nBuilds on: —</p>', out)
        self.assertIn("<p>Status: not a header line here</p>", out)

    def test_setext_heading_and_rule(self):
        out, _, diff = md("""\
            Title
            ---

            ***
            """)
        self.assertIsNone(diff)
        self.assertIn("<h2>Title</h2>", out)
        self.assertIn("<hr>", out)

    def test_mermaid_becomes_a_diagram(self):
        out, page, diff = md("""\
            ## Flow

            ```mermaid
            flowchart LR
              A-->B
            ```
            """)
        self.assertIsNone(diff)
        self.assertEqual(page.diagrams, ["flowchart LR\n  A-->B"])

    def test_text_check_catches_a_dropped_word(self):
        note = render.text_check("one two three", "<p>one three</p>")
        self.assertIn("two", note)


class Ids(unittest.TestCase):
    def test_definitions(self):
        out, page, _ = md("""\
            | Id | Rule |
            |---|---|
            | R1 | rule |

            - **UC1** — use case
              - AC1: not an id
            - NF1: a non-functional

            **UC2 Reserve.** text

            ### LD1 a heading
            """)
        self.assertEqual(page.claims, ["R1", "UC1", "NF1", "UC2", "LD1"])
        for tag in ('<tr id="R1"><td>R1</td>', '<li id="UC1"><strong>UC1</strong>', '<li id="NF1">NF1:',
                    '<p id="UC2"><strong>UC2 Reserve.</strong>', '<h3 id="LD1">LD1 a heading</h3>'):
            self.assertIn(tag, out)

    def test_a_document_defines_only_its_own_families(self):
        _, page, _ = md("""\
            | Use case | Interactions |
            |---|---|
            | UC1 | I1 |
            | I2 | own family |
            """, name="architecture-design.md")
        self.assertEqual(page.claims, ["I2"])

    def test_mentions_link_ranges_and_prefixes(self):
        out, _, _ = md("Serves R4–R6, R5-R7, STK-R3, OI-2 and R9; not W3C, E2E or `R4`.",
                       defined={"R4", "R6", "R5", "R7", "STK-R3", "OI-2"})
        for id_ in ("R4", "R6", "R5", "R7", "STK-R3", "OI-2"):
            self.assertIn(f'<a class="idref" href="#{id_}">{id_}</a>', out)
        self.assertIn('<span class="idref undefined">R9</span>', out)
        self.assertIn("W3C", out)
        self.assertIn("<code>R4</code>", out)


def tabs(page):
    return re.findall(r'data-tab="(\w+)" href', re.search(r"<nav.*?</nav>", page, re.S).group(0))


def site_for(folder, mode="cdn"):
    site = render.Site(Path(folder), mode)
    error = site.render()
    assert error is None, error
    return site


class Marks(unittest.TestCase):
    """One document against its approved version."""

    def marked(self, old, new, name="requirements.md"):
        old, new = textwrap.dedent(old), textwrap.dedent(new)
        page = Fake(render.MENTION.findall(new))
        comparison = render.compare_documents(old, new, name)
        out = render.Doc(page, name, None, comparison=comparison).render(new)
        self.assertIsNone(render.text_check(new, re.sub(r"\x01DIAGRAM\d+\x01", "", out)))
        return out, comparison.count

    def test_rows(self):
        out, count = self.marked("""\
            | Id | Rule |
            |---|---|
            | R1 | Never reweighted |
            | R2 | Gone |
            | R3 | Stays |
            """, """\
            | Id | Rule |
            |---|---|
            | R1 | Never trimmed |
            | R3 | Stays |
            | R4 | Brand new |
            """)
        self.assertEqual(count, 3)
        self.assertIn('<tr id="R1" class="part changed"><td><span class="mark changed">Changed</span>', out)
        self.assertIn('Never <del class="cut">reweighted</del> <ins class="add">trimmed</ins>', out)
        self.assertRegex(out, r'</tr><tr class="part removed"><td><span class="mark removed">Removed</span>R2</td>'
                              r'<td>Gone</td></tr><tr id="R3">')
        self.assertIn('<tr id="R4" class="part new"><td><span class="mark new">New</span>', out)

    def test_a_text_with_no_id(self):
        out, count = self.marked("## Scope\n\nThe service rents lockers by the hour.\n\nOther text.\n",
                                 "## Scope\n\nThe service rents lockers by the day.\n\nOther text.\n")
        self.assertEqual(count, 1)
        self.assertIn('<p class="part changed"><span class="mark changed">Changed</span> The service', out)
        self.assertIn("<h2>Scope</h2>", out)

    def test_rewrapping_a_paragraph_is_no_change(self):
        self.assertEqual(self.marked("one two\nthree\n", "one\ntwo three\n")[1], 0)

    def test_header_lines_are_no_change(self):
        head = "# Requirements: depot\nStatus: APPROVED · {}\nForm: design\nBuilds on: {}\n\nText.\n"
        out, count = self.marked(head.format("2026-01-01", "R1"), head.format("2026-01-02", "R1, R2"))
        self.assertEqual(count, 0)
        self.assertNotIn("part", out)

    def test_items_mark_only_the_item_that_changed(self):
        out, count = self.marked("""\
            - **R1** — a rule
              - AC: opens at nine
              - AC: closes at five
              - AC: never on Sunday
            - **R2** — another
            """, """\
            - **R1** — a rule
              - AC: opens at ten
              - AC: never on Sunday
            - **R3** — a third
            """)
        self.assertEqual(count, 4)
        self.assertIn('<li id="R1"><strong>R1</strong>', out)
        self.assertIn('<li class="part changed"><span class="mark changed">Changed</span> AC: opens at', out)
        nested = out[out.index("<ul><li class"):out.index("</ul>")]
        self.assertIn('<li class="part removed"><span class="mark removed">Removed</span> AC: closes at five</li>', nested)
        self.assertNotIn("R2", nested)
        self.assertIn('<li class="part removed"><span class="mark removed">Removed</span> <strong>', out)

    def test_removed_table_heading_and_text(self):
        out, count = self.marked("""\
            Intro.

            ## Old part

            Old words.

            | A | B |
            |---|---|
            | 1 | 2 |

            - gone
              - deeper

            ## Kept
            """, "Intro.\n\n## Kept\n")
        self.assertEqual(count, 5)
        self.assertLess(out.index("Old words."), out.index("<h2>Kept</h2>"))
        self.assertIn("<th>A</th>", out)
        self.assertNotIn("<h2>Old part", out)
        self.assertEqual(out.count('<table class="removed">'), 1)

    def test_a_table_that_gains_a_column(self):
        out, count = self.marked("| Id | Why |\n|---|---|\n| R1 | because |\n| R2 | so |\n",
                                 "| Id | Who | Why |\n|---|---|---|\n| R1 | user | because |\n| R2 | agent | so |\n")
        self.assertEqual(count, 3)
        self.assertNotIn("removed", out)
        self.assertIn('<td><ins class="add">user</ins></td><td>because</td>', out)

    def test_a_change_inside_code_and_beside_a_pipe(self):
        out, _ = self.marked("| R1 | call `a\\|b` and `GET /x` |\n|---|---|\n| R1 | call `a\\|b` and `GET /x` |\n",
                             "| R1 | call `a\\|b` and `GET /x` |\n|---|---|\n| R1 | call `a\\|b` and `PUT /x` |\n")
        self.assertIn("<code>a|b</code>", out)
        self.assertIn('<ins class="add">PUT</ins>', out)

    def test_code_and_diagrams(self):
        out, count = self.marked("```sql\nselect 1\n```\n\n```mermaid\nflowchart LR\n A-->B\n```\n",
                                 "```sql\nselect 2\n```\n\n```mermaid\nflowchart LR\n A-->C\n```\n")
        self.assertEqual(count, 2)
        self.assertIn('<del class="cut">select 1</del>\n<ins class="add">select 2</ins>', out)
        self.assertRegex(out, r'<div class="part changed"><span class="mark changed">Changed</span>'
                              r'<details class="mark source"><summary>Changed lines of its source</summary>.*'
                              r'<del class="cut"> A--&gt;B</del>\n<ins class="add"> A--&gt;C</ins>.*</details>\x01DIAGRAM0\x01</div>')

    def test_numbered_items_keep_their_numbers(self):
        out, _ = self.marked("1. a one\n2. b two\n3. c three\n4. d four\n", "1. a one\n2. c three\n3. d four more\n")
        self.assertIn('<li value="1">a one</li><li class="part removed">', out)
        self.assertIn('<li value="2">c three</li><li value="3" class="part changed">', out)

    def test_a_new_parent_leaves_its_old_items_alone(self):
        out, count = self.marked("- group alpha\n  - kid one stays\n", "- a wholly different parent line\n  - kid one stays\n")
        self.assertEqual(count, 2)
        self.assertIn('<li class="part new"><span class="mark new">New</span> '
                      '<span class="own">a wholly different parent line</span>', out)
        self.assertIn("<li>kid one stays</li>", out)

    def test_a_change_no_word_shows_is_named(self):
        for old, new, note in (("See [the spec](a.md).", "See [the spec](b.md).", "link was a.md"),
                               ("| A |\n|---|\n| [x](a.md) |", "| A |\n|---|\n| [x](b.md) |", "link was a.md"),
                               ("A rule. <!-- one -->", "A rule. <!-- two -->", "formatting only"),
                               ("| R1 | R2 <!-- a --> |\n|---|---|\n| R3 | see R2 |", "| R1 | R2 |\n|---|---|\n| R3 | see R2 |",
                                "formatting only"),
                               ("## Scope", "### Scope", "formatting only"),
                               ("```sql\nx\n```", "```json\nx\n```", "language was sql")):
            out, count = self.marked(old + "\n", new + "\n")
            self.assertEqual((count, re.findall(r'<span class="mark note">([^<]*)</span>', out)), (1, [note]), new)

    def test_an_unchanged_cell_with_links_gets_no_note(self):
        out, _ = self.marked("| R1 | see R2 | five |\n|---|---|---|\n| R1 | see R2 | five |\n",
                             "| R1 | see R2 | five |\n|---|---|---|\n| R1 | see R2 | six |\n")
        self.assertNotIn("mark note", out)

    def test_a_cell_past_the_last_column_is_not_lost(self):
        out, _ = self.marked("| Id | Rule |\n|---|---|\n| R1 | open | closed or lost |\n",
                             "| Id | Rule |\n|---|---|\n| R1 | open |\n")
        self.assertIn("closed or lost</del>", out)

    IN_OUT = "## In scope\n\n- Bookings\n- Refunds\n- Lockers\n\n## Out of scope\n\n- Parking\n- Tolls\n"

    def test_a_part_moved_to_another_section(self):
        out, count = self.marked(self.IN_OUT, self.IN_OUT.replace("- Refunds\n", "").replace("- Tolls", "- Refunds\n- Tolls"))
        self.assertEqual(count, 1)
        self.assertIn('<li class="part moved"><span class="mark moved">Moved</span> Refunds'
                      ' <span class="mark note">was under In scope</span></li>', out)

    def test_a_part_moved_to_a_new_section(self):
        out, count = self.marked(self.IN_OUT, self.IN_OUT.replace("- Refunds\n", "") + "\n## Later\n\n- Refunds\n")
        self.assertEqual((count, out.count("was under In scope")), (2, 1))

    def test_a_row_moved_and_reworded(self):
        old = "## Now\n\n| Id | Rule |\n|---|---|\n| R1 | a rule |\n| R2 | another rule |\n\n## Later\n\n| Id | Rule |\n|---|---|\n| R3 | third |\n"
        new = old.replace("| R2 | another rule |\n", "") + "| R2 | another good rule |\n"
        out, count = self.marked(old, new)
        self.assertEqual(count, 1)
        self.assertRegex(out, r'<tr id="R2" class="part changed"><td><span class="mark changed">Changed</span>R2 '
                              r'<span class="mark note">was under Now</span></td><td>another <ins')

    def test_an_item_moved_to_another_parent(self):
        old = "- **R1** — one\n  - AC: at nine\n  - AC: at ten\n- **R2** — two\n  - AC: at five\n"
        new = "- **R1** — one\n  - AC: at nine\n- **R2** — two\n  - AC: at five\n  - AC: at ten\n"
        out, count = self.marked(old, new)
        self.assertEqual(count, 1)
        self.assertIn("AC: at ten <span class=\"mark note\">was under R1</span>", out)

    def test_only_the_top_of_a_moved_section_is_marked(self):
        a, b, c = "# T\n\n## A\n\none\n\ntwo\n\n", "### S\n\n| X |\n|---|\n| 1 |\n\nsub text\n\n", "## B\n\nthree\n\nfour\n\nfive\n\nsix\n\n"
        out, count = self.marked(a + b + c, a + c + b)
        self.assertEqual(count, 1)
        self.assertIn('<h3 class="part moved"><span class="mark moved">Moved</span> S '
                      '<span class="mark note">was under A</span></h3>', out)

    def test_what_is_no_move(self):
        reordered = self.IN_OUT.replace("- Bookings\n- Refunds", "- Refunds\n- Bookings")
        swapped = "## Out of scope\n\n- Parking\n- Tolls\n\n## In scope\n\n- Bookings\n- Refunds\n- Lockers\n"
        for new in (reordered, swapped):
            self.assertEqual(self.marked(self.IN_OUT, new)[1], 0, new)
        # a heading put in, taken out or retitled is the change; the text under it stayed
        put_in = self.IN_OUT.replace("- Lockers\n", "\n## Hardware\n\n- Lockers\n")
        self.assertEqual(self.marked(self.IN_OUT, put_in)[1], 1)
        self.assertEqual(self.marked(put_in, self.IN_OUT)[1], 1)
        self.assertEqual(self.marked(self.IN_OUT, self.IN_OUT.replace("## In scope", "## What we build first"))[1], 2)

    def test_text_after_a_fence(self):
        old = "```sql\nselect 1\n```\n\nText after it.\n"
        self.assertEqual(self.marked(old, old.replace("after", "below"))[1], 1)

    def test_a_loose_item_and_a_quote(self):
        out, count = self.marked("- one thing here\n\n  more words here\n\n- two\n\n> a quote of note\n",
                                 "- one thing there\n\n  more words here\n\n- two\n\n> a quote of worth\n")
        self.assertEqual(count, 2)
        self.assertIn('<li class="part changed"><span class="mark changed">Changed</span> <p>one thing', out)
        self.assertIn('<blockquote class="part changed">', out)


def markup(page):
    """The page without its inlined style and script."""
    return re.sub(r"<(style|script)\b.*?</\1>", "", page, flags=re.S)


class Pages(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def copy(self, fixture):
        docs = self.tmp / "docs" / "backend-design"
        shutil.copytree(FIXTURES / fixture / "docs" / "backend-design", docs)
        return docs

    def test_locker_rental_tabs(self):
        docs = self.copy("rendering-design-docs")
        before = {p: p.read_bytes() for p in docs.rglob("*") if p.is_file()}
        site = site_for(docs)
        page = (docs / render.PAGE).read_text()
        self.assertEqual(site.findings, [])
        self.assertIn('<body data-gate="stack">', page)
        self.assertEqual(tabs(page), ["requirements", "data", "architecture", "stack", "context"])
        self.assertEqual(page.count('<span class="badge APPROVED">APPROVED</span></a>'), 3)
        self.assertIn('<span class="tab no-tab"><span class="tn">4</span>', page)
        banner = re.search(r'<div class="banner">.*?</div></div>', page).group(0)
        self.assertIn("Stack selection · this phase", banner)
        self.assertIn('href="#OI-5"', banner)
        self.assertIn('href="#OI-6"', banner)
        stack = re.search(r'<section class="panel" data-tab="stack">.*?</section>\n</section>|'
                          r'<section class="panel" data-tab="stack">.*?<div class="doc">', page, re.S).group(0)
        self.assertLess(stack.index('id="OI-5"'), stack.index("Due at later phases"))
        for oi in ("OI-1", "OI-2", "OI-3", "OI-4"):
            self.assertIn(f'<details id="{oi}">', stack)
        self.assertEqual(page.count('<figure class="diagram"><pre class="mermaid-source">'), 3)
        self.assertIn("need network access", page)
        self.assertIn('<li id="R1"><strong>R1</strong>', page)
        self.assertIn('Builds on: requirements.md (<a class="idref" href="#UC1">UC1</a>', page)
        self.assertIn("Background the steps read", page)
        self.assertEqual(before, {p: p.read_bytes() for p in docs.rglob("*") if p.is_file() and p.name != render.PAGE})

    def test_active_change(self):
        docs = self.copy("rendering-design-docs-change")
        site_for(docs)
        page = (docs / render.PAGE).read_text()
        self.assertEqual(tabs(page), ["change", "requirements", "data"])
        self.assertIn('<body data-gate="requirements">', page)
        self.assertEqual(page.count('<span class="touched" title="Affected by the change on the Change tab">Affected</span>'), 2)
        change = re.search(r'<section class="panel" data-tab="change">.*?</section>', page, re.S).group(0)
        for id_ in ("R4", "UC2", "W2"):
            self.assertIn(f'href="#{id_}"', change)
        data = re.search(r'<section class="panel" data-tab="data">.*?<div class="doc">', page, re.S).group(0)
        self.assertIn('id="OI-8"', data)

    def test_changes_since_approval(self):
        docs = self.copy("rendering-design-docs")
        stack = docs / "stack-selection.md"
        stack.write_text(stack.read_text().replace("Status: DRAFT · 2026-08-16",
                                                   "Status: APPROVED · 2026-08-16 · approved by Dana Reyes"))
        sh(self.tmp, "git", "init", "-q")
        sh(self.tmp, "git", "add", "-A")
        sh(self.tmp, "git", "commit", "-qm", "Approved by Dana Reyes")
        req = docs / "requirements.md"
        text = req.read_text().replace("next full hour. *(stakeholder)*",
                                       "next full hour, counted from the end of the grace period (R4). *(stakeholder)*")
        text = text.replace("never rentable. *(staff workshop)*\n",
                            "never rentable. *(staff workshop)*\n- **R4** — Billing starts 3 minutes in.\n")
        req.write_text(text)
        sh(self.tmp, "git", "commit", "-qam", "Record the grace-period ruling (Dana Reyes, 2026-08-20)")
        req.write_text(req.read_text().replace("One active rental per locker.", "One active rental per locker, ever."))
        site_for(docs)
        page = (docs / render.PAGE).read_text()
        self.assertIn('<body data-gate="requirements">', page)
        self.assertEqual(re.findall(r'<span class="count">([^<]*)</span><span class="vh"> since approval</span>', page),
                         ["3 changes"])
        self.assertIn('data-tab="requirements" data-changes="3" data-since="2026-08-14"', page)
        self.assertIn('<li id="R4" class="part new">', page)
        since = re.search(r"<h2>Changes since approval</h2>.*?</section>", page, re.S).group(0)
        self.assertIn("Since APPROVED · 2026-08-14 · commit", since)
        self.assertRegex(since, r"\d{4}-\d\d-\d\d · Record the grace-period ruling \(Dana Reyes, 2026-08-20\) · "
                                r'adds <a class="idref" href="#R4">R4</a>; changes <a class="idref" href="#R2">R2</a>')
        self.assertIn('Uncommitted edits · changes <a class="idref" href="#R1">R1</a>', since)
        self.assertEqual(page.count("<h2>Changes since approval</h2>"), 1)
        render.exclude_from_git(docs / render.PAGE)
        render.exclude_from_git(docs / render.PAGE)
        exclude = (self.tmp / ".git" / "info" / "exclude").read_text()
        self.assertEqual(exclude.count("/docs/backend-design/design-review.html\n"), 1)

    def test_a_second_approval_on_one_day_moves_the_baseline(self):
        docs = self.copy("rendering-design-docs")
        req = docs / "requirements.md"

        def commit(old, new, subject):
            req.write_text(req.read_text().replace(old, new))
            sh(self.tmp, "git", "commit", "-qam", subject)

        sh(self.tmp, "git", "init", "-q")
        sh(self.tmp, "git", "add", "-A")
        sh(self.tmp, "git", "commit", "-qm", "Approved")
        date = re.search(r"^Status: APPROVED · (\S+) ·", req.read_text(), re.M).group(1)
        commit("One active rental per locker.", "One active rental per locker, ever.", "Reword R1")
        commit(f"APPROVED · {date} ·", f"APPROVED · {date} 16:40 ·", "Approved again, the same day")
        commit("next full hour.", "next full hour, always.", "Reword R2")
        site_for(docs)
        since = re.search(r"<h2>Changes since approval</h2>.*?</section>", (docs / render.PAGE).read_text(), re.S).group(0)
        self.assertIn(f"Since APPROVED · {date} 16:40 · commit", since)
        self.assertIn("Reword R2", since)
        self.assertNotIn("Reword R1", since)

    def approved(self):
        docs = self.copy("rendering-design-docs")
        sh(self.tmp, "git", "init", "-q")
        sh(self.tmp, "git", "add", "-A")
        sh(self.tmp, "git", "commit", "-qm", "Approved")
        return docs

    def test_an_edit_undone_leaves_nothing_to_review(self):
        docs = self.approved()
        req = docs / "requirements.md"
        text = req.read_text()
        req.write_text(text.replace("One active rental", "Two active rentals"))
        sh(self.tmp, "git", "commit", "-qam", "Try two")
        req.write_text(text)
        sh(self.tmp, "git", "commit", "-qam", "Back to one")
        site_for(docs)
        page = markup((docs / render.PAGE).read_text())
        self.assertNotIn("data-changes", page)
        self.assertNotIn('class="count"', page)
        self.assertIn('<body data-gate="stack">', page)

    def test_data_files_changed_since_the_approval(self):
        docs = self.copy("rendering-design-docs")
        (docs / "ddl").mkdir(exist_ok=True)
        (docs / "ddl" / "001.sql").write_text("create table a (id int);\n")
        (docs / "ddl" / "002.sql").write_text("create table gone (id int);\n")
        (docs / "ddl" / "old.bin").write_bytes(b"\xff\xfe\x00")
        sh(self.tmp, "git", "init", "-q")
        sh(self.tmp, "git", "add", "-A")
        sh(self.tmp, "git", "commit", "-qm", "Approved")
        (docs / "ddl" / "001.sql").write_text("create table a (id bigint);\n")
        (docs / "ddl" / "002.sql").unlink()
        (docs / "ddl" / "old.bin").unlink()
        (docs / "ddl" / "003.sql").write_text("create table b (id int);\n")
        site_for(docs)
        page = (docs / render.PAGE).read_text()
        self.assertIn('data-tab="data" data-changes="3"', page)
        self.assertIn('<ins class="add">create table a (id bigint);</ins>', page)
        self.assertRegex(page, r'<h2>ddl/003.sql</h2><div class="code-diff"><div class="part new hunk">')
        self.assertRegex(page, r'<h2>ddl/002.sql</h2><div class="code-diff"><div class="part removed hunk">')
        self.assertIn('<body data-gate="data">', page)

    def test_a_document_moved_since_its_approval_keeps_its_baseline(self):
        docs = self.copy("rendering-design-docs")
        (docs / "ddl").mkdir()
        (docs / "ddl" / "001.sql").write_text("create table a (id int);\n")
        (docs / "ddl" / "002.sql").write_text("create table b (id int);\n")
        sh(self.tmp, "git", "init", "-q")
        sh(self.tmp, "git", "add", "-A")
        sh(self.tmp, "git", "commit", "-qm", "Approved")
        (self.tmp / "specs").mkdir()
        sh(self.tmp, "git", "mv", "docs/backend-design", "specs/design")
        docs = self.tmp / "specs" / "design"
        req = docs / "requirements.md"
        req.write_text(req.read_text().replace("One active rental per locker.", "Two active rentals per locker."))
        (docs / "ddl" / "001.sql").write_text("create table a (id bigint);\n")
        (docs / "ddl" / "002.sql").unlink()
        sh(self.tmp, "git", "add", "-A")
        sh(self.tmp, "git", "commit", "-qm", "Move and edit")
        site = site_for(docs)
        page = markup((docs / render.PAGE).read_text())
        self.assertIn('data-tab="requirements" data-changes="1"', page)
        self.assertIn('data-tab="data" data-changes="2"', page)
        self.assertEqual(re.findall(r'<span class="count">([^<]*)</span>', page), ["1 change", "2 changes"])
        self.assertRegex(page, r'Move and edit · changes <a class="idref" href="#R1">R1</a>')
        self.assertEqual(site.findings, [])

    def test_an_approved_document_not_committed_where_it_is_says_so(self):
        docs = self.approved()
        (self.tmp / "elsewhere").mkdir()
        docs.rename(self.tmp / "elsewhere" / "design")
        site = site_for(self.tmp / "elsewhere" / "design")
        self.assertTrue(any("requirements.md: APPROVED, but not committed at this path" in f for f in site.findings))

    def test_without_git_the_page_has_no_marks(self):
        docs = self.copy("rendering-design-docs")
        site_for(docs)
        page = markup((docs / render.PAGE).read_text())
        self.assertNotIn("data-changes", page)
        self.assertNotIn('class="part', page)

    def test_change_files_newest_first_only_the_newest_open(self):
        docs = self.copy("rendering-design-docs-change")
        (docs / "changes" / "2020-01-01-old.md").write_text("# Change: an old one\n\nWords.\n")
        site_for(docs)
        page = (docs / render.PAGE).read_text()
        panel = page[page.index('<section class="panel" data-tab="change">'):page.index('data-tab="requirements">\n<div')]
        files = re.findall(r'<details class="doc change-file"( open)?><summary>([^<]+)</summary>', panel)
        self.assertEqual(len(files), 2)
        self.assertEqual(files[0][0], " open")
        self.assertEqual(files[1], ("", "2020-01-01-old.md"))

    def test_touched_ids(self):
        old = "- **R1** — a\n  - AC: x\n- **R2** — b\n| W1 | w |\n"
        new = "- **R1** — a\n  - AC: y\n- **R3** — c\n| W1 | w |\n"
        self.assertEqual(render.touched_ids(old, new, "requirements.md"), (["R3"], ["R1"], ["R2"]))

    def test_split_by_feature_links_between_pages(self):
        docs = self.tmp / "docs" / "backend-design"
        (docs / "stock").mkdir(parents=True)
        (docs / "plan.md").write_text("# Plan: depot\n\nSize: split by feature\nRun mode: gated\n"
                                      "Reviewer: agent dispatch\n\n| Chunk | Code | Covers | Depends on | State |\n"
                                      "|---|---|---|---|---|\n| foundation | CORE | x | — | built |\n"
                                      "| stock | STK | y | foundation | in design |\n")
        (docs / "open-items.md").write_text("# Open items: depot\n\n| Id | Question | Raised in | Blocks | Decide by | "
                                            "Owner | Recommendation | Assumption in force |\n|---|---|---|---|---|---|---|---|\n")
        (docs / "requirements.md").write_text("# Requirements: depot\n\nStatus: APPROVED · 2026-01-01 · approved by A\n"
                                              "Form: design\nBuilds on: —\n\n- **CORE-R1** — a rule; see STK-R2.\n")
        (docs / "stock" / "requirements.md").write_text("# Requirements: depot stock\n\nStatus: DRAFT · 2026-01-02\n"
                                                        "Form: design\nBuilds on: CORE-R1\n\n- **STK-R2** — stock rule.\n")
        site = site_for(docs)
        self.assertEqual(site.findings, [])
        root, area = (docs / render.PAGE).read_text(), (docs / "stock" / render.PAGE).read_text()
        self.assertIn('<a class="idref" href="stock/design-review.html#STK-R2">STK-R2</a>', root)
        self.assertIn('<a class="idref" href="../design-review.html#CORE-R1">CORE-R1</a>', area)
        self.assertIn("<title>depot · stock · design review</title>", area)

    def test_findings_name_source_problems(self):
        docs = self.copy("rendering-design-docs")
        req = docs / "requirements.md"
        req.write_text(req.read_text().replace("See `open-items.md`.", "See R9.\n\n- **R1** — again."))
        site = site_for(docs)
        self.assertTrue(any("mentions R9, which no document defines" in f for f in site.findings))
        self.assertTrue(any("R1 is defined again" in f for f in site.findings))

    def test_scope_svg(self):
        svg = ('<svg id="my-svg"><style>#my-svg .a{fill:url(#my-svg-g)}</style><g id="my-svg-g"/>'
               '<path marker-end="url(#my-svg-g)" aria-labelledby="my-svg-t other"/></svg>')
        out = render.scope_svg(svg, "d2-")
        self.assertEqual(out, '<svg id="d2-my-svg"><style>#d2-my-svg .a{fill:url(#d2-my-svg-g)}</style>'
                              '<g id="d2-my-svg-g"/><path marker-end="url(#d2-my-svg-g)" '
                              'aria-labelledby="my-svg-t other"/></svg>')


if __name__ == "__main__":
    unittest.main()
