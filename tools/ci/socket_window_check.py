#!/usr/bin/env python3

# Copyright (C) 2026 OXT-Beyond contributors.
#
# This file is part of OXT-Beyond.
#
# OXT-Beyond is free software; you can redistribute it and/or modify it under
# the terms of the GNU General Public License v3 as published by the Free
# Software Foundation.
#
# OXT-Beyond is distributed in the hope that it will be useful, but WITHOUT ANY
# WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
# FOR A PARTICULAR PURPOSE.  See the GNU General Public License for more
# details.
#
# You should have received a copy of the GNU General Public License
# along with OXT-Beyond.  If not see <http://www.gnu.org/licenses/>.

"""Run the script tests of sockets with an engine that has windows.

  python tools/ci/socket_window_check.py --engine FILE [--log FILE]
      [--timeout SECONDS]

The script tests of tests/lcs run without a user interface (-ui,
tools/ci/run_engine_tests.py). On Windows an engine that has windows hears of
its sockets in another way than one without: Windows posts a message to a
window of the engine when something can be done with a socket. Up to 0.2.10 the
messages that were still there when a socket was closed were taken for the
socket that was opened after it, which ended at once
(tests/lcs/core/network/socket-reopen.livecodescript). So the tests of FILES
run here once more, each by an engine of its own, without -ui.

Needs a screen (on Linux a DISPLAY). Exit status 0 when every test passed, 1
otherwise; under GitHub Actions a failure is an annotation and the results go
into the job summary.
"""

import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from run_engine_tests import (NO_INTERNET, SuiteError, analyse_tap, describe_status, lc_path,  # noqa: E402
                              lcs_tests, log, outcome_of, run_process)

TESTS = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'tests')
RUNNER = '_testrunner.livecodescript'
# In tests/lcs. Both ends of their sockets are in the engine.
FILES = ('core/network/datagram', 'core/network/socket-reopen', 'core/network/socket-timeout')


def tests():
    """[(path, handler, name)] of FILES"""
    pattern = '^lcs: (%s): ' % '|'.join(re.escape(x) for x in FILES)
    return lcs_tests(os.path.join(TESTS, 'lcs'), pattern)


def result_of(status, text):
    """(PASS, FAIL or SKIP, why) for a test that ended with status and wrote text"""
    counts, failures = analyse_tap(text)
    if status != 0:
        return 'FAIL', 'the engine ' + describe_status(status)
    if failures:
        return 'FAIL', '; '.join(failures)
    if outcome_of(counts, text) == 'skip':
        return 'SKIP', ''
    # (one is the runner's own, "script compiles")
    if counts['pass'] < 2:
        return 'FAIL', 'it tested nothing'
    return 'PASS', ''


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--engine', required=True, help='the standalone engine to run')
    ap.add_argument('--log', help='write the results to this file too')
    ap.add_argument('--timeout', type=int, default=60, help='seconds a test may take')
    args = ap.parse_args(argv)
    engine = os.path.abspath(args.engine)
    env = dict(os.environ)
    env[NO_INTERNET] = '1'

    lines, problems, passed = [], [], set()
    log('Engine %s' % engine)
    for path, handler, name in tests():
        try:
            status, out, err = run_process([engine, RUNNER, 'invoke', lc_path(path), handler], TESTS, env,
                                           args.timeout)
            result, why = result_of(status, out)
        except SuiteError as e:
            out, err, result, why = '', '', 'FAIL', str(e)
        lines.append('%s %s%s' % (result, name, ': ' + why if why else ''))
        log(lines[-1])
        if result == 'PASS':
            passed.add(name.split(':')[0])
        elif result == 'FAIL':
            problems.append('%s: %s' % (name, why))
            for text in (out, err):
                lines += ['INFO ' + x for x in text.splitlines() if x.strip()]
    for name in FILES:
        if name not in passed:
            problems.append('%s: no test passed' % name)
            lines.append('FAIL ' + problems[-1])
            log(lines[-1])

    if args.log:
        with open(args.log, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')
    if os.environ.get('GITHUB_ACTIONS') == 'true':
        for p in problems:
            print('::error title=Socket window check::%s' % p.replace('\n', ' '))
        summary = os.environ.get('GITHUB_STEP_SUMMARY')
        if summary:
            with open(summary, 'a', encoding='utf-8') as f:
                f.write('### Socket window check\n\n```\n%s\n```\n' % '\n'.join(lines))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
