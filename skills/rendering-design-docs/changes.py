"""What changed between two versions of a document, and how a changed text is marked.

A document is a list of parts (render.py lists them as it renders: a table row, a list item, a paragraph, a heading,
a code block, a diagram). compare() pairs the parts of two versions; mark_words() and code_diff() show one changed
part, its removed words struck through and its added words highlighted. No git, no files, no page.
Standard library only.
"""
import difflib
import html
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

ALIKE = 0.5        # two parts with no id in common are one part reworded from this similarity on
REWRITTEN = 0.3    # below it, a text is shown as all removed, then all added
FOLD_WORDS = 60    # a changed text longer than this folds its unchanged sentences
OPENING = 20       # but not its first one, up to this many words: it says what the text is about
CONTEXT = 3        # unchanged lines shown around a changed stretch of code


@dataclass(eq=False)
class Part:
    kind: str                # row, head (a table's header row), item, p, h, quote, code, diagram
    raw: str                 # what is compared
    id: str | None = None    # the id the part defines
    depth: int = 0           # how many lists it sits in
    html: str = ""           # its content as rendered
    cells: list = field(default_factory=list)      # a row's cells as rendered
    columns: list = field(default_factory=list)    # a row's column names
    head: list = field(default_factory=list)       # its table's header cells as rendered


@dataclass
class Comparison:
    new: list                # the new parts, as listed
    status: list             # per new part: same, new, changed or moved (to another section, and not reworded)
    old: dict                # new part's index -> the old part a changed one was
    origin: dict             # new part's index -> what a part that changed section was under, in words
    removed: dict            # new part's index (-1: before the first) -> the old parts removed after it
    count: int               # changes, as the page counts them


def likeness(a, b):
    a, b = (re.findall(r"\w+", p.raw) for p in (a, b))
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def keys(old, new):
    """What the parts of each version are matched on: their id, or their text. An id defined more than once goes with
    the same text first, the rest of its definitions in their order."""
    repeated = {id_ for parts in (old, new) for id_, n in Counter(p.id for p in parts).items() if id_ and n > 1}
    in_both = {(p.id, p.raw) for p in old} & {(p.id, p.raw) for p in new}

    def of(parts):
        seen = defaultdict(int)
        for p in parts:
            if not p.id:
                yield p.kind, "text", p.raw
            elif p.id not in repeated:
                yield p.kind, "id", p.id
            elif (p.id, p.raw) in in_both:
                yield p.kind, "id", p.id, p.raw
            else:
                yield p.kind, "id", p.id, seen[p.id]
                seen[p.id] += 1

    return list(of(old)), list(of(new))


def compare(old, new):
    ka, kb = keys(old, new)
    pair, gaps, moved = {}, [], set()    # pair: new index -> old index; moved: old indexes
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, ka, kb, autojunk=False).get_opcodes():
        if tag == "equal":
            pair.update(zip(range(j1, j2), range(i1, i2)))
        else:
            gaps.append((range(i1, i2), range(j1, j2)))
    # the same part, further up or down
    free = defaultdict(list)
    for olds, _ in gaps:
        for i in olds:
            free[ka[i]].append(i)
    for _, news in gaps:
        for j in news:
            if free[kb[j]]:
                pair[j] = free[kb[j]].pop(0)
                moved.add(pair[j])
    # a part reworded where it stood
    used = set(pair.values())
    for olds, news in gaps:
        olds = [i for i in olds if i not in used]
        news = [j for j in news if j not in pair]
        found = []
        for i in olds:
            for j in news:
                a, b = old[i], new[j]
                if a.kind != b.kind or (a.id and b.id):
                    continue
                score = 1 if a.kind == "diagram" else likeness(a, b)
                if score >= ALIKE:
                    found.append((-score, abs((i - olds[0]) - (j - news[0])), i, j))
        for _, _, i, j in sorted(found):
            if i not in used and j not in pair:
                pair[j] = i
                used.add(i)

    origin = origins(old, new, pair, moved)
    status, was = [], {}
    for j, p in enumerate(new):
        i = pair.get(j)
        if i is None:
            status.append("new")
        elif old[i].raw == p.raw:
            status.append("moved" if j in origin else "same")
        else:
            status.append("changed")
            was[j] = old[i]
    removed, place = defaultdict(list), {i: j for j, i in pair.items()}
    for i, p in enumerate(old):
        if i not in place:
            removed[place_of_removed(i, len(old), place, moved)].append(p)
    # a new or a removed table is counted by its rows
    count = sum(s in ("changed", "moved") or (s == "new" and p.kind != "head") for s, p in zip(status, new))
    count += sum(p.kind != "head" for ps in removed.values() for p in ps)
    return Comparison(new, status, was, origin, dict(removed), count)


