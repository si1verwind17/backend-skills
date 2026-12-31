#!/usr/bin/env python3
"""Mechanical checks on a building-backend-services document set.

Usage:
  python3 check_docs.py [docs-dir]          the self-check (default docs-dir: docs/backend-design)
  python3 check_docs.py --gate [docs-dir]   before presenting a gate or a stop: adds the git checks,
                                            then names the shape to present in

Prints one line per finding (path:line: message) and exits 1 when there is any.
With --gate and no finding, prints the shape of the message this gate presents.
Standard library only; the git checks run when docs-dir is inside a git repository.
What it cannot judge (whether a change needs approval, whether a decision is
sound) stays with the author and the agent review.
"""
import re
import subprocess
import sys
from pathlib import Path

STEP_DOCS = {"requirements.md", "data-design.md", "architecture-design.md", "stack-selection.md"}
STATUS_RE = re.compile(
    r"^Status: (?:(?:DRAFT|REVIEWED) · \d{4}-\d{2}-\d{2}"
    r"|APPROVED · \d{4}-\d{2}-\d{2}(?: (?:[01]\d|2[0-3]):[0-5]\d)? · approved by [^·]+)$"
)
DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
STATUS_WORD_RE = re.compile(r"\b(?:APPROVED|REVIEWED|DRAFT)\b")
OI_RE = re.compile(r"\bOI-\d+\b")
BARE_ID_RE = re.compile(r"(?<![\w\-–])(?:UC|NF|LD|DD|EV|AD|SD|R|E|W|I)\d{1,2}(?![\w-])")  # a range's end ("CORE-R5–R7") is not bare
OI_COLUMNS = ["Id", "Question", "Raised in", "Blocks", "Decide by", "Owner",
              "Recommendation", "Assumption in force"]
MODES = {"gated", "auto until design done", "auto until feature done", "auto until done"}
STATE_RE = re.compile(
    r"^(?:later|to do|in design|awaiting approval|design approved|building|built|parked \(OI-\d+\))$"
)

findings = []


def report(path, line, message):
    findings.append(f"{path}:{line}: {message}")


def cells(row):
    return [c.strip() for c in row.strip().strip("|").split("|")]


def check_header(path):
    lines = path.read_text().splitlines()
    head = {}
    for n, line in enumerate(lines[:8], 1):
        for key in ("Status:", "Form:", "Builds on:"):
            if line.startswith(key):
                head[key] = (n, line)
    for key in ("Status:", "Form:", "Builds on:"):
        if key not in head:
            report(path, 1, f"header has no '{key}' line (documents.md, Header)")
    if "Status:" in head:
        n, line = head["Status:"]
        if not STATUS_RE.match(line):
            report(path, n, "Status line holds one value and its stamp, nothing else: "
                            "'Status: DRAFT|REVIEWED · <date>' or 'Status: APPROVED · <date> · approved by <name>' "
                            "(<date> <hh:mm> for a further approval on the same day)")
    if "Form:" in head:
        n, line = head["Form:"]
        if line.strip() not in ("Form: design", "Form: built"):
            report(path, n, "Form is 'design' or 'built'")
    if "Builds on:" in head:
        n, line = head["Builds on:"]
        if DATE_RE.search(line) or STATUS_WORD_RE.search(line) or OI_RE.search(line):
            report(path, n, "Builds on names documents and ids only — no status, date or open-item id")


