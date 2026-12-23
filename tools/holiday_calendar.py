#!/usr/bin/env python3
"""Report exactly which days each holiday dressing is active, for any year.

    python3 tools/holiday_calendar.py           # current year
    python3 tools/holiday_calendar.py 2026 2027

Three of the holidays fall on computed weekdays (Memorial = last Monday in
May, Labor = first Monday in September, Thanksgiving = fourth Thursday in
November), so "when does it run" is not something to work out on paper. This
lifts the real `update_holiday()` out of src/c/main.c by brace matching —
never retyped — compiles it with the host gcc, and walks every day of the year
through it, probing the small hours, midday and late evening so the after-dark
holidays show up too.

The answer it prints is what the watch will actually do, not what the calendar
comment claims.
"""
import calendar
import datetime
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src", "c", "main.c")

FUNCS = ["first_weekday_of_month", "last_weekday_of_month", "update_holiday"]
NAMES = ["none", "Valentine's", "Memorial Day", "Fourth of July", "Labor Day",
         "Halloween", "Thanksgiving", "Christmas", "New Year", "Pride"]


def extract(src, name):
    m = re.search(r"^static [^\n]*\b%s\s*\(" % re.escape(name), src, re.M)
    if not m:
        raise SystemExit("could not find %s() in main.c" % name)
    i = src.index("{", m.start())
    depth, j = 0, i
    while j < len(src):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[m.start():j + 1]
        j += 1
    raise SystemExit("unbalanced braces in %s()" % name)


HARNESS = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>
#include <stdint.h>
#include <time.h>

static time_t g_now;
#define time(p) (g_now)

__ENUM__
static bool s_show_holidays = true;
static Holiday s_holiday = HOL_NONE;
static bool s_fireworks = false;

__FUNCS__

#undef time

int main(int argc, char **argv) {
    int year = atoi(argv[1]);
    /* Probe the small hours, midday and late evening: the after-dark
       holidays are invisible at noon, and New Year's tail runs into Jan 1. */
    int probes[3] = {120, 720, 1350};
    for (int yday = 0; yday < 366; yday++) {
        struct tm t; memset(&t, 0, sizeof t);
        t.tm_year = year - 1900; t.tm_mon = 0; t.tm_mday = 1 + yday;
        t.tm_hour = 12; t.tm_isdst = -1;
        time_t ts = mktime(&t);
        struct tm *lt = localtime(&ts);
        if (!lt || lt->tm_year != year - 1900) continue;
        g_now = ts;
        for (int p = 0; p < 3; p++) {
            update_holiday(probes[p], 420, 1200);
            printf("%d %d %d %d %d %d\n", lt->tm_mon + 1, lt->tm_mday,
                   lt->tm_wday, probes[p], (int)s_holiday, s_fireworks ? 1 : 0);
        }
    }
    return 0;
}
"""


def build():
    src = open(SRC).read()
    enum = re.search(r"typedef enum \{[^}]*\} Holiday;", src)
    if not enum:
        raise SystemExit("could not find the Holiday enum")
    code = (HARNESS.replace("__ENUM__", enum.group(0))
                   .replace("__FUNCS__", "\n\n".join(extract(src, f) for f in FUNCS)))
    td = tempfile.mkdtemp()
    c, b = os.path.join(td, "h.c"), os.path.join(td, "h")
    open(c, "w").write(code)
    r = subprocess.run(["gcc", "-std=c11", "-D_GNU_SOURCE", "-O1", c, "-o", b],
                       capture_output=True, text=True)
    if r.returncode:
        print(r.stderr)
        raise SystemExit(1)
    return b


def report(binary, year):
    out = subprocess.run([binary, str(year)], capture_output=True, text=True).stdout
    days = {}
    for line in out.strip().splitlines():
        mon, day, wday, probe, hol, fw = (int(v) for v in line.split())
        rec = days.setdefault((mon, day), {"wday": wday, "hits": {}})
        if hol:
            rec["hits"].setdefault(hol, []).append((probe, fw))

    # Runs are joined by ordinal date, not by (month, day). Comparing
    # day - 1 breaks at every month boundary, which made Labor Day 2025 —
    # Aug 30 through Sep 1 — report as two separate runs of 2 and 1 days.
    runs = []
    for (mon, day) in sorted(days):
        rec = days[(mon, day)]
        ordinal = datetime.date(year, mon, day).toordinal()
        for hol, probes in rec["hits"].items():
            if runs and runs[-1][0] == hol and runs[-1][6] == ordinal - 1:
                runs[-1][2] = (mon, day)
                runs[-1][4] |= any(f for _, f in probes)
                runs[-1][5] |= (len(probes) < 3)
                runs[-1][6] = ordinal
            else:
                runs.append([hol, (mon, day), (mon, day), rec["wday"],
                             any(f for _, f in probes), len(probes) < 3,
                             ordinal])

    print("\n%d" % year)
    print("  %-15s %-24s %s" % ("holiday", "active", "notes"))
    print("  " + "-" * 62)
    for hol, start, end, wd, fw, partial, _ord in runs:
        s = datetime.date(year, *start)
        e = datetime.date(year, *end)
        n = (e - s).days + 1
        span = ("%s" % s.strftime("%a %b %d") if n == 1
                else "%s - %s" % (s.strftime("%a %b %d"), e.strftime("%a %b %d")))
        notes = []
        if partial:
            notes.append("part of the day only")
        if fw:
            notes.append("fireworks")
        print("  %-15s %-24s %-2d day%s  %s"
              % (NAMES[hol], span, n, " " if n == 1 else "s",
                 ", ".join(notes)))


def main():
    years = [int(a) for a in sys.argv[1:]] or [datetime.date.today().year]
    b = build()
    for y in years:
        report(b, y)


if __name__ == "__main__":
    main()
