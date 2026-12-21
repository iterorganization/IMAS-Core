#!/usr/bin/env python3
"""Unit test of junit_summary.py on hand-made CTest JUnit reports.

Run: python3 tests/contract/test_junit_summary.py
"""
import contextlib
import io
import os
import tempfile
import unittest
from unittest import mock

import junit_summary

# One testcase per kind CTest writes, in its own layout (checked with CMake 3.28
# and 4.2): passed, failed, skipped, could not start (two ways), disabled.
CASES = """
<testcase name="pass" status="run"><system-out>ok</system-out></testcase>
<testcase name="fail" status="fail"><failure message="Failed"/>
  <system-out>noise
x.cpp:1: Failure</system-out></testcase>
<testcase name="skip" status="notrun"><skipped message="SKIP_REGULAR_EXPRESSION_MATCHED"/></testcase>
<testcase name="missing" status="notrun"><skipped message="Unable to find executable"/></testcase>
<testcase name="needs" status="notrun"><skipped message="Fixture dependency failed"/></testcase>
<testcase name="off" status="disabled"><system-out>Disabled</system-out></testcase>
"""


class JunitSummaryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name

    def report(self, cases):
        path = os.path.join(self.dir, "junit.xml")
        with open(path, "w", encoding="utf-8") as f:
            f.write(f'<?xml version="1.0"?><testsuite>{cases}</testsuite>')
        return path

    def summarise(self, *paths):
        """Run the script on paths; return its annotations and its summary."""
        summary = os.path.join(self.dir, "summary.md")
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": summary}), \
                contextlib.redirect_stdout(out):
            self.assertEqual(junit_summary.main(list(paths)), 0)
        with open(summary, encoding="utf-8") as f:
            return out.getvalue().splitlines(), f.read()

    def test_counts_follow_ctest_verdicts(self):
        notes, summary = self.summarise(self.report(CASES))
        # Listed, passed, failed, skipped, disabled: like ctest, a test that
        # could not start is a failure, not a skip.
        self.assertIn("| 6 | 1 | 3 | 1 | 1 |", summary)
        self.assertEqual(notes, [f"::error title=Test failed%3A {n}::{n} failed (junit.xml), see the job summary"
                                 for n in ("fail", "missing", "needs")])
        self.assertIn("<summary>needs (junit.xml): Fixture dependency failed</summary>", summary)
        self.assertIn("<pre>x.cpp:1: Failure</pre>", summary)

    def test_annotations_stop_at_ten(self):
        notes, _ = self.summarise(self.report(
            "".join(f'<testcase name="t{i}" status="fail"/>' for i in range(12))))
        self.assertEqual(len(notes), 10)
        self.assertEqual(notes[-1], "::error::3 more failed test(s), see the job summary")

    def test_output_is_html_escaped(self):
        _, summary = self.summarise(self.report(
            '<testcase name="a&lt;b" status="fail"><system-out>runtime error: &lt;/pre&gt;</system-out></testcase>'))
        self.assertIn("<summary>a&lt;b (junit.xml): </summary>", summary)
        self.assertIn("<pre>runtime error: &lt;/pre&gt;</pre>", summary)

    def test_missing_report_is_noted(self):
        notes, summary = self.summarise(os.path.join(self.dir, "absent.xml"))
        self.assertEqual(notes, [])
        self.assertIn("No report", summary)


if __name__ == "__main__":
    unittest.main()
