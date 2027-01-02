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

"""tools/ci/dialog_front_check.py: how it judges what it saw, and that the
workflow runs it (LittleNemo, forum p28100: under labwc, a dialog went behind
another window when that was clicked).

  python3 -m unittest discover -s tools/ci/tests
"""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.dirname(HERE))

import dialog_front_check as dfc  # noqa: E402

LOST, GOT = 'HEARD suspendStack dialog', 'HEARD resumeStack other'
# What a run saw where the dialog comes back to the front, and where not
FRONT = {'stack': (True, False, []), 'back': (True, False, []), 'file': (True, False, []),
         'after': (False, False, [GOT])}
AS_BEFORE = {'stack': (False, False, [LOST]), 'back': (False, False, []), 'file': (False, False, []),
             'after': (False, False, [GOT])}


def but(what, key, value):
    """The same, with one thing changed."""
    return dict(list(what.items()) + [(key, value)])


def failed(comes_back, what):
    return [text for ok, text, _ in dfc.judge('x', comes_back, what) if not ok]


class JudgeTest(unittest.TestCase):
    def test_as_expected_passes(self):
        self.assertEqual(failed(True, FRONT), [])
        self.assertEqual(failed(False, AS_BEFORE), [])

    def test_0_2_10_fails_under_labwc_only(self):
        self.assertEqual(len(failed(True, AS_BEFORE)), 4)

    def test_asking_elsewhere_fails(self):
        # Other window managers keep the dialog in front themselves
        self.assertEqual(len(failed(False, FRONT)), 4)
        for step in ('stack', 'back', 'file'):
            self.assertEqual(len(failed(False, but(AS_BEFORE, step, (True, False, AS_BEFORE[step][2])))), 1, step)

    def test_asking_again_and_again_fails(self):
        for step in ('stack', 'back', 'file'):
            self.assertEqual(len(failed(True, but(FRONT, step, (True, True, [])))), 1, step)

    def test_scripts_hear_nothing(self):
        self.assertEqual(len(failed(True, but(FRONT, 'stack', (True, False, [LOST])))), 1)
        self.assertEqual(len(failed(True, but(FRONT, 'back', (True, False, [GOT])))), 1)

    def test_the_keyboard_is_not_held_back_with_no_dialog_open(self):
        for comes_back, what in ((True, FRONT), (False, AS_BEFORE)):
            self.assertEqual(len(failed(comes_back, but(what, 'after', (False, False, [])))), 1)
            self.assertEqual(len(failed(comes_back, but(what, 'after', (True, True, [GOT])))), 1)

    def test_missing_dialog_or_error_fails(self):
        what = dict(FRONT)
        del what['file']
        self.assertEqual(len(failed(True, what)), 2)
        self.assertIn('ran to its end', failed(True, but(FRONT, 'error', 'ERROR x'))[0])
        self.assertEqual(len(failed(True, {})), 6)


class FilesTest(unittest.TestCase):
    def read(self, *path):
        with open(os.path.join(ROOT, *path), encoding='utf-8') as f:
            return f.read()

    def test_the_engine_knows_the_name(self):
        engine = self.read('engine', 'src', 'lnxmisc.cpp')
        self.assertIn('strcmp(MCLinuxWindowManagerName(), "wlroots wm") == 0', engine)
        for name, comes_back in dfc.WINDOW_MANAGERS:
            self.assertEqual(name == 'wlroots wm', comes_back, name)

    def test_workflow_runs_the_check(self):
        self.assertIn('tools/ci/dialog_front_check.py --engine', self.read('.github', 'workflows', 'build-linux.yml'))


if __name__ == '__main__':
    unittest.main()
