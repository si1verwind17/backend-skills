"""Tests for skills/building-backend-services/check_docs.py. Run: python3 -m unittest discover -s tools/tests"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "check_docs", ROOT / "skills" / "building-backend-services" / "check_docs.py")
check_docs = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check_docs)


class StatusLine(unittest.TestCase):
    def ok(self, line):
        return bool(check_docs.STATUS_RE.match(line))

    def test_a_date_alone(self):
        self.assertTrue(self.ok("Status: DRAFT · 2026-03-11"))
        self.assertTrue(self.ok("Status: REVIEWED · 2026-03-11"))
        self.assertTrue(self.ok("Status: APPROVED · 2026-03-11 · approved by Dana Reyes"))

    def test_an_approval_may_carry_its_time(self):
        self.assertTrue(self.ok("Status: APPROVED · 2026-03-11 16:40 · approved by Dana Reyes"))

    def test_nothing_else_follows_the_date(self):
        for line in ("Status: APPROVED · 2026-03-11 again · approved by Dana Reyes",
                     "Status: APPROVED · 2026-03-11 4pm · approved by Dana Reyes",
                     "Status: APPROVED · 2026-03-11 25:00 · approved by Dana Reyes",
                     "Status: APPROVED · 2026-03-11 16:40",
                     "Status: DRAFT · 2026-03-11 16:40"):
            self.assertFalse(self.ok(line), line)


if __name__ == "__main__":
    unittest.main()