def check_open_items(path):
    """Returns the ids of the open items."""
    ids, header_seen, blocking_done = set(), False, False
    for n, line in enumerate(path.read_text().splitlines(), 1):
        if not line.startswith("|"):
            continue
        row = cells(line)
        if not header_seen:
            header_seen = True
            if row != OI_COLUMNS:
                report(path, n, "columns are exactly: " + " | ".join(OI_COLUMNS))
            continue
        if set("".join(row)) <= set("-: "):
            continue
        if len(row) != len(OI_COLUMNS):
            report(path, n, f"row has {len(row)} cells, not {len(OI_COLUMNS)}")
            continue
        if not OI_RE.fullmatch(row[0]):
            report(path, n, f"id '{row[0]}' is not OI-<n>")
        ids.add(row[0])
        if any("<br" in c for c in row) or re.search(r"\bUpdated?\b", line):
            report(path, n, "each cell is one line, with no dated updates (documents.md, open-items.md)")
        blocking = row[3].lower() != "no"
        read_plan = "read plan" in row[1].lower()
        if blocking and blocking_done and not read_plan:
            report(path, n, "rows are sorted by Blocks: blocking rows come before 'no'")
        if not blocking:
            blocking_done = True
    return ids


def check_plan(path):
    text = path.read_text()
    for key in ("Size:", "Run mode:", "Reviewer:"):
        if not re.search(rf"^{key} \S", text, re.M):
            report(path, 1, f"plan.md has no '{key}' line (documents.md, plan.md)")
    m = re.search(r"^Run mode: (.+)$", text, re.M)
    if m and m.group(1).strip() not in MODES:
        report(path, 1, "Run mode is one of: " + ", ".join(sorted(MODES)))
    header, rows = None, []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.startswith("|"):
            continue
        row = cells(line)
        if header is None:
            header = row
            if row[:1] != ["Chunk"] or row[-1:] != ["State"]:
                report(path, n, "chunk table columns: Chunk | Code | Covers | Depends on | State")
            continue
        if set("".join(row)) <= set("-: "):
            continue
        rows.append((n, row))
        if not STATE_RE.match(row[-1]):
            report(path, n, f"state '{row[-1]}' is not one of the plan.md states")
    check_chunk_order(path, header or [], rows)


def check_chunk_order(path, header, rows):
    """Each chunk is listed after the chunks it depends on."""
    if "Depends on" not in header:
        return
    dep_col = header.index("Depends on")
    code_col = header.index("Code") if "Code" in header else None
    position = {}
    for i, (_, row) in enumerate(rows):
        position[row[0].lower()] = i
        if code_col is not None and len(row) > code_col:
            position[row[code_col].lower()] = i
    for i, (n, row) in enumerate(rows):
        if len(row) <= dep_col:
            continue
        for dep in re.split(r",|;|/|\band\b", re.sub(r"\(.*?\)", "", row[dep_col])):
            j = position.get(dep.strip().lower())
            if j is not None and j > i:
                report(path, n, f"'{row[0]}' depends on '{dep.strip()}', listed below it: order each "
                                "chunk after the chunks it depends on (run-modes.md, Splitting by feature)")


