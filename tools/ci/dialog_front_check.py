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

"""Check on Linux that a dialog comes back to the front under labwc when another
window is clicked.

  python tools/ci/dialog_front_check.py --engine FILE [--log FILE]

labwc, the window manager of Raspberry Pi OS, keeps a modal dialog in front of
the window it belongs to, and of no other: a click on the Script Editor put that
in front of an answer dialog. The click did nothing there, and nothing else
could be used until the dialog, which could not be seen, was answered
(LittleNemo, forum p28100). There the engine asks for the dialog to come
back to the front with the keyboard (engine/src/lnxmisc.cpp,
MCLinuxDialogTakeKeyboard and MCLinuxDialogKeepKeyboard), and no script hears
of it: not the dialog that it lost the keyboard (the text typed in its field so
far would be selected), and not the other stack that it got it.

--engine is a development engine: an installed OXT-Beyond's, not one in a
build's folder, which starts the repository's IDE whatever it is asked. It runs
tools/ci/dialog-front-check.livecodescript as its home stack on an Xvfb screen
of its own, once for each name in WINDOW_MANAGERS. This script stands in for
the window manager: it gives the screen that name, and moves the keyboard from
the dialog to another stack, as a click there does. Under any other name nothing
may be asked for, and scripts hear what they always did.

Needs Xvfb and libX11. Exit status 0 when every check passed, 1 otherwise.
Only the Python 3 standard library is used.
"""

import argparse
import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from dialog_owner_check import Dialogs  # noqa: E402
from palette_above_check import log, wait_for  # noqa: E402

SCRIPT = os.path.join(HERE, 'dialog-front-check.livecodescript')

# Each name, and whether the dialog has to come back to the front by itself.
# Every Wayland desktop made with wlroots (labwc is one) has the first
WINDOW_MANAGERS = (
    ('wlroots wm', True),
    ('KWin', False),
)
DIALOGS = {'stack': 'a stack as a dialog', 'file': 'the file dialog'}


