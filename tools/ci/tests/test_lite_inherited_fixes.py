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

"""Behaviour that OpenXTalk Lite's IDE changed from LiveCode Community's and
that is LiveCode Community's again (an audit of the Lite imports, December
2026):

- File > Save As offers a 7.0 stack the 7.0 format first (Lite 1.02 offered
  the OpenXTalk 8.0 type first, so Save As upgraded it);
- outside macOS, Save As keeps a .livecode or .oxtscript extension and gives
  a script only stack .livecodescript (revIDESaveAsFilePath; Lite made
  "x.livecode.oxtstack" and "x.oxtstackscript");
- Text > Color > Use Owner's Color leaves an object's background colour
  alone (Lite emptied it);
- the IDE leaves the raisePalettes and the raiseWindows as the engine and
  the stacks set them, unless Preferences > Compatibility was used (Lite
  1.10 set the raisePalettes false on every switch away from the IDE, and
  opening that card set the raiseWindows true).

The IDE tests ide/tests/core/idelibrary/saveasfilepath and
styletextownercolor run the first three on an engine; this reads the
sources, so that every platform's checks hold them.

  python3 -m unittest discover -s tools/ci/tests
"""

import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
IDELIB = os.path.join('ide', 'Toolset', 'libraries', 'revidelibrary.8.livecodescript')
FRONT = os.path.join('ide', 'Toolset', 'libraries', 'revfrontscriptlibrary.livecodescript')
COMPAT = os.path.join('stack-scripts', 'ide', 'Toolset', 'palettes', 'revpreferencesgui.rev.bst', 'scripts',
                      'stack_revPreferencesGUI_card_id_1015.livecodescript')
PATCH = os.path.join('tools', 'oxt', 'ide-stack-patches', 'revpreferencesgui-raise-palettes-default.txt')


def read(path):
    with open(os.path.join(REPO, path), encoding='utf-8-sig') as f:
        return f.read()


def handler(text, kind, name):
    m = re.search(r'(?ms)^%s %s\b.*?^end %s\b' % (kind, re.escape(name), re.escape(name)), text)
    if not m:
        raise AssertionError('no %s %s' % (kind, name))
    return m.group(0)


def code(text):
    """The lines of a script without their comments."""
    return '\n'.join(line.split('--')[0].rstrip() for line in text.split('\n'))


class SaveAs(unittest.TestCase):
    def setUp(self):
        self.lib = read(IDELIB)
        self.save_as = code(handler(self.lib, 'on', 'revIDEActionSaveStackAs'))

    def test_each_format_is_offered_its_own_type_first(self):
        for version, filt in (('8.0', 'tStack80Filter'), ('7.0', 'tStack70Filter'), ('5.5', 'tStack55Filter'),
                              ('2.7', 'tStack27Filter'), ('2.4', 'tStack24Filter')):
            m = re.search(r'case tStackFileType is %s\n\s*ask file .*? with type (\w+)' % re.escape(version),
                          self.save_as)
            self.assertTrue(m, version)
            self.assertEqual(m.group(1), filt, version)

    def test_the_path_comes_from_the_helper(self):
        self.assertIn('put revIDESaveAsFilePath(it, the scriptOnly of stack tShortName, the platform) into tFilePath',
                      self.save_as)
        self.assertNotIn('put ".oxtstack" after it', self.save_as)

    def test_the_helper(self):
        helper = code(handler(self.lib, 'function', 'revIDESaveAsFilePath'))
        m = re.search(r'repeat for each item tExtension in "([^"]*)"', helper)
        self.assertEqual(sorted(m.group(1).split(',')),
                         sorted(['.oxtstack', '.livecode', '.rev', '.livecodescript', '.oxtscript']))
        self.assertIn('if pScriptOnly then return pPath & ".livecodescript"', helper)
        self.assertIn('return pPath & ".oxtstack"', helper)
        self.assertIn('pPlatform is "MacOS" then return pPath', helper)


class UseOwnersColor(unittest.TestCase):
    def test_only_the_yellow_hilite_of_text_is_taken_off(self):
        style = code(handler(read(IDELIB), 'on', 'ideStyleText'))
        branch = style[style.index('if pValue is "Use Owner\'s Color" then'):]
        branch = branch[:branch.index('else if pValue is "Pen Color"')]
        self.assertIn('set the textColor of tTarget to empty', branch)
        # the backColor is emptied only inside the guard
        guard = branch.index('if pIsField and pSelectedChunk is not empty and')
        self.assertIn('the backColor of tTarget is kIDEYellowHilite then', branch)
        self.assertGreater(branch.index('set the backColor of tTarget to empty'), guard)
        self.assertEqual(branch.count('set the backColor of tTarget to empty'), 1)
        self.assertIn('set the backColor of tTarget to kIDEYellowHilite', style)
        self.assertIn('constant kIDEYellowHilite = "255,255,170"', read(IDELIB))


def model(body, prop, pref):
    """What a handler sets prop to for the preference value pref (None for
    not set): a tiny model of its if/else if/else on the preference."""
    m = re.search(r'if the (\w+) of stack "revPreferences" is true then\n\s*set the %s to true\n'
                  r'(\s*else if the \1 of stack "revPreferences" is false then\n\s*set the %s to false\n'
                  r'|\s*else\n\s*set the %s to false\n)' % (prop, prop, prop), body)
    if not m:
        raise AssertionError('no preference test for the %s' % prop)
    if pref == 'true':
        return 'true'
    if m.group(2).strip().startswith('else if'):
        return 'false' if pref == 'false' else None
    return 'false'


class WindowLayers(unittest.TestCase):
    def setUp(self):
        front = read(FRONT)
        self.suspend = code(handler(front, 'on', 'suspendStack'))
        self.resume = code(handler(front, 'on', 'resumeStack'))

    def test_the_front_script_leaves_them_alone_unless_the_preference_was_set(self):
        for body, prop in ((self.suspend, 'raisePalettes'), (self.resume, 'raiseWindows')):
            self.assertIsNone(model(body, prop, None), prop)
            self.assertIsNone(model(body, prop, ''), prop)
            self.assertEqual(model(body, prop, 'true'), 'true', prop)
            self.assertEqual(model(body, prop, 'false'), 'false', prop)

    def test_the_compatibility_card_only_shows_them(self):
        card = code(handler(read(COMPAT), 'on', 'opencard'))
        self.assertNotIn('set the raisePalettes', card)
        self.assertNotIn('set the raiseWindows', card)
        self.assertIn('set the hilite of btn "tPalWD" of this card to '
                      '(the CRaisePalettes of stack "revPreferences" is not false)', card)
        self.assertIn('set the hilite of btn "tRaiseWD" of this card to '
                      '(the CRaiseWindows of stack "revPreferences" is true)', card)

    def test_the_patch_is_kept(self):
        patch = read(PATCH)
        self.assertIn('file: Toolset/palettes/revpreferencesgui.rev', patch)
        self.assertIn('object: card "Compatibility"', patch)


if __name__ == '__main__':
    unittest.main()