def containers(parts):
    """The index of what each part stands directly under: a row its table's header, anything in a list its item, the
    rest the heading above (for a heading, the one of a higher level); None at the top."""
    out, headings, items, head = [], [], [], None      # headings: (level, index); items: the open item per depth
    for k, p in enumerate(parts):
        if p.kind == "h" and not p.depth:
            level = int(p.raw.split(" ", 1)[0])
            headings = [h for h in headings if h[0] < level]
        items = items[:p.depth - 1 if p.kind == "item" else p.depth]
        section = headings[-1][1] if headings else None
        out.append(head if p.kind == "row" else next((i for i in reversed(items) if i is not None), section))
        if p.kind == "h" and not p.depth:
            headings.append((level, k))
        elif p.kind == "item":
            items += [None] * (p.depth - 1 - len(items)) + [k]
        elif p.kind == "head":
            head = k
    return out


def origins(old, new, pair, moved):
    """What each part now under another section, item or table was under. Only the top of what moved is named: the
    parts below it are still under it. A heading put in, taken out or retitled moves nothing."""
    under_old, under_new, out = containers(old), containers(new), {}
    kept = set(pair.values())
    for j, i in pair.items():
        a, b = under_old[i], under_new[j]
        same = a is None and b is None if a is None or b is None else pair.get(b) == a
        both_stay = (a is None or a in kept) and (b is None or b in pair)
        if not same and (both_stay or i in moved):
            out[j] = name_of(old, under_old, a)
    return out


def name_of(parts, under, k):
    if k is None:
        return "the title" if parts and parts[0].kind == "h" else "no heading"
    p = parts[k]
    if p.kind == "head":
        return name_of(parts, under, under[k])
    if p.id:
        return p.id
    words = re.sub(r"[*_`]", "", p.raw.split(" ", 1)[-1] if p.kind == "h" else p.raw).split()
    return " ".join(words[:8]) + (" …" if len(words) > 8 else "")


def place_of_removed(i, n, place, moved):
    """The new index a removed old part is shown after: where the text around it is now, not where one neighbour
    moved to on its own."""
    before = next((k for k in range(i - 1, -1, -1) if k in place), None)
    after = next((k for k in range(i + 1, n) if k in place), None)
    if before is None:
        return -1
    if before not in moved or (after in moved and place[after] > place[before]):
        return place[before]
    if after is not None and after not in moved:
        return place[after] - 1
    return next((place[k] for k in range(before, -1, -1) if k in place and k not in moved), -1)


def old_cells(cells, columns, new_columns):
    """An old row's cells laid under the new columns; the cell of a dropped column, or past the last one, joins the
    one before it."""
    if len(columns) == len(new_columns):
        last = len(columns) - 1
        return list(cells[:last]) + [" | ".join(cells[last:])]
    out, at = [""] * len(new_columns), 0
    for k, cell in enumerate(cells):
        name = columns[k] if k < len(columns) else None
        if name in new_columns:
            at = new_columns.index(name)
        out[at] = f"{out[at]} {cell}".strip()
    return out


# -- marking a changed text --

TOKEN = re.compile(r"<[^>]*>|\s+|&#?\w+;|[^\W_]+|[^\w\s<&]|[_&]")


