#!/usr/bin/env python3
"""Renders a building-backend-services document set into one HTML review page.

Usage:
  python3 render.py [docs-dir] [--diagrams auto|svg|cdn]

docs-dir defaults to docs/backend-design. Writes design-review.html beside the documents; in a set
split by feature (plan.md: "Size: split by feature"), one page per chunk: the foundation's beside the
root documents, each area's in <area>/. The first time, it adds each page to .git/info/exclude.

Diagrams: "svg" pre-renders every Mermaid block with the Mermaid CLI (mmdc on PATH, or the command the
MMDC environment variable names), so the page works offline; "cdn" has the browser load Mermaid from a
CDN, so diagrams need network; "auto", the default, is svg when mmdc is found and works.

It checks its own output: each document's rendered text is compared, word by word, with its markdown.
Prints each page written, then one line per finding (path: message).
Exit status: 0 written, no finding; 1 written, with findings; 2 nothing written.
Standard library only; the changes since an approval need git.
"""
import datetime
import difflib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
THEME = HERE / "theme"
MERMAID_CDN = "https://cdn.jsdelivr.net/npm/mermaid@12.4.1/dist/mermaid.esm.min.mjs"
PAGE = "design-review.html"

# (tab key, file, phase, name), in chain order
STEPS = [("requirements", "requirements.md", 0, "Requirements"),
         ("data", "data-design.md", 1, "Data design"),
         ("architecture", "architecture-design.md", 2, "Architecture"),
         ("stack", "stack-selection.md", 3, "Stack selection")]
PHASE_NAMES = {0: "Requirements", 1: "Data design", 2: "Architecture", 3: "Stack selection", 4: "Implementation"}
# the id families each document defines (documents.md, Ids); B is a brief's, in whichever document uses it
FAMILIES = {"requirements.md": {"UC", "R", "NF", "LD", "B"},
            "data-design.md": {"E", "W", "DD", "AP", "B"},
            "architecture-design.md": {"I", "EV", "AD", "B"},
            "stack-selection.md": {"SD", "B"}}
HEADER_LINE = re.compile(r"^(?:Status|Form|Builds on|Size|Run mode|Reviewer):")

ID = r"(?:(?:[A-Z]{2,5}-)?(?:UC|NF|LD|DD|EV|AD|SD|AP|R|E|W|I|B)\d{1,3}|OI-\d{1,4})"
END = r"(?!\w)(?!-[a-z])"
MENTION = re.compile(r"(?<!\w)(?<![A-Za-z]-)(" + ID + ")" + END)
LEAD = r"[*_`\s]*"
ITEM_LEAD = r"^\s*(?:[-*+]|\d{1,9}[.)])\s+"
DEFINITIONS = [  # a block defines the id it opens with
    re.compile(r"^ {0,3}#{1,6}\s+" + LEAD + "(" + ID + ")" + END),     # heading
    re.compile(r"^\s*\|" + LEAD + "(" + ID + ")" + END),               # table row, first cell
    re.compile(ITEM_LEAD + r"(?:\*\*|__)(" + ID + ")" + END),          # list item, bold id
    re.compile(ITEM_LEAD + "(" + ID + r")\s*[:—–]"),                   # list item, "R1:" or "R1 —"
    re.compile(r"^ {0,3}(?:\*\*|__)(" + ID + ")" + END),               # paragraph, bold id
    re.compile(r"^ {0,3}(" + ID + "):"),                               # paragraph, "R1:"
]

