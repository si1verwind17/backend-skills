"""Tests for skills/rendering-design-docs/changes.py. Run: python3 -m unittest discover -s tools/tests"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "rendering-design-docs"))
from changes import Part, code_diff, compare, mark_words, old_cells  # noqa: E402


def parts(*specs):
    """Each spec is "id: text", ": text" for a part with no id."""
    out = []
    for s in specs:
        id_, raw = s.split(": ", 1)
        out.append(Part("row", raw, id_ or None))
    return out


def summary(old, new):
    c = compare(old, new)
    removed = {k: [p.raw for p in v] for k, v in c.removed.items()}
    return c.status, {k: p.raw for k, p in c.old.items()}, removed, c.count


def without(html, tag):
    return re.sub(rf"<{tag}\b[^>]*>.*?</{tag}>", "", html, flags=re.S)


def words(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html)).strip()


class Compare(unittest.TestCase):
    def test_parts_pair_by_id_and_by_position(self):
        old = parts("R1: a rule about lockers", ": the fee is due at noon today", ": last")
        new = parts("R1: a rule about boxes", ": the fee is due at midnight today", ": last", "R2: added")
        self.assertEqual(summary(old, new),
                         (["changed", "changed", "same", "new"],
                          {0: "a rule about lockers", 1: "the fee is due at noon today"}, {}, 3))

    def test_a_part_that_only_moved_is_the_same(self):
        old = parts("R1: one", "R2: two", ": three", ": four")
        new = parts(": four", "R2: two", "R1: one", ": three")
        self.assertEqual(summary(old, new), (["same"] * 4, {}, {}, 0))

    def test_a_removed_part_keeps_its_place(self):
        old = parts("R1: one", "R2: two words here", "R3: three")
        self.assertEqual(summary(old, parts("R1: one", "R3: three")), (["same", "same"], {}, {0: ["two words here"]}, 1))
        self.assertEqual(summary(old, parts("R2: two words here", "R3: three"))[2], {-1: ["one"]})

    def test_a_removed_part_stays_when_the_one_before_it_moved_away(self):
        old = parts(": pay", "R1: by card", "R2: retry it", ": refund", "R5: in a week")
        new = parts(": pay", "R9: by cash", ": refund", "R5: in a week", "R1: by card")
        self.assertEqual(summary(old, new)[2], {1: ["retry it"]})

    def test_a_removed_part_goes_with_the_section_that_moved(self):
        old = parts(": a", "R1: one", "R2: two", "R3: three", ": b", "R4: four", "R5: five", "R6: six", "R7: seven")
        new = parts(": b", "R4: four", "R5: five", "R6: six", "R7: seven", ": a", "R1: one", "R3: three")
        self.assertEqual(summary(old, new)[2], {6: ["two"]})

    def test_an_unrelated_table_is_not_the_old_one_reworded(self):
        old = [Part("head", "Key | TTL | Why"), Part("row", "cart | 5m | fast")]
        new = [Part("head", "Topic | Consumer"), Part("row", "orders | billing")]
        self.assertEqual(compare(old, new).status, ["new", "new"])

    def test_a_new_id_is_never_the_old_one_reworded(self):
        status, _, removed, _ = summary(parts("R1: the same words"), parts("R2: the same words"))
        self.assertEqual((status, removed), (["new"], {-1: ["the same words"]}))

    def test_repeated_rows_and_ids_pair_once(self):
        old = parts(": x", ": x", "R1: first", "R1: second")
        new = parts(": x", ": x", ": x", "R1: first", "R1: second edit")
        status, was, removed, count = summary(old, new)
        self.assertEqual(sorted(status), ["changed", "new", "same", "same", "same"])
        self.assertEqual((list(was.values()), removed, count), (["second"], {}, 2))

    def test_a_repeated_id_pairs_with_its_own_text_first(self):
        old = parts("A1: the query", "A2: other", "A1: the index")
        self.assertEqual(summary(old, parts("A2: other", "A1: the index", "A1: the query"))[3], 0)
        self.assertEqual(summary(old, parts("A1: the index", "A2: other", "A1: the query edited"))[:2],
                         (["same", "same", "changed"], {2: "the query"}))

    def test_a_table_head_is_no_change_of_its_own_when_its_table_is_new(self):
        new = [Part("head", "| A | B |", None), Part("row", "| 1 | 2 |", None)]
        self.assertEqual(compare([], new).count, 1)


class MarkWords(unittest.TestCase):
    def check(self, old, new):
        out = mark_words(old, new)
        self.assertEqual(words(without(out, "del")), words(new))
        return out

    def test_replaced_words(self):
        self.assertEqual(self.check("never reweighted at all", "never trimmed at all"),
                         'never <del class="cut">reweighted</del> <ins class="add">trimmed</ins> at all')

    def test_added_and_removed_words(self):
        self.assertEqual(self.check("after its buy", "after its first buy"), 'after its <ins class="add">first</ins> buy')
        self.assertEqual(self.check("after its first buy", "after its buy"), 'after its <del class="cut">first</del> buy')
        self.assertEqual(self.check("kept until noon", "kept"), 'kept <del class="cut">until noon</del>')

    def test_marks_never_cross_a_tag(self):
        out = self.check("call <code>GET /a</code> then stop here",
                         'call <code>PUT /a/{id}</code> <strong>and <a href="#R1">R1</a></strong> then stop here')
        depth = []
        for close, tag in re.findall(r"<(/?)(\w+)", out):
            if close:
                self.assertEqual(depth.pop(), tag)
            else:
                depth.append(tag)
        self.assertEqual(depth, [])
        self.assertIn('href="#R1"', out)

    def test_a_link_added_around_the_same_word_is_no_change(self):
        self.assertNotIn("<ins", mark_words("see R1 now", 'see <a href="#R1">R1</a> now'))

    def test_a_rewritten_text_is_shown_whole(self):
        out = self.check("alpha beta gamma delta", "one two gamma three four five")
        self.assertEqual(out.count("<del"), 1)

    def test_a_long_text_folds_its_unchanged_sentences(self):
        same = " ".join(f"Sentence number {n} says the usual thing about lockers." for n in range(12))
        out = self.check(f"{same} The fee is 5. {same}", f"{same} The fee is 7. {same}")
        self.assertEqual(out.count('<span class="rest">'), 2)
        shown = words(without(without(out, "span"), "del"))
        self.assertIn("The fee is 7.", shown)
        self.assertLess(len(shown.split()), 20)
        self.assertNotIn("rest", self.check("The fee is 5. It is due.", "The fee is 7. It is due."))


    def test_a_folded_text_keeps_its_opening(self):
        same = " ".join(f"Sentence number {n} says the usual thing about lockers." for n in range(12))
        for opening, kept in (("<strong>UC5 Rent a locker.</strong>", "UC5 Rent a locker."),
                              ("<strong>App API</strong>: " + "many words " * 20 + "end.", "App API")):
            out = self.check(f"{opening} {same} The fee is 5.", f"{opening} {same} The fee is 7.")
            self.assertIn(kept, words(without(out, "span")))
            self.assertLess(len(words(without(out, "span")).split()), 20)


    def test_a_line_break_keeps_removed_words_apart(self):
        self.assertIn("first line second line", self.check("first line<br>second line<br>keep", "keep"))

    def test_a_link_with_another_target_says_what_it_was(self):
        out = mark_words('see <a href="a.md">the spec</a>', 'see <a href="b.md">the spec</a>')
        self.assertIn('<span class="mark note">link was a.md</span>', out)

    def test_a_change_of_formatting_alone_says_so(self):
        self.assertIn('<span class="mark note">formatting only</span>', mark_words("a rule", "a <strong>rule</strong>"))


class Cells(unittest.TestCase):
    def test_cells_follow_their_column(self):
        self.assertEqual(old_cells(["1", "2"], ["A", "B"], ["A", "New", "B"]), ["1", "", "2"])
        self.assertEqual(old_cells(["1", "2", "3"], ["A", "B", "C"], ["A", "C"]), ["1 2", "3"])
        self.assertEqual(old_cells(["1", "2"], ["A", "B"], ["A", "Renamed"]), ["1", "2"])

    def test_cells_past_the_last_column_join_it(self):
        self.assertEqual(old_cells(["1", "open", "lost"], ["A", "B"], ["A", "B"]), ["1", "open | lost"])


class CodeDiff(unittest.TestCase):
    def test_changed_lines_marked_and_long_stretches_folded(self):
        old = [f"line {n}" for n in range(40)]
        new = old[:20] + ["added <b>"] + old[20:30] + ["line thirty"] + old[31:]
        out, hunks = code_diff("\n".join(old), "\n".join(new), "sql")
        self.assertEqual(hunks, 2)
        self.assertIn('<ins class="add">added &lt;b&gt;</ins>', out)
        self.assertIn('<del class="cut">line 30</del>', out)
        self.assertIn('17 unchanged lines</summary>', out)
        self.assertEqual(out.count("<details"), out.count("</details>"))
        body = without(without(out, "del"), "summary")
        body = re.sub(r'<span class="mark[^>]*>\w+</span>', "", body)
        self.assertEqual(words(body.replace("</pre>", "\n")), words("\n".join(new).replace("<b>", "&lt;b&gt;")))

    def test_equal_text_has_no_hunk(self):
        self.assertEqual(code_diff("a\nb", "a\nb", "")[1], 0)


if __name__ == "__main__":
    unittest.main()