def tokens(fragment):
    return TOKEN.findall(fragment)


def is_word(token):
    return not token.isspace() and not (token.startswith("<") and token.endswith(">"))


def word_ops(a, b):
    """The word edits from a to b, as (old words, new range), with stray matches inside a rewrite dropped."""
    m = difflib.SequenceMatcher(None, a, b, autojunk=False)
    if m.ratio() < REWRITTEN:
        return [(0, len(a), 0, len(b))] if a or b else []
    out = []
    for tag, i1, i2, j1, j2 in m.get_opcodes():
        if tag == "equal":
            continue
        if out:
            p = out[-1]
            between = j1 - p[3]
            if between <= 2 and between < min((p[1] - p[0]) + (p[3] - p[2]), (i2 - i1) + (j2 - j1)):
                out[-1] = (p[0], i2, p[2], j2)
                continue
        out.append((i1, i2, j1, j2))
    return out


BREAK = re.compile(r"</?(?:br|p|li|ul|ol|t[rdh]|table|pre|div|blockquote)\b")


def plain(tokens_, first, last):
    """The text from the first to the last word given, tags dropped."""
    n, out = -1, []
    for t in tokens_:
        if BREAK.match(t):
            t = " "
        if is_word(t):
            n += 1
        if first <= n < last and (is_word(t) or (t.isspace() and out)):
            out.append(t)
    return re.sub(r"\s+", " ", "".join(out)).strip()


LINK = re.compile(r'<a href="([^"]*)"[^>]*>(.*?)</a>', re.S)


def note(text):
    return f' <span class="mark note">{text}</span>'


def unseen(old, new, any_word):
    """Names the changes no word shows: a link's target, or the formatting when nothing else changed."""
    was = {text: href for href, text in LINK.findall(old)}
    kept = {href for href, _ in LINK.findall(old)}
    links = [was[text] for href, text in LINK.findall(new) if text in was and was[text] != href and href not in kept]
    return "".join(note(f"link was {href}") for href in links) or ("" if any_word else note("formatting only"))


def mark_words(old, new):
    """`new` with the words `old` lacks in <ins>, and the words it dropped, as plain text, in <del>."""
    a, b = tokens(old), tokens(new)
    ops = word_ops([t for t in a if is_word(t)], [t for t in b if is_word(t)])
    added = {n for _, _, j1, j2 in ops for n in range(j1, j2)}
    cuts = {j1: plain(a, i1, i2) for i1, i2, j1, _ in ops if i2 > i1}
    out, n = [], 0                       # out: (html, words, touched, tag)
    for t in b:
        if not is_word(t):
            opens = t.startswith("<") and not t.startswith("</")
            if opens and n in cuts:      # before the tag, so that the removed words stay outside it
                out += [(f'<del class="cut">{cuts.pop(n)}</del>', 0, True, None), (" ", 0, False, None)]
            out.append((t, 0, False, t if t.startswith("<") else None))
            continue
        if n in cuts:
            out += [(f'<del class="cut">{cuts.pop(n)}</del>', 0, True, None), (" ", 0, False, None)]
        out.append((t, 1, n in added, None))
        n += 1
    for cut in cuts.values():
        out += [(" ", 0, False, None), (f'<del class="cut">{cut}</del>', 0, True, None)]
    out = wrap_added(out)
    return (fold(out) if n > FOLD_WORDS else "".join(x[0] for x in out)) + unseen(old, new, bool(ops))


def wrap_added(pieces):
    """Each run of added words, up to the next tag, in one <ins>."""
    out, run, tail = [], [], []

    def close():
        if run:
            out.append((f'<ins class="add">{"".join(x[0] for x in run)}</ins>', sum(x[1] for x in run), True, None))
        out.extend(tail)
        run.clear()
        tail.clear()

    for p in pieces:
        if p[1] and p[2]:
            run.extend(tail)
            tail.clear()
            run.append(p)
        elif run and p[0].isspace():
            tail.append(p)
        else:
            close()
            out.append(p)
    close()
    return out