def run(engine, wm_name):
    """{dialog: (was it asked for when another stack got the keyboard, was it
    asked for when it got the keyboard itself, what scripts heard meanwhile)},
    'back': the same when the keyboard came to the other stack from another
    program, 'after': the same for that other stack once no dialog is open (no dialog to
    ask for, so the first two are whether anything was asked for), and 'error'
    when the script did not run to its end."""
    work = tempfile.mkdtemp(prefix='oxt-dialog-front-')
    display = next(':%d' % n for n in range(91, 140) if not os.path.exists('/tmp/.X%d-lock' % n))
    shutil.copyfile(SCRIPT, os.path.join(work, 'Startup.rev'))
    env = dict(os.environ, DISPLAY=display, OXT_DFC_DIR=work, REV_TOOLS_PATH=work)
    env.pop('WAYLAND_DISPLAY', None)
    log_file = os.path.join(work, 'log.txt')
    xvfb = subprocess.Popen(['Xvfb', display, '-screen', '0', '1280x1024x24', '-nolisten', 'tcp'],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    screen = child = None
    seen = {}

    def lines():
        try:
            with open(log_file, encoding='utf-8', errors='replace') as f:
                return [line for line in f.read().split('\n')[:-1] if line]
        except OSError:
            return []

    def window_of(name):
        found = [line.split() for line in lines() if line.startswith('WINDOW %s ' % name)]
        return int(found[0][2]) if found else 0

    def heard():
        return [line for line in lines() if line.startswith('HEARD ')]

    def step():
        """Let the script go on."""
        with open(os.path.join(work, 'seen'), 'w'):
            pass

    def asked_for(window):
        return [asked.window for asked in screen.messages()
                if asked.message_type == screen.active and asked.window == window]

    def look(dialog, other, start=None):
        screen.focus(start or dialog)
        time.sleep(0.5)
        screen.messages()
        before = len(heard())
        screen.focus(other)
        time.sleep(0.5)
        comes_back = bool(asked_for(dialog))
        said = heard()[before:]
        # the window manager does what it was asked for
        screen.focus(dialog)
        time.sleep(0.5)
        again = bool(asked_for(dialog))
        return comes_back, again, said + (heard()[before + len(said):] if comes_back else [])

    try:
        wait_for(lambda: os.path.exists('/tmp/.X11-unix/X' + display[1:]))
        time.sleep(0.5)
        screen = Dialogs(display)
        screen.start_wm(wm_name)
        child = subprocess.Popen([engine], cwd=work, env=env,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def has(name):
            return window_of(name) or any(line.startswith('ERROR') for line in lines())

        wait_for(lambda: has('other'), 60)
        owner, other = window_of('owner'), window_of('other')
        # each has had the keyboard: a stack only hears that it gets it back
        for window in (other, owner):
            if window:
                screen.focus(window)
                time.sleep(0.3)
        step()
        wait_for(lambda: has('dialog'))
        dialog = window_of('dialog')
        if not dialog:
            seen['error'] = (lines() or ['the engine wrote nothing'])[-1]
            return seen
        time.sleep(0.5)
        seen['stack'] = look(dialog, other)

        # from another program to the other stack
        elsewhere = screen.x.XCreateSimpleWindow(screen.d, screen.root, 900, 700, 100, 100, 0, 0, 0)
        screen.x.XMapWindow.argtypes = screen.x.XCloseDisplay.argtypes + [ctypes.c_ulong]
        screen.x.XMapWindow(screen.d, elsewhere)
        seen['back'] = look(dialog, other, elsewhere)
        step()
        wait_for(lambda: 'CLOSED dialog' in lines())

        # the desktop's file dialog is none of the script's windows
        found = []
        wait_for(lambda: found.extend(w for w in screen.windows() if screen.owner(w) == owner and w != dialog) or
                 found, 15)
        if not found:
            seen['error'] = 'no file dialog came'
            return seen
        time.sleep(1)
        seen['file'] = look(found[0], other)
        screen.close_window(found[0])
        wait_for(lambda: 'CLOSED file' in lines())

        # with no dialog open the other stack gets the keyboard as it always did
        screen.focus(owner)
        time.sleep(0.5)
        screen.messages()
        before = len(heard())
        screen.focus(other)
        time.sleep(0.5)
        asked = any(a.message_type == screen.active for a in screen.messages())
        seen['after'] = (asked, asked, heard()[before:])
        step()
        wait_for(lambda: lines()[-1].startswith(('DONE', 'ERROR')))
        if 'DONE' not in lines():
            seen['error'] = lines()[-1]
        return seen
    finally:
        if child is not None:
            try:
                child.wait(5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        if screen is not None:
            screen.close()
        xvfb.terminate()
        try:
            xvfb.wait(10)
        except subprocess.TimeoutExpired:
            xvfb.kill()
        shutil.rmtree(work, ignore_errors=True)


def judge(wm_name, comes_back, seen):
    """(ok, what, detail) for each check of one run."""
    results = []
    if 'error' in seen:
        results.append((False, '%s: the script ran to its end' % wm_name, seen['error']))

    def check(ok, what, got):
        results.append((bool(got) and ok(got), '%s: %s' % (wm_name, what),
                        'it was not seen' if not got else
                        'asked for: %s, asked for with the keyboard in it: %s, scripts heard: %s' %
                        (got[0], got[1], ', '.join(got[2]) or 'nothing')))

    for kind, dialog in DIALOGS.items():
        if comes_back:
            check(lambda got: got[0] is True and not got[1],
                  '%s is asked for, once, when another stack is clicked' % dialog, seen.get(kind))
            check(lambda got: not got[2],
                  'no script hears that %s was without the keyboard' % dialog, seen.get(kind))
        else:
            check(lambda got: not got[0] and not got[1],
                  '%s is not asked for when another stack is clicked' % dialog, seen.get(kind))
    if comes_back:
        check(lambda got: got[0] is True and not got[1] and 'HEARD resumeStack other' not in got[2],
              'a stack as a dialog is asked for when another stack is clicked after another program', seen.get('back'))
    else:
        check(lambda got: not got[0] and not got[1],
              'a stack as a dialog is not asked for after another program either', seen.get('back'))
        check(lambda got: got[2] == ['HEARD suspendStack dialog'],
              "the dialog's script hears that the keyboard has gone", seen.get('stack'))
    check(lambda got: not got[0] and 'HEARD resumeStack other' in got[2],
          'with no dialog open the other stack gets the keyboard', seen.get('after'))
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--engine', required=True, help='the development engine to run')
    ap.add_argument('--log', help='write the results to this file too')
    args = ap.parse_args(argv)

    if not sys.platform.startswith('linux'):
        log('The dialog front check is for Linux only')
        return 0
    if shutil.which('Xvfb') is None:
        log('Missing: Xvfb')
        return 1

    engine = os.path.abspath(args.engine)
    results = []
    for wm_name, comes_back in WINDOW_MANAGERS:
        results += judge(wm_name, comes_back, run(engine, wm_name))
    out = ['%s %s%s' % ('PASS' if ok else 'FAIL', what, '' if ok else ': ' + detail)
           for ok, what, detail in results]
    for line in out:
        log(line)
        if line.startswith('FAIL') and os.environ.get('GITHUB_ACTIONS'):
            log('::error::dialog front check: %s' % line[5:])
    if args.log:
        os.makedirs(os.path.dirname(os.path.abspath(args.log)), exist_ok=True)
        with open(args.log, 'w', encoding='utf-8') as f:
            f.write('\n'.join(out) + '\n')
    return 0 if all(ok for ok, _, _ in results) else 1


if __name__ == '__main__':
    sys.exit(main())