FENCE = re.compile(r"^( *)(`{3,}|~{3,})(.*)$")
HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
RULE = re.compile(r"^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
ITEM = re.compile(r"^( *)([-*+]|\d{1,9}[.)])(?:([ \t]+)(.*))?$")
QUOTE = re.compile(r"^ {0,3}> ?(.*)$")
SETEXT = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
COMMENT = re.compile(r"^ {0,3}<!--")
DELIM_CELL = re.compile(r"^:?-+:?$")
TAGS = ("br", "sup", "sub", "kbd", "u", "s", "del", "ins", "mark", "small", "b", "i", "em", "strong", "code")
INLINE_TAG = re.compile(r"</?(" + "|".join(TAGS) + r")\b[^<>]*>", re.I)
AUTOLINK = re.compile(r"<((?:https?|mailto):[^\s<>]+)>")
PUNCT = set("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
WORD = re.compile(r"[^\W_]+")
LANGS = {".sql": "sql", ".yaml": "yaml", ".yml": "yaml", ".json": "json", ".graphql": "graphql",
         ".proto": "protobuf", ".prisma": "prisma", ".avsc": "json", ".xml": "xml"}


def esc(text):
    return html.escape(text, quote=False)


def attr(text):
    return html.escape(text, quote=True)


def git(cwd, *args):
    try:
        r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def family(id_):
    return re.sub(r"\d+$", "", id_.split("-")[-1]) if not id_.startswith("OI-") else "OI"


def defined_id(line, doc):
    """The id this raw line defines in document `doc`, or None."""
    for rx in DEFINITIONS:
        m = rx.match(line)
        if m:
            id_ = m.group(1)
            return id_ if family(id_) in FAMILIES.get(doc, ()) else None
    return None


def split_cells(line):
    """A table row's cells; a pipe inside a code span or escaped as \\| is the cell's text."""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    cells, cur, i = [], [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and s[i + 1:i + 2] == "|":
            cur.append("|")
            i += 2
        elif c == "`":
            run = re.match(r"`+", s[i:]).group(0)
            close = re.compile(r"(?<!`)" + run + r"(?!`)").search(s, i + len(run))
            end = close.end() if close else i + len(run)
            cur.append(s[i:end].replace("\\|", "|"))
            i = end
        elif c == "|":
            cells.append("".join(cur).strip())
            cur = []
            i += 1
        else:
            cur.append(c)
            i += 1
    cells.append("".join(cur).strip())
    return cells


def is_delim(line):
    return "|" in line and "-" in line and all(DELIM_CELL.match(c) for c in split_cells(line))


def table_start(lines, i):
    return (i + 1 < len(lines) and "|" in lines[i] and is_delim(lines[i + 1])
            and len(split_cells(lines[i])) == len(split_cells(lines[i + 1])))


def opens_fence(line):
    m = FENCE.match(line)
    if not m or len(m.group(1)) > 3 or (m.group(2)[0] == "`" and "`" in m.group(3)):
        return None
    return m


def fence_closer(fence):
    return re.compile(r"^ {0,3}" + re.escape(fence[0]) + "{" + str(len(fence)) + r",}\s*$")


class Doc:
    """Renders one markdown document. `page` resolves ids; `name` is the document's file name."""

    def __init__(self, page, name, path, defines=True):
        self.page, self.name, self.path, self.defines = page, name, path, defines
        self.seq, self.own = 0, None

    # -- ids --
    def define(self, raw):
        if not self.defines:
            return ""
        id_ = defined_id(raw, self.name)
        if not id_:
            return ""
        self.seq += 1
        if not self.page.site.claim(id_, self.page, self.name, self.seq):
            return ""
        self.own = id_  # the block opens with it: that mention is the definition, not a link
        return f' id="{attr(id_)}"'

    def mention(self, id_):
        if id_ == self.own:
            self.own = None
            return esc(id_)
        return self.page.mention(id_, self.name)

    # -- blocks --
    def render(self, text):
        return self.blocks(text.splitlines(), top=True)

    def blocks(self, lines, tight=False, skip_def=False, top=False):
        out, i, n = [], 0, len(lines)
        after_h1 = False
        started = False
        while i < n:
            line = lines[i]
            if not line.strip():
                i += 1
                continue
            if started:
                self.own = None  # an id is the definition only in the block it opens
            started = True
            first, skip_def = skip_def, False
            m = opens_fence(line)
            if m:
                indent, fence = len(m.group(1)), m.group(2)
                info = m.group(3).strip().split()[0] if m.group(3).strip() else ""
                closer, body, i = fence_closer(fence), [], i + 1
                while i < n and not closer.match(lines[i]):
                    lead = len(lines[i]) - len(lines[i].lstrip(" "))
                    body.append(lines[i][min(indent, lead):])
                    i += 1
                i += 1
                out.append(self.code(info, "\n".join(body)))
                after_h1 = False
                continue
            if COMMENT.match(line):
                while i < n and "-->" not in lines[i]:
                    i += 1
                i += 1
                continue
            m = HEADING.match(line)
            if m:
                level, text = len(m.group(1)), m.group(2) or ""
                id_attr = "" if first else self.define(line)
                out.append(f"<h{level}{id_attr}>{self.inline(text)}</h{level}>")
                after_h1 = level == 1 and top
                i += 1
                continue
            if RULE.match(line):
                out.append("<hr>")
                after_h1 = False
                i += 1
                continue
            if table_start(lines, i):
                html_, i = self.table(lines, i)
                out.append(html_)
                after_h1 = False
                continue
            m = QUOTE.match(line)
            if m:
                body = []
                while i < n and lines[i].strip():
                    q = QUOTE.match(lines[i])
                    body.append(q.group(1) if q else lines[i])
                    i += 1
                out.append("<blockquote>" + self.blocks(body) + "</blockquote>")
                after_h1 = False
                continue
            if ITEM.match(line) and not RULE.match(line):
                html_, i = self.list(lines, i)
                out.append(html_)
                after_h1 = False
                continue
            para, level, i = [line], 0, i + 1
            while i < n and lines[i].strip():
                s = SETEXT.match(lines[i])
                if s:
                    level = 1 if s.group(1)[0] == "=" else 2
                    i += 1
                    break
                if self.interrupts(lines, i):
                    break
                para.append(lines[i])
                i += 1
            text = "\n".join(l.lstrip() for l in para).rstrip()
            if level:
                id_attr = "" if first else self.define(para[0])
                out.append(f"<h{level}{id_attr}>{self.inline(text)}</h{level}>")
                after_h1 = level == 1 and top
                continue
            if after_h1 and all(HEADER_LINE.match(l.strip()) for l in para):
                out.append('<p class="header-lines">' + "\n".join(self.inline(l.strip()) for l in para) + "</p>")
            elif tight:
                out.append(self.inline(text))
            else:
                id_attr = "" if first else self.define(para[0])
                out.append(f"<p{id_attr}>{self.inline(text)}</p>")
            after_h1 = False
        return "\n".join(out)

    def interrupts(self, lines, i):
        line = lines[i]
        if opens_fence(line) or HEADING.match(line) or RULE.match(line) or QUOTE.match(line) or COMMENT.match(line):
            return True
        m = ITEM.match(line)
        if m and m.group(4) and m.group(4).strip() and len(m.group(1)) < 4:
            return not m.group(2)[0].isdigit() or m.group(2)[:-1] == "1"
        return table_start(lines, i)

    def table(self, lines, i):
        head = split_cells(lines[i])
        aligns = []
        for c in split_cells(lines[i + 1]):
            aligns.append("center" if c.startswith(":") and c.endswith(":") else
                          "right" if c.endswith(":") else "left" if c.startswith(":") else "")
        i += 2
        rows = []
        while i < len(lines) and lines[i].strip() and "|" in lines[i] and not self.interrupts(lines, i):
            rows.append(lines[i])
            i += 1

        def cells(values, tag):
            out = []
            for k, v in enumerate(values):
                a = aligns[k] if k < len(aligns) else ""
                style = f' style="text-align:{a}"' if a else ""
                out.append(f"<{tag}{style}>{self.inline(v)}</{tag}>")
            return "".join(out)

        body = []
        for raw in rows:
            values = split_cells(raw)
            values += [""] * (len(head) - len(values))
            body.append(f"<tr{self.define(raw)}>{cells(values, 'td')}</tr>")
            self.own = None
        return (f"<table><thead><tr>{cells(head, 'th')}</tr></thead>"
                f"<tbody>{''.join(body)}</tbody></table>"), i

    def list(self, lines, i):
        m = ITEM.match(lines[i])
        base, marker = len(m.group(1)), m.group(2)
        ordered = marker[-1] in ".)"
        kind = marker[-1] if ordered else marker
        start = int(marker[:-1]) if ordered else 1
        items, loose, n = [], False, len(lines)
        while i < n:
            m = ITEM.match(lines[i])
            if not m or RULE.match(lines[i]):
                break
            mk = m.group(2)
            if (mk[-1] if mk[-1] in ".)" else mk) != kind or len(m.group(1)) >= base + 2:
                break
            gap = len((m.group(3) or "").expandtabs(4))
            text = m.group(4) or ""
            content = len(m.group(1)) + len(mk) + (gap if text and gap <= 4 else 1)
            raw, body, i = lines[i], [text], i + 1
            while i < n:
                l = lines[i]
                if not l.strip():
                    body.append("")
                    i += 1
                    continue
                lead = len(l) - len(l.lstrip(" "))
                if ITEM.match(l) and lead < base + 2 and not RULE.match(l):
                    break
                if lead >= min(content, base + 2):
                    body.append(l[min(lead, content):])
                    i += 1
                    continue
                if body[-1] != "" and not self.interrupts(lines, i) and not table_start(lines, i):
                    body.append(l.strip())
                    i += 1
                    continue
                break
            trailing = 0
            while body and body[-1] == "":
                body.pop()
                trailing += 1
            if "" in body:
                loose = True
            if trailing and i < n and ITEM.match(lines[i]) and len(ITEM.match(lines[i]).group(1)) < base + 2:
                nxt = ITEM.match(lines[i]).group(2)
                if (nxt[-1] if nxt[-1] in ".)" else nxt) == kind:
                    loose = True
            items.append((raw, body))
        tag = "ol" if ordered else "ul"
        start_attr = f' start="{start}"' if ordered and start != 1 else ""
        parts = []
        for raw, body in items:
            id_attr = self.define(raw)
            parts.append(f"<li{id_attr}>{self.blocks(body, tight=not loose, skip_def=True)}</li>")
            self.own = None
        return f"<{tag}{start_attr}>" + "".join(parts) + f"</{tag}>", i

    def code(self, info, body):
        if info.lower() == "mermaid":
            return self.page.diagram(body, self.name)
        cls = f' class="language-{attr(info)}"' if info else ""
        return f"<pre><code{cls}>{esc(body)}</code></pre>"

    # -- inline --
    def inline(self, text, ids=True):
        slots = []

        def keep(fragment):
            slots.append(fragment)
            return f"\x00{len(slots) - 1}\x00"

        buf, i, n = [], 0, len(text)
        while i < n:
            c = text[i]
            if c == "\\" and i + 1 < n:
                if text[i + 1] == "\n":
                    buf.append(keep("<br>\n"))
                    i += 2
                    continue
                if text[i + 1] in PUNCT:
                    buf.append(keep(esc(text[i + 1])))
                    i += 2
                    continue
            if c == "`":
                run = re.match(r"`+", text[i:]).group(0)
                close = re.compile(r"(?<!`)" + run + r"(?!`)").search(text, i + len(run))
                if close:
                    code = text[i + len(run):close.start()].replace("\n", " ")
                    if len(code) > 1 and code[0] == " " and code[-1] == " " and code.strip():
                        code = code[1:-1]
                    buf.append(keep(f"<code>{esc(code)}</code>"))
                    i = close.end()
                else:
                    buf.append(keep(esc(run)))
                    i += len(run)
                continue
            if c == "<" and text.startswith("<!--", i) and "-->" in text[i:]:
                i = text.index("-->", i) + 3
                continue
            if c == "<":
                m = AUTOLINK.match(text, i) or INLINE_TAG.match(text, i)
                if m:
                    if m.re is AUTOLINK:
                        buf.append(keep(f'<a href="{attr(m.group(1))}">{esc(m.group(1))}</a>'))
                    else:
                        buf.append(keep(m.group(0)))
                    i = m.end()
                    continue
            if c == "[" or (c == "!" and text[i + 1:i + 2] == "["):
                link = self.link_at(text, i)
                if link:
                    image, label, url, title, end = link
                    t = f' title="{attr(title)}"' if title else ""
                    if image:
                        buf.append(keep(f'<img src="{attr(url)}" alt="{attr(label)}"{t}>'))
                    else:
                        buf.append(keep(f'<a href="{attr(url)}"{t}>{self.inline(label, ids=False)}</a>'))
                    i = end
                    continue
            buf.append(c)
            i += 1
        s = esc("".join(buf))
        if ids:
            s = MENTION.sub(lambda m: keep(self.mention(m.group(1))), s)
        s = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", s, flags=re.S)
        s = re.sub(r"(?<![\w_])__(?=\S)(.+?)(?<=\S)__(?![\w_])", r"<strong>\1</strong>", s, flags=re.S)
        s = re.sub(r"(?<![*\w])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![*\w])", r"<em>\1</em>", s, flags=re.S)
        s = re.sub(r"(?<![\w_])_(?=[^\s_])(.+?)(?<=[^\s_])_(?![\w_])", r"<em>\1</em>", s, flags=re.S)
        s = re.sub(r"~~(?=\S)(.+?)(?<=\S)~~", r"<del>\1</del>", s, flags=re.S)
        s = re.sub(r" {2,}\n", "<br>\n", s)
        return re.sub(r"\x00(\d+)\x00", lambda m: slots[int(m.group(1))], s)

    @staticmethod
    def link_at(text, i):
        image = text[i] == "!"
        j = k = i + (2 if image else 1)
        depth = 1
        while k < len(text):
            ch = text[k]
            if ch == "\\":
                k += 2
                continue
            if ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    break
            k += 1
        else:
            return None
        m = re.match(r"\(\s*(<[^<>\n]*>|[^\s()]*(?:\([^\s()]*\)[^\s()]*)*)"
                     r"(?:\s+(\"[^\"]*\"|'[^']*'|\([^()]*\)))?\s*\)", text[k + 1:])
        if not m:
            return None
        url = m.group(1)
        url = url[1:-1] if url.startswith("<") else url
        title = m.group(2)[1:-1] if m.group(2) else None
        return image, text[j:k], url, title, k + 1 + m.end()


# -- the text check --

class TextOf(HTMLParser):
    VOID = {"br", "img", "hr", "input", "meta", "link", "col", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "img" and not self.skip:
            self.parts.append(" " + (a.get("alt") or "") + " ")
        if tag in self.VOID:
            return
        if self.skip or tag in ("svg", "style", "script") or (tag == "figure" and "diagram" in (a.get("class") or "")):
            self.skip += 1
        else:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        if self.skip:
            self.skip -= 1
        else:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def html_words(fragment):
    p = TextOf()
    p.feed(fragment)
    p.close()
    return WORD.findall("".join(p.parts))


def md_words(text):
    out, fence = [], None
    for line in text.splitlines():
        if fence:
            closer, mermaid = fence
            if closer.match(line):
                fence = None
            elif not mermaid:
                out.append(line)
            continue
        m = opens_fence(line)
        if m:
            fence = (fence_closer(m.group(2)), m.group(3).strip().lower().startswith("mermaid"))
            continue
        line = re.sub(r"^ {0,3}>\s?", "", line)
        if ITEM.match(line) and not RULE.match(line):
            line = re.sub(ITEM_LEAD, "", line, count=1)
        out.append(line)
    s = re.sub(r"<!--.*?-->", " ", "\n".join(out), flags=re.S)
    s = re.sub(r"!?\[((?:[^\[\]]|\[[^\]]*\])*)\]\((?:<[^<>]*>|[^()\s]*(?:\([^()\s]*\)[^()\s]*)*)"
               r"(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^()]*\)))?\s*\)", r"\1", s)
    s = INLINE_TAG.sub(" ", s)
    return WORD.findall(s)


def text_check(markdown, fragment):
    """None when the fragment shows the markdown's words in order, else a note on the first difference."""
    a, b = md_words(markdown), html_words(fragment)
    if a == b:
        return None
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag != "equal":
            src = " ".join(a[max(0, i1 - 4):i2 + 4]) or "(end)"
            page = " ".join(b[max(0, j1 - 4):j2 + 4]) or "(end)"
            return f"source «{src}» but the page shows «{page}»"
    return None


# -- changes since an approval --

def line_owners(lines, doc):
    """The id each line belongs to: the one it defines, or the definition it continues."""
    owners, current, fence = [], None, None
    for line in lines:
        if fence:
            owners.append(current)
            if fence.match(line):
                fence = None
            continue
        m = opens_fence(line)
        if m:
            fence = fence_closer(m.group(2))
            owners.append(current)
            continue
        if not line.strip():
            current = None
            owners.append(None)
            continue
        d = defined_id(line, doc)
        if d:
            current = d
        elif HEADING.match(line) or line.lstrip().startswith("|"):
            current = None
        elif ITEM.match(line) and not line.startswith(" "):
            current = None
        owners.append(current)
    return owners


def touched_ids(old, new, doc):
    a, b = old.splitlines(), new.splitlines()
    oa, ob = line_owners(a, doc), line_owners(b, doc)
    defs_a = {defined_id(l, doc) for l in a} - {None}
    defs_b = {defined_id(l, doc) for l in b} - {None}
    touched = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        for x in oa[i1:i2] + ob[j1:j2]:
            if x and x not in touched:
                touched.append(x)
    order = {}
    for k, x in enumerate(ob + oa):
        if x:
            order.setdefault(x, k)
    touched.sort(key=lambda x: order.get(x, 0))
    adds = [x for x in touched if x in defs_b and x not in defs_a]
    removes = [x for x in touched if x in defs_a and x not in defs_b]
    changes = [x for x in touched if x in defs_a and x in defs_b]
    return adds, changes, removes


def head_line(text, key):
    return next((l.strip() for l in text.splitlines()[:8] if l.startswith(key)), "")


def changes_since_approval(path):
    """(approval commit, approval date, [(date, subject, ids)], uncommitted ids or None), or None."""
    top = git(path.parent, "rev-parse", "--show-toplevel")
    if not top:
        return None
    top = Path(top.strip())
    rel = path.resolve().relative_to(top.resolve()).as_posix()
    status = head_line(path.read_text(), "Status:")
    approval = (git(top, "log", "-1", "--format=%h", "-S", status, "--", rel) or "").strip()
    if not approval:
        return None
    entries = []
    log = git(top, "log", "--format=%h%x09%ad%x09%s", "--date=short", f"{approval}..HEAD", "--", rel) or ""
    for line in log.splitlines():
        h, date, subject = line.split("\t", 2)
        old = git(top, "show", f"{h}^:{rel}") or ""
        new = git(top, "show", f"{h}:{rel}") or ""
        entries.append((date, subject, touched_ids(old, new, path.name)))
    committed = git(top, "show", f"HEAD:{rel}")
    current = path.read_text()
    uncommitted = touched_ids(committed, current, path.name) if committed is not None and committed != current else None
    m = re.search(r"APPROVED\s*·\s*([^·]*[^·\s])", status)
    return approval, (m.group(1) if m else ""), entries, uncommitted


# -- open items --

def parse_open_items(path):
    """[{column: cell}] from the table with Id and Question columns, or None when there is none."""
    lines = path.read_text().splitlines()
    for i in range(len(lines)):
        if table_start(lines, i):
            head = split_cells(lines[i])
            if "Id" in head and "Question" in head:
                rows, k = [], i + 2
                while k < len(lines) and lines[k].strip() and "|" in lines[k]:
                    cells = split_cells(lines[k])
                    cells += [""] * (len(head) - len(cells))
                    rows.append(dict(zip(head, cells)))
                    k += 1
                return rows
    return None


def phase_of(cell):
    m = re.search(r"phase\s*(\d)", cell or "", re.I)
    return int(m.group(1)) if m else None


# -- diagrams --

def scope_svg(svg, prefix):
    """Gives every id inside one diagram's SVG a prefix, so several diagrams share a page."""
    svg = re.sub(r"^\s*<\?xml[^>]*>\s*", "", svg)
    ids = set(re.findall(r'\sid="([^"]+)"', svg))
    svg = re.sub(r'(\sid=")([^"]+)"', lambda m: f'{m.group(1)}{prefix}{m.group(2)}"', svg)
    svg = re.sub(r"#([\w-]+)", lambda m: f"#{prefix}{m.group(1)}" if m.group(1) in ids else m.group(0), svg)
    svg = re.sub(r'(aria-(?:labelledby|describedby)=")([^"]+)"',
                 lambda m: m.group(1) + " ".join(prefix + x if x in ids else x for x in m.group(2).split()) + '"',
                 svg)
    return svg


def mmdc_command():
    cmd = os.environ.get("MMDC")
    if cmd:
        return cmd.split()
    found = shutil.which("mmdc")
    return [found] if found else None


def render_svgs(cmd, sources):
    """One SVG (or None, with its error) per Mermaid source."""
    def run(files, tmp):
        args = [*cmd, *files, "-c", str(THEME / "mermaid.json"), "-b", "transparent", "-q"]
        try:
            r = subprocess.run(args, capture_output=True, text=True, timeout=600, cwd=tmp)
        except (OSError, subprocess.TimeoutExpired) as e:
            return str(e)
        return None if r.returncode == 0 else (r.stderr.strip().splitlines() or ["mmdc failed"])[0]

    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp, "all.md")
        src.write_text("".join(f"```mermaid\n{s}\n```\n\n" for s in sources))
        err = run(["-i", str(src), "-o", str(Path(tmp, "out.md"))], tmp)
        outs = [Path(tmp, f"out-{k}.svg") for k in range(1, len(sources) + 1)]
        if not err and all(p.exists() for p in outs):
            return [(p.read_text(), None) for p in outs], None
        results = []
        for k, s in enumerate(sources, 1):
            one, out = Path(tmp, f"d{k}.mmd"), Path(tmp, f"d{k}.svg")
            one.write_text(s)
            e = run(["-i", str(one), "-o", str(out)], tmp)
            results.append((out.read_text(), None) if not e and out.exists() else (None, e))
        if all(svg is None for svg, _ in results):
            return None, err or results[0][1]
        return results, None


CDN_LOADER = """<script type="module">
import mermaid from "%s";
mermaid.initialize(Object.assign({ startOnLoad: false }, %s));
var n = 0;
for (const pre of document.querySelectorAll("figure.diagram > pre.mermaid-source")) {
  try {
    const out = await mermaid.render("diagram-" + (++n), pre.textContent);
    pre.insertAdjacentHTML("beforebegin", out.svg);
    pre.remove();
  } catch (e) { pre.setAttribute("title", "Mermaid could not render this diagram: " + e); }
}
window.dispatchEvent(new Event("resize"));
</script>"""


# -- pages --

class Site:
    """The document set: its pages, the ids they define, the findings."""

    def __init__(self, root, diagrams):
        self.root, self.mode = root, diagrams
        self.findings, self.defs, self.pass_ = [], {}, 1
        self.plan = root / "plan.md"
        self.context = root / "context.md"
        self.open_items_path = root / "open-items.md"
        self.open_items = parse_open_items(self.open_items_path) if self.open_items_path.exists() else None
        self.changes = sorted(p for p in (root / "changes").glob("*.md")) if (root / "changes").is_dir() else []
        self.top = (git(root, "rev-parse", "--show-toplevel") or "").strip() or None
        self.service = self.service_name()
        folders = [root] if any((root / f).exists() for _, f, _, _ in STEPS) else []
        if self.plan.exists() and re.search(r"^Size: split by feature", self.plan.read_text(), re.M):
            folders += sorted(d for d in root.iterdir() if d.is_dir() and d.name not in ("changes", "ddl", "schema")
                              and not d.name.startswith(".") and any((d / f).exists() for _, f, _, _ in STEPS))
        self.pages = [Page(self, f) for f in (folders or [root])]
        self.oi_ids = {r["Id"] for r in self.open_items or [] if r.get("Id")}

    def service_name(self):
        for p in [self.plan] + [self.root / f for _, f, _, _ in STEPS] + [self.open_items_path]:
            if p.exists():
                m = re.search(r"^#\s+[^:\n]+:\s*(.+)$", p.read_text(), re.M)
                if m:
                    return m.group(1).strip()
        return Path(self.top or self.root.resolve()).name

    def find(self, path, message):
        rel = os.path.relpath(path, Path.cwd())
        line = f"{rel}: {message}"
        if line not in self.findings:
            self.findings.append(line)

    def claim(self, id_, page, doc, seq):
        """Pass 1 records the first definition of each id; pass 2 answers whether this block is it."""
        where = (page.folder, doc, seq)
        if self.pass_ == 1:
            if id_ not in self.defs:
                self.defs[id_] = where + (page,)
            elif self.defs[id_][:3] != where:
                first = self.defs[id_]
                self.find(page.folder / doc, f"{id_} is defined again; its first definition, in "
                                             f"{os.path.relpath(first[0] / first[1], page.folder)}, is the one linked")
            return False
        return self.defs.get(id_, (None,))[:3] == where

    def render(self):
        for p in self.pages:
            p.build()
        self.pass_ = 2
        for p in self.pages:
            p.diagrams = []
            p.html = p.build()
        cmd = mmdc_command() if self.mode in ("auto", "svg") else None
        if self.mode == "svg" and not cmd:
            return "mmdc not found: install @mermaid-js/mermaid-cli, set MMDC, or use --diagrams cdn"
        sources = [s for p in self.pages for s, _ in p.diagrams]
        svgs = None
        if cmd and sources:
            svgs, err = render_svgs(cmd, sources)
            if svgs is None:
                if self.mode == "svg":
                    return f"mmdc failed: {err}"
                self.find(self.root, f"mmdc failed ({err}); diagrams load from the CDN instead "
                                     "(a missing browser: set PUPPETEER_EXECUTABLE_PATH to Chrome or Chromium)")
        k = 0
        for p in self.pages:
            figures = []
            for src, doc in p.diagrams:
                svg, err = svgs[k] if svgs else (None, None)
                k += 1
                if svg:
                    figures.append(f'<figure class="diagram">{scope_svg(svg.strip(), f"d{k}-")}</figure>')
                else:
                    if svgs:
                        self.find(p.folder / doc, f"a diagram does not render ({err}); its source is shown")
                    figures.append(f'<figure class="diagram"><pre class="mermaid-source">{esc(src)}</pre></figure>')
            p.finish(figures, offline=bool(svgs) or not sources)
        return None


class Page:
    def __init__(self, site, folder):
        self.site, self.folder = site, folder
        self.out = folder / PAGE
        self.diagrams, self.html = [], ""
        self.area = None if folder == site.root else folder.name

    def rel_href(self, other):
        return os.path.relpath(other.out, self.folder).replace(os.sep, "/")

    def mention(self, id_, doc):
        site = self.site
        if id_.startswith("OI-") and id_ in site.oi_ids:
            return f'<a class="idref" href="#{attr(id_)}">{esc(id_)}</a>'
        target = site.defs.get(id_)
        if target:
            page = target[3]
            href = f"#{id_}" if page is self else f"{self.rel_href(page)}#{id_}"
            return f'<a class="idref" href="{attr(href)}">{esc(id_)}</a>'
        if site.pass_ == 2:
            site.find(self.folder / doc if (self.folder / doc).exists() else site.root / doc,
                      f"mentions {id_}, which no document defines (shown unlinked, flagged)")
        return f'<span class="idref undefined" title="defined in no document">{esc(id_)}</span>'

    def diagram(self, src, doc):
        self.diagrams.append((src, doc))
        return f"\x01DIAGRAM{len(self.diagrams) - 1}\x01"

    def doc_html(self, path, defines=True, name=None):
        name = name or path.name
        text = path.read_text()
        fragment = Doc(self, name, path, defines).render(text)
        if self.site.pass_ == 2:
            note = text_check(text, re.sub(r"\x01DIAGRAM\d+\x01", "", fragment))
            if note:
                self.site.find(path, f"the page's text differs from the source: {note}")
        return fragment

    # -- the parts --
    def build(self):
        site = self.site
        steps = []
        for key, fname, phase, name in STEPS:
            path = self.folder / fname
            if not path.exists():
                continue
            text = path.read_text()
            m = re.search(r"^Status:\s*(DRAFT|REVIEWED|APPROVED)\b", "\n".join(text.splitlines()[:8]), re.M)
            status = m.group(1) if m else None
            if not status and site.pass_ == 2:
                site.find(path, "no Status line: the tab shows no status")
            changes = changes_since_approval(path) if status == "APPROVED" else None
            changed = bool(changes and (changes[2] or changes[3]))
            steps.append(dict(key=key, file=fname, path=path, phase=phase, name=name, status=status,
                              changes=changes, changed=changed, html=self.doc_html(path)))
        self.steps = steps
        gate = next((s for s in steps if s["status"] != "APPROVED" or s["changed"]), steps[-1] if steps else None)
        self.gate = gate
        change_html = [self.doc_html(p, defines=False, name=f"changes/{p.name}") for p in site.changes]
        touched = set()
        for p in site.changes:
            for id_ in MENTION.findall(p.read_text()):
                t = site.defs.get(id_)
                if t and t[3] is self:
                    touched.add(t[1])
        plan_html = self.doc_html(site.plan, defines=False) if site.plan.exists() else None
        context_html = self.doc_html(site.context, defines=False) if site.context.exists() else None
        items = self.items_html(steps, gate)
        return dict(steps=steps, gate=gate, change=change_html, touched=touched, plan=plan_html,
                    context=context_html, items=items, data=self.data_files(steps))

    def items_html(self, steps, gate):
        site = self.site
        rows = site.open_items or []
        doc = Doc(self, "open-items.md", site.open_items_path, defines=False)
        tabs = {s["phase"]: s for s in steps}
        owed, later, banner = {}, {}, {}
        no_tab_phases = set()
        for r in rows:
            id_ = r.get("Id", "").strip()
            if not id_:
                continue
            blocks = phase_of(r.get("Blocks"))
            phase = blocks if blocks is not None else phase_of(r.get("Decide by"))
            blocking = blocks is not None
            for col in ("Raised in", "Blocks", "Decide by"):
                if phase_of(r.get(col)) == 4:
                    no_tab_phases.add(4)
            chip = '<span class="chip blocking">Blocking</span>' if blocking else ""
            q = doc.inline(r.get("Question", ""))
            dl = "<dl>" + "".join(f"<dt>{esc(c)}</dt><dd>{doc.inline(v)}</dd>" for c, v in r.items()
                                  if c not in ("Id", "Question")) + "</dl>"
            if blocking:
                banner.setdefault(blocks, []).append(id_)
            if phase in tabs:
                owed.setdefault(phase, []).append((blocking, (
                    f'<div class="oi" id="{attr(id_)}"><p class="oi-title">{chip}<span class="oi-id">{esc(id_)}</span> '
                    f'<span class="oi-q">{q}</span></p>{dl}</div>')))
                if gate and phase > gate["phase"]:
                    later.setdefault(phase, []).append((blocking, (
                        f'<li>{chip + " " if chip else ""}<a class="idref oi-id" href="#{attr(id_)}">{esc(id_)}</a> {q}</li>')))
            else:
                group = phase if phase is not None else (r.get("Decide by") or "no phase").strip()
                later.setdefault(group, []).append((blocking, (
                    f'<li><details id="{attr(id_)}"><summary>{chip + " " if chip else ""}'
                    f'<span class="oi-id">{esc(id_)}</span> {q}</summary>{dl}</details></li>')))
        return dict(owed=owed, later=later, banner=banner, no_tab=no_tab_phases)

    def data_files(self, steps):
        """The data files of this page's folder, attached to the step that cites them."""
        site = self.site
        skip = {p.folder for p in site.pages if self.folder in p.folder.parents} | {site.root / "changes"}
        files = []
        for p in sorted(self.folder.rglob("*")):
            hidden = any(part.startswith(".") for part in p.relative_to(self.folder).parts)
            if not p.is_file() or p.suffix in (".md", ".html") or hidden:
                continue
            if any(d in p.parents for d in skip):
                continue
            files.append(p)
        attached = {}
        for p in files:
            rel = p.relative_to(self.folder).as_posix()
            home = None
            if p.name == "data-dictionary.yaml" or rel.split("/")[0] in ("ddl", "schema"):
                home = "data"
            else:
                home = next((s["key"] for s in steps if rel in s["path"].read_text() or p.name in s["path"].read_text()),
                            None)
            if home not in {s["key"] for s in steps}:
                if site.pass_ == 2:
                    site.find(p, "cited by no step document present: not shown on the page")
                continue
            try:
                body = p.read_text()
            except UnicodeDecodeError:
                if site.pass_ == 2:
                    site.find(p, "not text: not shown on the page")
                continue
            lang = LANGS.get(p.suffix.lower(), "")
            cls = f' class="language-{lang}"' if lang else ""
            attached.setdefault(home, []).append(f"<h2>{esc(rel)}</h2><pre><code{cls}>{esc(body)}</code></pre>")
        return attached

    def finish(self, figures, offline):
        self.offline = offline
        parts = self.html
        site = self.site
        steps, gate = parts["steps"], parts["gate"]
        now = datetime.datetime.now()
        stamp, day = now.strftime("%Y-%m-%d %H:%M"), now.strftime("%Y-%m-%d")
        shown = os.path.relpath(self.folder, site.top) if site.top else os.path.relpath(self.folder, Path.cwd())
        shown = shown.replace(os.sep, "/").rstrip("/") + "/"
        commit = (git(self.folder, "rev-parse", "--short", "HEAD") or "").strip()
        dirty = (git(self.folder, "status", "--porcelain", "--", ".") or "").strip()
        gen = f"Generated {stamp} from {esc(shown)}"
        if commit:
            gen += f" at commit {commit}" + (", with uncommitted edits" if dirty else "")
        title = site.service + (f" · {self.area}" if self.area else "")

        missing = [f for _, f, _, _ in STEPS if not (self.folder / f).exists()]
        missing += [p.name for p in (site.open_items_path, site.plan, site.context) if not p.exists()]
        if (self.folder / "data-design.md").exists():
            if not (self.folder / "data-dictionary.yaml").exists():
                missing.append("data-dictionary.yaml")
            if not (self.folder / "ddl").is_dir() and not (self.folder / "schema").is_dir():
                missing.append("ddl/ or schema/")
        unparsed = [f"{s['file']} (no Status line)" for s in steps if not s["status"]]
        if site.open_items_path.exists() and site.open_items is None:
            unparsed.append("open-items.md (no table with Id and Question columns)")
            site.find(site.open_items_path, "no table with Id and Question columns: no open item is shown")
        sources = []
        if missing:
            sources.append("Not present: " + ", ".join(missing))
        if unparsed:
            sources.append("Unparseable: " + ", ".join(unparsed))

        items = parts["items"]
        gate_phase = gate["phase"] if gate else None
        tabs_by_phase = {s["phase"]: s for s in steps}
        banner = ""
        if items["banner"]:
            rows = []
            for ph in sorted(items["banner"]):
                label = PHASE_NAMES.get(ph, f"Phase {ph}")
                if ph == gate_phase:
                    label += " · this phase"
                elif ph == 4:
                    label += " · phase 4, no tab"
                elif ph not in tabs_by_phase:
                    label += " · no tab"
                ids = ", ".join(f'<a class="idref" href="#{attr(i)}">{esc(i)}</a>' for i in items["banner"][ph])
                rows.append(f'<p><span class="when">{esc(label)}</span><span class="ids">{ids}</span></p>')
            banner = ('<div class="banner"><span class="chip blocking">Blocking</span><div class="rows">'
                      + "".join(rows) + "</div></div>")

        nav = []
        if parts["change"]:
            nav.append('<a class="tab change" data-tab="change" href="#change">Change</a>')
        for s in steps:
            badge = (f'<span class="badge {s["status"]}">{s["status"]}</span>' if s["status"]
                     else '<span class="badge">no Status line</span>')
            why = []
            if s["file"] in parts["touched"]:
                why.append("touched by the change")
            if s["changed"]:
                why.append("changes since approval")
            marker = f' <span class="touched"></span><span class="vh">{" · ".join(why)}</span>' if why else ""
            is_gate = s is gate
            chip = ' <span class="chip gate">Gate</span>' if is_gate else ""
            nav.append(f'<a class="tab{" gate" if is_gate else ""}" data-tab="{s["key"]}" href="#{s["key"]}">'
                       f'<span class="tn">{s["phase"]}</span><span class="tl">{s["name"]}</span> {badge}{marker}{chip}</a>')
        if 4 in items["no_tab"]:
            nav.append('<span class="tab no-tab"><span class="tn">4</span><span class="tl">Implementation</span> '
                       '<span class="note">in the code · no tab</span></span>')
        nav.append('<span class="spacer"></span>')
        if parts["plan"] is not None:
            nav.append('<a class="tab context" data-tab="plan" href="#plan">Plan</a>')
        if parts["context"] is not None:
            nav.append('<a class="tab context" data-tab="context" href="#context">Context</a>')

        panels = []
        if parts["change"]:
            panels.append('<section class="panel" data-tab="change">\n<div class="panel-head"><span class="pn">Change</span></div>\n'
                          + "".join(f'<div class="doc">\n{h}\n</div>\n' for h in parts["change"]) + "</section>")
        for s in steps:
            owed = sorted(items["owed"].get(s["phase"], []), key=lambda x: not x[0])
            body = "".join(h for _, h in owed) or '<p class="none">None.</p>'
            later = ""
            if s is gate and items["later"]:
                groups = []
                numbered = sorted(k for k in items["later"] if isinstance(k, int))
                named = [k for k in items["later"] if not isinstance(k, int)]
                for k in numbered + named:
                    if isinstance(k, int):
                        head = f"Phase {k} · {PHASE_NAMES.get(k, '')}" + ("" if k in tabs_by_phase else " · no tab")
                    else:
                        head = f"Decide by: {k}"
                    lis = "".join(h for _, h in sorted(items["later"][k], key=lambda x: not x[0]))
                    groups.append(f"<h4>{esc(head)}</h4><ul>{lis}</ul>")
                later = '<div class="later"><h3>Due at later phases</h3>' + "".join(groups) + "</div>"
            owed_html = f'<section class="owed"><h2>Decisions owed at this phase</h2>{body}{later}</section>'
            since = ""
            if s["changed"]:
                commit_, date, entries, uncommitted = s["changes"]
                lines = []
                for d, subject, ids in entries:
                    lines.append(f"<li>{esc(d)} · {esc(subject)}{self.ids_note(ids)}</li>")
                if uncommitted is not None:
                    lines.append(f"<li>Uncommitted edits{self.ids_note(uncommitted)}</li>")
                since = (f'<section class="owed"><h2>Changes since approval</h2>'
                         f"<p>Since APPROVED · {esc(date)} · commit {esc(commit_)}</p><ul>{''.join(lines)}</ul></section>")
            badge = f'<span class="badge {s["status"]}">{s["status"]}</span>' if s["status"] else ""
            data = "".join(parts["data"].get(s["key"], []))
            panels.append(f'<section class="panel" data-tab="{s["key"]}">\n<div class="panel-head"><span>Phase {s["phase"]}</span>'
                          f'<span class="pn">{s["name"]}</span>{badge}</div>\n{owed_html}\n{since}\n'
                          f'<div class="doc">\n{s["html"]}\n{data}\n</div>\n</section>')
        if parts["plan"] is not None:
            panels.append('<section class="panel" data-tab="plan">\n<div class="panel-head"><span class="pn">Plan</span></div>\n'
                          f'<div class="doc">\n{parts["plan"]}\n</div>\n</section>')
        if parts["context"] is not None:
            panels.append('<section class="panel" data-tab="context">\n<div class="panel-head"><span class="pn">Context</span></div>\n'
                          '<p class="context-note">Background the steps read: the existing environment, constraints, '
                          'conventions, warts. Not a design step and not approved here.</p>\n'
                          f'<div class="doc">\n{parts["context"]}\n</div>\n</section>')

        notice = (f"Generated from the markdown sources on {day} — do not edit; regenerate instead; "
                  "agents must consume the markdown, not this page.")
        if not self.diagrams:
            diagram_note = ""
        elif offline:
            diagram_note = "<p>Diagrams are pre-rendered inline SVG; the page works offline.</p>"
        else:
            diagram_note = ("<p>Diagrams load the Mermaid library from a CDN and need network access; "
                            "the rest of the page works offline.</p>")
        loader = ""
        if self.diagrams and not offline:
            config = json.loads((THEME / "mermaid.json").read_text())
            loader = CDN_LOADER % (MERMAID_CDN, json.dumps(config))
        body = "\n".join(panels)
        body = re.sub(r"\x01DIAGRAM(\d+)\x01", lambda m: figures[int(m.group(1))], body)
        gate_attr = f' data-gate="{gate["key"]}"' if gate else ""
        sources_html = "".join(f'<p class="sources">{esc(s)}</p>' for s in sources)
        page = f"""<!doctype html>
<!-- {notice} Sources: {esc(shown)}*.md. -->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · design review</title>
<style>{(THEME / "review-page.css").read_text()}</style>
</head>
<body{gate_attr}>
<div class="wrap">
<header class="top">
<h1>{esc(title)} <span class="what">· design review</span></h1>
<p class="gen">{gen}</p>
{sources_html}
{banner}
</header>
<nav class="tabs">
{chr(10).join(nav)}
</nav>
<main>
{body}
</main>
<footer><p>{notice}</p>{diagram_note}</footer>
</div>
<script>{(THEME / "review-page.js").read_text()}</script>
{loader}
</body>
</html>
"""
        tmp = self.out.with_name(f".{PAGE}.tmp")
        tmp.write_text(page)
        tmp.replace(self.out)

    def ids_note(self, ids):
        adds, changes, removes = ids
        parts = []
        if adds:
            parts.append("adds " + ", ".join(self.mention(i, "") if i in self.site.defs else esc(i) for i in adds))
        if changes:
            parts.append("changes " + ", ".join(self.mention(i, "") if i in self.site.defs else esc(i) for i in changes))
        if removes:
            parts.append("removes " + ", ".join(esc(i) for i in removes))
        return (" · " + "; ".join(parts)) if parts else ""


def exclude_from_git(page):
    """Adds a generated page to .git/info/exclude, unless git already ignores or tracks it."""
    top = git(page.parent, "rev-parse", "--show-toplevel")
    if not top:
        return None
    top = Path(top.strip())
    rel = page.resolve().relative_to(top.resolve()).as_posix()
    if git(top, "ls-files", "--error-unmatch", rel) is not None:
        return None
    if subprocess.run(["git", "-C", str(top), "check-ignore", "-q", rel]).returncode == 0:
        return None
    info = Path(top, (git(top, "rev-parse", "--git-path", "info/exclude") or ".git/info/exclude").strip())
    info.parent.mkdir(parents=True, exist_ok=True)
    text = info.read_text() if info.exists() else ""
    info.write_text(text + ("" if not text or text.endswith("\n") else "\n") + f"/{rel}\n")
    return info


def main(argv):
    mode = "auto"
    args = []
    it = iter(argv)
    for a in it:
        if a == "--diagrams":
            mode = next(it, "")
        elif a.startswith("--diagrams="):
            mode = a.split("=", 1)[1]
        elif a in ("-h", "--help"):
            print(__doc__)
            return 0
        else:
            args.append(a)
    if mode not in ("auto", "svg", "cdn"):
        print("--diagrams takes auto, svg or cdn")
        return 2
    root = Path(args[0] if args else "docs/backend-design")
    if not root.is_dir():
        print(f"{root}: no such directory")
        return 2
    site = Site(root, mode)
    error = site.render()
    if error:
        print(error)
        return 2
    for p in site.pages:
        gate = p.html["gate"]
        n = len(p.diagrams)
        how = "" if not n else (" (inline SVG)" if p.offline else " (from the CDN)")
        print(f"wrote {os.path.relpath(p.out, Path.cwd())} — opens on {gate['name'] if gate else 'its first tab'}; "
              f"{len(p.html['steps'])} phase tab(s); {n} diagram(s){how}")
        info = exclude_from_git(p.out)
        if info:
            print(f"added it to {os.path.relpath(info, Path.cwd())}")
    for f in site.findings:
        print(f)
    return 1 if site.findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
