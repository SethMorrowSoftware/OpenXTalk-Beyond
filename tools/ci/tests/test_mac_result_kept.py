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

"""What a function gives its caller on a Mac whose screen is updated in
between.

A window update on macOS 11 and later runs the run loop for a moment
(MCMacPlatformWindow::DoUpdate, engine/src/mac-window.mm), and a message
that comes in there runs its handler at once. Every handler starts by
emptying the result, which is also where a function's value waits for its
caller. Since 0.2.4 an update a script asked for can come after a later
statement (MCRedrawIsScreenUpdateDue, engine/src/redraw.cpp), so also right
after a return: the IDE tour stopped once on "invalid_type: general",
because the IDE's list of its metadata types had come back empty while its
menu bar was being restored (#821's run on Apple silicon).

So an update on a Mac keeps the result, and what kind of result it is, as
the debugger does for what it runs (MCB_message, engine/src/debug.cpp). The
IDE tour's step result-kept (tools/ci/ui-tour.livecodescript) minimizes and
restores a window on a real Mac while it calls a function and a command.
This test reads the source, so that every platform's checks hold the rule
and the step.

  python3 -m unittest discover -s tools/ci/tests
"""

import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding='utf-8') as f:
        return f.read()


def between(text, start, end):
    at = text.index(start)
    return text[at:text.index(end, at)]


class AnUpdateKeepsTheResult(unittest.TestCase):

    def setUp(self):
        self.source = read('engine', 'src', 'redraw.cpp')

    def test_every_update_of_a_mac_does(self):
        update = between(self.source, '\nvoid MCRedrawDoUpdateScreen(void)\n', '\n}\n')
        kept = update.index('MCRedrawKeepResult t_keep_result;')
        # on the Mac alone, where an update lets messages in
        self.assertEqual(update[:kept].rstrip().splitlines()[-1], '#if defined(_MAC_DESKTOP)')
        # before the first window is updated, for the whole of the update
        self.assertLess(kept, update.index('MCStacknode *tptr'))
        self.assertLess(kept, update.index('sptr->openrect('))
        self.assertLess(kept, update.index('sptr -> applyupdates()'))
        # and the function has no other way to the windows
        self.assertEqual(self.source.count('applyupdates()'), 1)

    def test_what_is_kept_comes_back(self):
        keep = between(self.source, 'class MCRedrawKeepResult', '\n};')
        self.assertIn(': m_result(MCresult), m_result_mode(MCresultmode)', keep)
        start, end = keep.split('~MCRedrawKeepResult(void)')
        # a result of its own for what runs in the update, and the one
        # result still there when there is no memory for it
        self.assertRegex(start, r'if \(!MCVariable::createwithname\(kMCEmptyName, MCresult\)\)\s*MCresult = m_result;')
        self.assertRegex(end, r'if \(MCresult != m_result\)\s*\{\s*delete MCresult;\s*MCresult = m_result;\s*\}'
                              r'\s*MCresultmode = m_result_mode;')

    def test_a_statement_is_what_an_update_can_follow(self):
        # the reason for it: the update comes after the return, and the
        # caller reads the value only then
        handler = between(read('engine', 'src', 'handler.cpp'), '\nExec_stat MCHandler::exec(', '\n}\n')
        self.assertLess(handler.index('tspr->exec_ctxt(ctxt);'), handler.index('MCActionsRunAfterStatement();'))
        call = between(read('engine', 'src', 'keywords.cpp'), '\nvoid MCFuncref::eval_ctxt(', '\n}\n')
        self.assertLess(call.index('function.exec(ctxt'), call.index('MCresult'))


class TheTourTriesIt(unittest.TestCase):

    def setUp(self):
        self.tour = read('tools', 'ci', 'ui-tour.livecodescript')
        self.step = between(self.tour, '\non tour_result_kept\n', '\nend tour_result_kept\n')

    def test_where_it_runs(self):
        steps = re.search(r'^constant kSteps = "([^"]+)"', self.tour, re.M).group(1).split(',')
        self.assertEqual(steps.index('result-kept'), steps.index('minimize-restore') + 1)
        # the newest macOS too, in its own job
        only = re.search(r'--appearance light --timeout 900 --only (\S+)',
                         read('.github', 'workflows', 'build-macos.yml')).group(1).split(',')
        self.assertIn('result-kept', only)
        for step in only:
            self.assertIn(step, steps)

    def test_it_waits_for_nothing_between_the_calls(self):
        # a wait lets the message in as well, and there is no value to lose
        loop = between(self.step, 'repeat while gTourKeptRan is empty', 'end repeat')
        self.assertNotRegex(loop, r'(?i)\bwait\b|tourWait|tourRecord|tourShot')
        # what changes on the screen before each call
        self.assertEqual(loop.count('set the text of field "Count" of stack kKeptScreen to'), 2)
        self.assertIn('if tourKeptValue(tBytes) is not "kept" then add 1 to tValues', loop)
        self.assertRegex(loop, r'tourKeptCommand tBytes\s*if the result is not "kept" then add 1 to tResults')

    def test_the_updates_come_in_the_returns(self):
        # one statement each, its return, which works for longer than an
        # update is put off after a quick one
        for kind, name in (('function', 'tourKeptValue'), ('command', 'tourKeptCommand')):
            body = between(self.tour, '\n%s %s pBytes\n' % (kind, name), '\nend %s\n' % name).strip().splitlines()[1:]
            self.assertEqual([line.strip() for line in body],
                             ['return char 1 to 4 of ("kept" & md5Digest(pBytes))'], name)
        due = float(re.search(r'MCMax\(2 \* \(t_finished - t_started\), 1\.0 / (\d+)\)',
                              read('engine', 'src', 'redraw.cpp')).group(1))
        works = int(re.search(r'if the milliseconds - tStarted >= (\d+) then exit repeat',
                              between(self.tour, '\nfunction tourKeptBytes\n', '\nend tourKeptBytes\n')).group(1))
        self.assertGreater(works, 1000 / due)

    def test_a_lost_value_fails(self):
        self.assertIn('repeat for each item tIconic in "true,false"', self.step)
        self.assertIn('set the iconic of stack kKeptWindow to tIconic', self.step)
        self.assertIn('if tValues > 0 then', self.step)
        self.assertIn('if tResults > 0 then', self.step)
        self.assertIn('if tFails is not empty then throw', self.step)
        # both windows go, whatever happened
        after = self.step.split('end try', 1)[1]
        self.assertIn('if there is a stack kKeptWindow then delete stack kKeptWindow', after)
        self.assertIn('if there is a stack kKeptScreen then delete stack kKeptScreen', after)


if __name__ == '__main__':
    unittest.main()