def check_prefixes(path):
    """In a set split by feature, every id but OI carries its area's code."""
    fenced = False
    for n, line in enumerate(path.read_text().splitlines(), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        if fenced:
            continue
        bare = sorted(set(BARE_ID_RE.findall(re.sub(r"`[^`]*`", "", line))))
        if bare:
            report(path, n, f"id(s) without an area prefix: {', '.join(bare)} — in a set split by "
                            "feature every id but OI carries its area's code (documents.md, Ids)")


YAML_KEY_RE = re.compile(r"^\s*(?:- )?[^\s#\"'][^:#]*:(?:\s|$)")
FLOW_MAP_RE = re.compile(r"^(\s*(?:- )?[^\s#][^:#]*:\s*)\{(.*)\}\s*(?:#.*)?$")


def close_quote(text, start):
    """Index of the quote that closes the quoted scalar opening at text[start], or -1."""
    quote, i = text[start], start + 1
    while i < len(text):
        if quote == '"' and text[i] == "\\":
            i += 2
            continue
        if text[i] == quote:
            if quote == "'" and text[i + 1:i + 2] == "'":
                i += 2
                continue
            return i
        i += 1
    return -1


def split_flow(inner):
    """Split a one-line flow mapping's content at its own commas: outside quoted values and
    outside nested [...] or {...}."""
    parts, start, i, depth = [], 0, 0, 0
    while i < len(inner):
        before = inner[start:i].rstrip()
        if inner[i] in "\"'" and (not before or before[-1] in ":[{,"):
            end = close_quote(inner, i)
            i = len(inner) if end < 0 else end + 1
            continue
        if inner[i] in "[{":
            depth += 1
        elif inner[i] in "]}":
            depth -= 1
        elif inner[i] == "," and depth == 0:
            parts.append(inner[start:i])
            start = i + 1
        i += 1
    parts.append(inner[start:])
    return [p.strip() for p in parts if p.strip()]


def check_quoted(path, n, value):
    """A double- or single-quoted value ends at its closing quote; text after it breaks the file."""
    end = close_quote(value, 0)
    if end >= 0 and value[end + 1:].strip() and not value[end + 1:].lstrip().startswith("#"):
        report(path, n, f"a quoted value holds an unescaped {value[0]} (the file does not parse): "
                        "escape it, or quote with the other mark")


def check_yaml(path):
    """The two ways a hand-written data file breaks: a quote inside a quoted value, and a comma
    inside an unquoted flow-mapping value, which YAML reads as an extra key."""
    for n, line in enumerate(path.read_text().splitlines(), 1):
        flow = FLOW_MAP_RE.match(line)
        if flow:
            for part in split_flow(flow.group(2)):
                key, sep, value = part.partition(":")
                if not sep or (value and not value[0].isspace()):
                    report(path, n, f"'{part}' reads as a key of its own: a comma splits the unquoted "
                                    "value before it; quote that value")
                elif value.strip()[:1] in ("\"", "'"):
                    check_quoted(path, n, value.strip())
        elif YAML_KEY_RE.match(line):
            value = line.split(":", 1)[1].strip()
            if value[:1] in ("\"", "'"):
                check_quoted(path, n, value)


def git(root, *args):
    try:
        r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    except FileNotFoundError:
        return None
    return r.stdout if r.returncode == 0 else None


def head_line(path, key):
    return next((l for l in path.read_text().splitlines()[:8] if l.startswith(key)), "")


def check_git(docs, step_docs, gate):
    """Returns the step documents that are, or once were, APPROVED."""
    approved = {p for p in step_docs if head_line(p, "Status:").startswith("Status: APPROVED")}
    if git(docs, "rev-parse", "HEAD") is None:
        if gate:
            report(docs, 0, "not in a git repository with a commit: commit the work on a local branch")
        return approved
    for path in step_docs:
        ever = git(docs, "log", "--format=%h", "-G", "^Status: APPROVED", "--", str(path.resolve()))
        if ever and ever.strip() and path not in approved:
            report(path, 1, "this document was APPROVED: an edit keeps its Status line "
                            "(documents.md, Changes since an approval)")
            approved.add(path)
        committed = git(docs, "show", f"HEAD:./{path.relative_to(docs).as_posix()}")
        if committed and path not in approved and re.search(r"^Status: DRAFT", committed, re.M):
            report(path, 1, "committed with 'Status: DRAFT': a cycle commits only after its review is "
                            "re-verified, its header then reading REVIEWED — finish the review, never "
                            "just the header (SKILL.md, cycle steps 3-4)")
    if not gate:
        return approved
    for path in step_docs:
        if head_line(path, "Status:").startswith("Status: DRAFT"):
            report(path, 1, "a gate presents reviewed documents: Status reads REVIEWED once the "
                            "review's fixes are re-verified (SKILL.md, cycle step 3)")
    branch = (git(docs, "branch", "--show-current") or "").strip()
    if branch in ("main", "master", ""):
        report(docs, 0, f"on '{branch or 'a detached HEAD'}': every run — recording a ruling included — "
                        "commits on a local branch (backend/<service> or backend/<change-slug>)")
    dirty = git(docs, "status", "--porcelain", "--", str(docs.resolve()))
    if dirty and dirty.strip():
        report(docs, 0, "uncommitted changes: commit the phase's work, the review's result in the message")
    return approved


def template(heading):
    text = (Path(__file__).resolve().parent / "run-modes.md").read_text()
    section = text.split(heading, 1)[1]
    return re.search(r"```markdown\n(.*?)```", section, re.S).group(1).rstrip()


def print_shape(docs, step_docs, approved):
    """Names the shape of the message this gate presents."""
    plan = docs / "plan.md"
    m = re.search(r"^Run mode: (.+)$", plan.read_text(), re.M) if plan.exists() else None
    mode = m.group(1).strip() if m else "gated"
    if mode.startswith("auto"):
        print(f"Run mode: {mode}. A gate before this mode's stop passes on its own: present nothing "
              "and go on to the next phase. At the stop, set each stopped chunk's plan.md state to "
              "'awaiting approval' (or 'parked (OI-n)'), commit, then present the stop's sitting "
              "(run-modes.md) in this shape, as your final message, with no background wait left running:")
        print(template("## The stop's sitting"))
    elif not approved and any(head_line(p, "Form:").strip() == "Form: built" for p in step_docs):
        print("This is the import's gate (changes-and-import.md): your consistency-pass findings as "
              "a list, first; the review findings with dispositions; the open items (blocking first); "
              "ask the user to approve the documents as they stand, named 'import' — no step count; "
              "say that changes enter through triage afterwards; ask the run mode later changes use; "
              "then the review page's path, last, rendered just before; as your final message, with no "
              "background wait left running.")
    elif not approved:
        print("No document is approved yet: this gate is the start sitting (run-modes.md). "
              "Present it in this shape, every part included, as your final message, with no "
              "background wait left running:")
        print(template("## The start sitting"))
    else:
        print("Present the gate as SKILL.md's 'Gate presentation is glanceable' says: your "
              "consistency-pass findings as a list, first; the review findings with dispositions; the changes since each approval in two groups, the open "
              "items (blocking first), the run mode while the user has not chosen one (a plan.md "
              "you created reads gated), the next-step line, then the review page's path, last, rendered "
              "just before; as your final message, with no background wait left running.")


def main(argv):
    gate = "--gate" in argv
    args = [a for a in argv if a != "--gate"]
    docs = Path(args[0] if args else "docs/backend-design")
    if not docs.is_dir():
        print(f"{docs}: no such directory")
        return 2
    md = [p for p in sorted(docs.rglob("*.md")) if "changes" not in p.relative_to(docs).parts]
    step_docs = [p for p in md if p.name in STEP_DOCS]
    open_items = docs / "open-items.md"
    open_ids = check_open_items(open_items) if open_items.exists() else set()
    if not open_items.exists():
        report(open_items, 0, "missing (documents.md, open-items.md)")
    for path in step_docs:
        check_header(path)
    for path in md:
        if path == open_items:
            continue
        for n, line in enumerate(path.read_text().splitlines(), 1):
            for oi in sorted(set(OI_RE.findall(line)) - open_ids):
                report(path, n, f"cites {oi}, which is not an open item: cite the decision that settled it")
    for path in sorted([*docs.rglob("*.yaml"), *docs.rglob("*.yml")]):
        if "changes" not in path.relative_to(docs).parts:
            check_yaml(path)
    plan = docs / "plan.md"
    if plan.exists() and re.search(r"^Size: split by feature", plan.read_text(), re.M):
        for path in step_docs:
            check_prefixes(path)
    if plan.exists():
        check_plan(plan)
    else:
        report(plan, 0, "missing (documents.md, plan.md)")
    approved = check_git(docs, step_docs, gate)
    for line in findings:
        print(line)
    if gate and not findings:
        print_shape(docs, step_docs, approved)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