VOID = re.compile(r"<(?:br|img)\b")


def fold(pieces):
    """The marked text, each stretch of sentences with no change in <span class="rest">."""
    sentences, cur, depth, last = [], [], 0, ""
    for k, p in enumerate(pieces):
        cur.append(p)
        if p[3] and not VOID.match(p[3]):
            depth += -1 if p[3].startswith("</") else 1
        elif not p[3] and p[0].strip():
            last = p[0][-1]
        follows = pieces[k + 1][0] if k + 1 < len(pieces) else " "
        ends = last in ".;!?" and follows[:1].isspace() or p[0].startswith("<br")
        name = not sentences and p[0] == "</strong>" and cur[0][0] == "<strong>"  # the bold name a text opens with
        if depth == 0 and (ends or name) and not p[0].isspace():
            sentences.append(cur)
            cur = []
    if cur:
        sentences.append(cur)
    out, rest = [], []

    def close():
        text = "".join(x[0] for s in rest for x in s)
        if text.strip():
            lead = text[:len(text) - len(text.lstrip())]
            out.append(f'{lead}<span class="rest">{text.lstrip()}</span>')
        else:
            out.append(text)
        rest.clear()

    for k, s in enumerate(sentences):
        if any(x[2] for x in s) or (k == 0 and sum(x[1] for x in s) <= OPENING):
            close()
            out.append("".join(x[0] for x in s))
        else:
            rest.append(s)
    close()
    return "".join(out)


# -- code and data files, line by line --

LABELS = {"new": "New", "changed": "Changed", "moved": "Moved", "removed": "Removed"}


def label(status):
    return f'<span class="mark {status}">{LABELS[status]}</span>'


def code_diff(old, new, language, parts=True):
    """(html, changed stretches) of a code block: changed lines marked, long unchanged stretches in <details>.
    With `parts`, each changed stretch is a labelled part of its own."""
    a, b = old.splitlines(), new.splitlines()
    stretches = []           # [changed?, [(sign, line)]]
    ops = difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
    for tag, i1, i2, j1, j2 in ops:
        lines = [("", l) for l in b[j1:j2]] if tag == "equal" else \
            [("-", l) for l in a[i1:i2]] + [("+", l) for l in b[j1:j2]]
        short = tag == "equal" and j2 - j1 < CONTEXT and 0 < j1 and j2 < len(b)
        if stretches and (short or (tag != "equal" and stretches[-1][0])):
            stretches[-1][1].extend(lines)
        else:
            stretches.append([tag != "equal", lines])
    cls = f' class="language-{html.escape(language, quote=True)}"' if language else ""

    def pre(lines):
        shown = []
        for sign, line in lines:
            text = html.escape(line, quote=False)
            shown.append(f'<ins class="add">{text}</ins>' if sign == "+" else
                         f'<del class="cut">{text}</del>' if sign == "-" else text)
        return f"<pre><code{cls}>" + "\n".join(shown) + "</code></pre>" if lines else ""

    out, hunks = [], 0
    for k, (changed, lines) in enumerate(stretches):
        if changed:
            hunks += 1
            signs = {s for s, _ in lines}
            status = "new" if signs == {"+"} else "removed" if signs == {"-"} else "changed"
            out.append(f'<div class="part {status} hunk">{label(status)}{pre(lines)}</div>' if parts else
                       f'<div class="hunk">{pre(lines)}</div>')
            continue
        before = CONTEXT if k else 0
        after = CONTEXT if k + 1 < len(stretches) else 0
        middle = lines[before:len(lines) - after]
        if len(middle) <= CONTEXT:
            out.append(pre(lines))
        else:
            out.append(pre(lines[:before]) + '<details class="same" open><summary class="mark">'
                       f"{len(middle)} unchanged lines</summary>{pre(middle)}</details>" + pre(lines[len(lines) - after:]))
    return f'<div class="code-diff">{"".join(out)}</div>', hunks
