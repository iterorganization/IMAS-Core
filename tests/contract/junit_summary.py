#!/usr/bin/env python3
"""Summarise CTest JUnit reports for a GitHub Actions job.

Usage: junit_summary.py REPORT.xml [REPORT.xml ...]

Appends counts and the output of each failed test to $GITHUB_STEP_SUMMARY
(stdout when unset) and prints one ::error annotation per failed test, at most
ten (GitHub shows no more per step). Failed tests do not change the exit code:
the ctest step has already failed the job, this only reports. A missing report
is noted, not an error.
"""
import html
import os
import sys
import xml.etree.ElementTree as ET

MAX_ANNOTATIONS = 10  # GitHub keeps at most 10 error annotations per step
MAX_DETAILED = 30     # failures shown with their output, the rest by name
MAX_EXCERPT = 4000    # characters of output per failure (summary cap: 1 MiB)
MARKERS = ("ERROR: AddressSanitizer", "ERROR: LeakSanitizer", "runtime error:", ": Failure")


def excerpt(out):
    """Output from the first sanitizer report or GoogleTest failure, else its tail."""
    starts = [i for i in (out.find(m) for m in MARKERS) if i >= 0]
    if starts:
        start = out.rfind("\n", 0, min(starts)) + 1
        text = out[start:]
        return text[:MAX_EXCERPT] + ("\n[...]" if len(text) > MAX_EXCERPT else "")
    return out[-MAX_EXCERPT:]


def command_escape(s, prop=False):
    """Escape a ::error workflow command message, or a property value if prop."""
    pairs = [("%", "%25"), ("\r", "%0D"), ("\n", "%0A")]
    for a, b in pairs + ([(":", "%3A"), (",", "%2C")] if prop else []):
        s = s.replace(a, b)
    return s


def verdict(case):
    """CTest's verdict on a testcase. A test that could not start (missing
    executable, failed fixture setup) is "notrun" like a skip, but CTest counts
    it failed: only a SKIP_* property match is a skip."""
    status = case.get("status")
    if status == "notrun" and not any(s.get("message", "").startswith("SKIP_")
                                      for s in case.iter("skipped")):
        return "fail"
    return status


def summarise(path, lines, failed):
    title = os.path.basename(path)
    if not os.path.exists(path):
        lines.append(f"### {title}\n\nNo report: the step that writes it did not run or failed early.\n")
        return
    try:
        suite = ET.parse(path).getroot()
    except ET.ParseError as e:
        lines.append(f"### {title}\n\nUnreadable report: {html.escape(str(e))}\n")
        return
    cases = [(c, verdict(c)) for c in suite.iter("testcase")]
    count = {s: sum(v == s for _, v in cases) for s in ("run", "fail", "notrun", "disabled")}
    lines.append(f"### {title}\n")
    lines.append("| Listed | Passed | Failed | Skipped | Disabled |\n|---|---|---|---|---|")
    lines.append(f"| {len(cases)} | {count['run']} | {count['fail']} | {count['notrun']} | {count['disabled']} |\n")
    for case, v in cases:
        if v == "fail":
            # CTest's reason: Failed, Timeout, SEGFAULT, Fixture dependency failed...
            reason = next((e.get("message", "") for e in case if e.tag in ("failure", "skipped")), "")
            failed.append((title, case.get("name"), reason, case.findtext("system-out") or ""))


def main(paths):
    lines, failed = [], []
    for path in paths:
        summarise(path, lines, failed)
    if failed:
        lines.append(f"#### {len(failed)} failed test(s)\n")
    # Past the limit, the last annotation counts the rest instead.
    annotated = len(failed) if len(failed) <= MAX_ANNOTATIONS else MAX_ANNOTATIONS - 1
    for i, (title, name, reason, out) in enumerate(failed):
        if i < MAX_DETAILED:
            lines.append(f"<details><summary>{html.escape(name)} ({html.escape(title)}): "
                         f"{html.escape(reason)}</summary>\n\n"
                         f"<pre>{html.escape(excerpt(out))}</pre>\n</details>\n")
        else:
            lines.append(f"- {html.escape(name)} ({html.escape(title)})")
        if i < annotated:
            print(f"::error title={command_escape('Test failed: ' + name, prop=True)}::"
                  f"{command_escape(name + ' failed (' + title + '), see the job summary')}")
    if annotated < len(failed):
        print(f"::error::{len(failed) - annotated} more failed test(s), see the job summary")
    text = "\n".join(lines) + "\n"
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as out:
            out.write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
