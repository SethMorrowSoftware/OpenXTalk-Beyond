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

"""tools/ci/socket_window_check.py: what passes and what fails, how it runs a
test, and that the Windows builds run it; and that the engine's code has the
message of its own for each socket that it is for.

  python3 -m unittest discover -s tools/ci/tests
"""

import contextlib
import io
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

CI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CI)

import socket_window_check as check  # noqa: E402

REPO = os.path.dirname(os.path.dirname(CI))
COMPILES = 'ok - script compiles\n'
# What the standalone engine of 0.2.10 wrote with windows, and what it writes since
OLD = COMPILES + '''\
# round 1: socketError 127.0.0.1:33349|one1 Error 10053 on socket
not ok - none of the new sockets is told of an end
not ok - all 20 of them are open
'''
NEW = COMPILES + '''\
ok - none of the new sockets is told of an end
ok - all 20 of them are open
'''
SKIPPED = COMPILES + 'ok # SKIP Linux only\n'


class ResultTest(unittest.TestCase):

    def test_each_result(self):
        self.assertEqual(check.result_of(0, NEW), ('PASS', ''))
        self.assertEqual(check.result_of(0, SKIPPED), ('SKIP', ''))
        for status, text, why in ((0, OLD, 'not ok - none of the new sockets is told of an end; '
                                           'not ok - all 20 of them are open'),
                                  (0, COMPILES, 'it tested nothing'),
                                  (0, '', 'it tested nothing'),
                                  (3, NEW, 'the engine exited with status 3'),
                                  (None, NEW, 'the engine ran out of time')):
            with self.subTest(why):
                self.assertEqual(check.result_of(status, text), ('FAIL', why))


class RunTest(unittest.TestCase):

    def run_it(self, write):
        """(exit status, what was printed, the log, [(command, folder, environment)])"""
        ran = []

        def run_process(command, folder, env, timeout):
            ran.append((command, folder, env))
            return 0, write(command[-1]), ''

        with tempfile.TemporaryDirectory() as work:
            log = os.path.join(work, 'log.txt')
            with mock.patch.object(check, 'run_process', run_process), \
                    mock.patch.dict(os.environ, {'GITHUB_ACTIONS': ''}), \
                    contextlib.redirect_stdout(io.StringIO()) as printed:
                status = check.main(['--engine', 'engine.exe', '--log', log])
            with open(log, encoding='utf-8') as f:
                return status, printed.getvalue(), f.read(), ran

    def test_all_of_them_run_with_windows(self):
        status, printed, log, ran = self.run_it(lambda test: NEW)
        self.assertEqual(status, 0)
        self.assertEqual(len(ran), len(check.tests()))
        for command, folder, env in ran:
            self.assertEqual(command[:3], [os.path.abspath('engine.exe'), '_testrunner.livecodescript', 'invoke'])
            self.assertNotIn('-ui', command)
            self.assertTrue(os.path.isfile(os.path.join(folder, command[1])))
            self.assertTrue(os.path.isfile(command[3]))
            self.assertEqual(env['OXT_TEST_NO_INTERNET'], '1')
        self.assertEqual(printed.count('PASS '), len(ran))
        self.assertEqual(log.count('PASS '), len(ran))

    def test_one_that_fails(self):
        status, printed, log, _ = self.run_it(lambda test: OLD if test.startswith('TestOpenInPlace') else NEW)
        self.assertEqual(status, 1)
        self.assertEqual(printed.count('FAIL '), 1)
        self.assertIn('INFO # round 1: socketError', log)

    def test_one_that_is_skipped(self):
        status, printed, _, _ = self.run_it(lambda test: SKIPPED if 'Idle' in test else NEW)
        self.assertEqual(status, 0)
        self.assertIn('SKIP core/network/datagram: TestDatagramClosedListenerLeavesTheEngineIdle\n', printed)

    def test_a_file_that_is_skipped(self):
        status, printed, _, _ = self.run_it(lambda test: SKIPPED if 'InPlace' in test else NEW)
        self.assertEqual(status, 1)
        self.assertIn('FAIL core/network/socket-reopen: no test passed\n', printed)


class AgreementTest(unittest.TestCase):

    def read(self, *path):
        with open(os.path.join(REPO, *path), encoding='utf-8') as f:
            return f.read()

    def test_every_file_has_tests(self):
        files = [name.split(':')[0] for _, _, name in check.tests()]
        self.assertEqual(sorted(set(files)), sorted(check.FILES))

    def test_the_windows_builds_run_it(self):
        workflow = self.read('.github', 'workflows', 'build-windows.yml')
        for folder in ('win-x86_64-bin', 'win-x86-bin'):
            self.assertRegex(workflow, r'python tools/ci/socket_window_check\.py '
                                       r'--engine %s/standalone-community\.exe ' % folder)

    def test_no_message_of_a_socket_is_that_of_all(self):
        code = self.read('engine', 'src', 'opensslsocket.cpp')
        for call in re.findall(r'(?:WSAAsyncSelect|PostMessageA)\([^;]*;', code):
            self.assertNotIn('WM_USER', call)
            self.assertIn('windowmessage()', call)


if __name__ == '__main__':
    unittest.main()
