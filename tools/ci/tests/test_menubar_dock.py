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

"""The IDE's menu bar and the Mac's Dock, read as text
(ide/Toolset/palettes/menubar/revmenubar.livecodescript).

mbWindowDecorations put the docked menu bar at the left of the screen,
so with the Dock on the left it sat under the Dock, where LiveCode's own
bar keeps clear of it (forum, bwmilby, 0.2.8-experimental.2; dp.2 on an
Intel Mac too). It now takes its left from revMenubarClearOfDock, on a Mac
only, framed or docked, after every other place has been chosen and before
the left is set. What revMenubarClearOfDock answers is checked by the
engine, in tests/lcs/menubar/dock.livecodescript; this checks that it is
called where it must be.

The same for a panel or a taskbar at the top of a Linux or Windows screen: the
docked bar was put at the top of the screen, under the Raspberry Pi's taskbar
(forum, LittleNemo, 0.2.10-experimental.4). revMenubarDockPlace and
revMenubarTopWithTitleBar are checked by the engine in
tests/lcs/menubar/dock-panel.livecodescript.

  python3 -m unittest discover -s tools/ci/tests
"""

import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..', '..')
MENUBAR = os.path.join(ROOT, 'ide', 'Toolset', 'palettes', 'menubar', 'revmenubar.livecodescript')


def read(path):
    with open(path, encoding='utf-8-sig') as f:
        return f.read()


def handler(text, name):
    m = re.search(r'^(?:private )?(?:function|on|command) %s\b.*?^end %s\s*$' % (name, name), text, re.M | re.S)
    if not m:
        raise AssertionError('no handler %s' % name)
    return m.group(0)


class MenubarDockTest(unittest.TestCase):

    def setUp(self):
        self.text = read(MENUBAR)
        self.place = handler(self.text, 'mbWindowDecorations')

    def test_left_is_cleared_of_the_dock_before_it_is_set(self):
        call = self.place.find('revMenubarClearOfDock(tOldLeft')
        self.assertNotEqual(call, -1, 'mbWindowDecorations does not call revMenubarClearOfDock')
        set_left = self.place.find('set the left of this stack to tOldLeft')
        self.assertNotEqual(set_left, -1)
        self.assertLess(call, set_left)
        # after both the framed and the docked places are chosen
        self.assertGreater(call, self.place.find('--end allowances for macOS'))

    def test_only_on_a_mac(self):
        before = self.place[:self.place.find('revMenubarClearOfDock(tOldLeft')]
        last_if = before.rfind('\n   if ')
        self.assertIn('the platform contains "mac"', before[last_if:])

    def test_with_the_working_screenrect_of_the_bars_screen(self):
        call = self.place[self.place.find('revMenubarClearOfDock(tOldLeft'):]
        call = call[:call.find(' into tOldLeft')]
        self.assertIn('the working screenRects', call)
        self.assertIn('the screen of this stack', call)

    def test_the_handler_and_its_constant(self):
        self.assertEqual(len(re.findall(r'^function revMenubarClearOfDock pLeft, pWidth, pWorkingRect$',
                                        self.text, re.M)), 1)
        const = self.text.find('constant kMenubarDockStripMax')
        self.assertNotEqual(const, -1)
        # (declared before the handler that reads it)
        self.assertLess(const, self.text.find('function revMenubarClearOfDock'))


class MenubarPanelTest(unittest.TestCase):

    def setUp(self):
        self.text = read(MENUBAR)
        self.place = handler(self.text, 'mbWindowDecorations')

    def test_the_docked_bar_is_placed_by_the_working_area_of_its_screen(self):
        area = self.place.find('put line (the screen of this stack) of the working screenRects into tDockArea')
        top = self.place.find('put revMenubarDockPlace(tOldTop, item 2 of tDockArea, tWasWindow) into tOldTop')
        left = self.place.find('put revMenubarDockPlace(tOldLeft, item 1 of tDockArea, tWasWindow) into tOldLeft')
        for at in (area, top, left):
            self.assertNotEqual(at, -1)
        self.assertLess(area, min(top, left))
        # before the places are set
        self.assertLess(max(top, left), self.place.find('--start allowances for macOS'))

    def test_a_mac_and_the_web_ide_dock_as_before(self):
        start = self.place.find('if not (the platform contains "mac" or revEnvironmentIsWeb()) then')
        self.assertNotEqual(start, -1)
        self.assertLess(start, self.place.find('revMenubarDockPlace('))
        others = self.place[self.place.find('\n      else\n', start):]
        others = others[:others.find('\n      end if\n')]
        self.assertIn('if tOldTop < "60" then put "0" into tOldTop', others)
        self.assertIn('if tOldLeft < "60" then put "0" into tOldLeft', others)

    def test_the_tools_palette_goes_below_a_bar_docked_below_a_panel(self):
        # after it got the place back that it had below the docked bar, and
        # only when a panel is what the bar was docked below
        back = self.place.find('revIDEGiveToolsTheirPlaceBack')
        keep = self.place.find('revIDEKeepToolsBelowMenubar tOldRect, true')
        self.assertNotEqual(back, -1)
        self.assertLess(back, keep)
        self.assertIn('if tPanelBottom > 0 and the top of this stack is tPanelBottom then',
                      self.place[back:keep])
        self.assertIn('revMenubarRectBeforePanel(tOldRect, the rect of this stack, tWasWindow)',
                      self.place[back:keep])
        # (a local that is set only in the branch of the docked bar)
        self.assertLess(self.place.find('put 0 into tPanelBottom'),
                        self.place.find('if tOldTop is item 2 of tDockArea then put tOldTop into tPanelBottom'))

    def test_a_bar_in_a_window_has_its_title_bar_on_the_screen(self):
        keep = handler(self.text, 'mbKeepToolsBelow')
        self.assertIn('mbTitleBarOnScreen', keep)
        # the bar first, as the Tools palette goes below where it ends up
        self.assertLess(keep.find('mbTitleBarOnScreen'), keep.find('revIDEKeepToolsBelowMenubar'))
        title = handler(self.text, 'mbTitleBarOnScreen')
        guard = title.find('if not (the platform contains "linux") or revEnvironmentIsWeb() then exit')
        self.assertNotEqual(guard, -1)
        self.assertLess(guard, title.find('set the top of this stack'))
        self.assertIn('the working screenRects', title)


if __name__ == '__main__':
    unittest.main()
