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

"""tools/ci/fuzz_import.py, the fuzzer of file import, and
.github/workflows/fuzz.yml, which runs it every night: the seed files it
finds, its changes to them, the cases it writes, how it tells a crash and a
hang from a case that ends, and a whole run on a stand-in engine (a small
script that crashes, hangs or ends as a case asks), with what it keeps and
its exit status.

  python3 -m unittest discover -s tools/ci/tests
"""

import contextlib
import io
import os
import random
import shutil
import stat
import struct
import sys
import tempfile
import unittest

import yaml

CI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(CI))
sys.path.insert(0, CI)

import fuzz_import  # noqa: E402

WORKFLOW = os.path.join(ROOT, '.github', 'workflows', 'fuzz.yml')

POSIX = os.name == 'posix'

# A stand-in for the standalone engine, called as the fuzzer calls it
# (-ui LOADER KIND PATH): it crashes, hangs or ends as the case's file says
FAKE_ENGINE = '''#!/bin/sh
case "$(head -c 5 "$4")" in
  CRASH) echo "standalone-community exiting on signal 11"; exit 255 ;;
  ABORT) kill -SEGV $$ ;;
  SLEEP) sleep 30 ;;
  LIMIT) echo "limit $(ulimit -v)"; exit 0 ;;
esac
echo "result"
exit 0
'''


class Seeds(unittest.TestCase):
    def test_every_kind_has_seed_files_from_the_repository(self):
        found = fuzz_import.seeds(ROOT)
        names = {kind: [name for name, _ in found[kind]] for kind in fuzz_import.KINDS}
        self.assertIn(fuzz_import.FORK_STACK, names['stack'])
        self.assertIn(fuzz_import.ADDCOLOR_STACK, names['stack'])
        self.assertTrue(any(n.startswith('damaged/') for n in names['stack']), names['stack'])
        self.assertTrue(names['fork'])
        self.assertTrue(all(n.endswith(fuzz_import.FORK_ENDINGS) for n in names['fork']))
        for rel in fuzz_import.IMAGE_FILES:
            self.assertIn(rel, names['image'])
            self.assertTrue(os.path.isfile(os.path.join(ROOT, rel)), rel)
        self.assertIn('made/indexed.bmp', names['image'])

    def test_a_folder_beside_the_stacks_is_not_a_seed(self):
        work = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, work)
        folder = os.path.join(work, fuzz_import.HYPERCARD)
        os.makedirs(os.path.join(folder, 'games', 'Inside.stack'))
        with open(os.path.join(folder, 'One.stack'), 'wb') as f:
            f.write(b'stack')
        with open(os.path.join(folder, 'README.md'), 'w') as f:
            f.write('not a stack')
        found = fuzz_import.seeds(work)
        self.assertEqual(found['stack'], [('One.stack', b'stack')])

    def test_the_made_bitmaps_say_their_own_sizes(self):
        for name, data in fuzz_import.made_images():
            if not name.endswith('.bmp'):
                continue
            size, offset = struct.unpack('<I4xI', data[2:14])
            header, width, height, planes, bits, compression, image_size = struct.unpack('<IiiHHII', data[14:38])
            self.assertEqual(data[:2], b'BM', name)
            self.assertEqual(size, len(data), name)
            self.assertEqual(offset + image_size, len(data), name)
            self.assertEqual((header, planes), (40, 1), name)
            colours = struct.unpack('<I', data[46:50])[0]
            self.assertEqual(offset, 54 + 4 * colours, name)


class Mutate(unittest.TestCase):
    def test_a_run_seed_makes_the_same_cases_again(self):
        data = bytes(range(256)) * 4
        first = [fuzz_import.mutate(random.Random('s:1'), data) for _ in range(3)]
        again = [fuzz_import.mutate(random.Random('s:1'), data) for _ in range(3)]
        self.assertEqual(first, again)

    def test_it_changes_the_file_and_leaves_the_seed_alone(self):
        data = bytes(range(256)) * 4
        rng = random.Random('changes')
        changed = sum(fuzz_import.mutate(rng, data) != data for _ in range(50))
        self.assertGreater(changed, 40)
        self.assertEqual(data, bytes(range(256)) * 4)

    def test_an_empty_file_stays_empty(self):
        self.assertEqual(fuzz_import.mutate(random.Random(1), b''), b'')


class WriteCase(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder)
        self.stacks = {fuzz_import.FORK_STACK: b'cards', fuzz_import.ADDCOLOR_STACK: b'buttons'}

    def read(self, name):
        with open(os.path.join(self.folder, name), 'rb') as f:
            return f.read()

    def test_a_stack_keeps_its_ending(self):
        path = fuzz_import.write_case(self.folder, 'stack', 'forks/Test.hqx', b'data', self.stacks)
        self.assertEqual(os.path.basename(path), 'case.hqx')
        self.assertEqual(self.read('case.hqx'), b'data')

    def test_a_fork_goes_beside_its_stack_and_the_other_kind_goes(self):
        path = fuzz_import.write_case(self.folder, 'fork', 'forks/Names.rsrc', b'fork', self.stacks)
        self.assertEqual(os.path.basename(path), 'case.stack')
        self.assertEqual(self.read('case.stack'), b'cards')
        self.assertEqual(self.read('case.stack.rsrc'), b'fork')
        fuzz_import.write_case(self.folder, 'fork', 'forks/AddColor.appledouble', b'double', self.stacks)
        self.assertEqual(self.read('case.stack'), b'buttons')
        self.assertEqual(self.read('._case.stack'), b'double')
        self.assertFalse(os.path.exists(os.path.join(self.folder, 'case.stack.rsrc')))


def fake_engine(folder):
    path = os.path.join(folder, 'standalone-community')
    with open(path, 'w') as f:
        f.write(FAKE_ENGINE)
    os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
    return path


@unittest.skipUnless(POSIX, 'the fuzzer runs the Linux engine')
class RunCase(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder)
        self.engine = fake_engine(self.folder)

    def run_with(self, content, timeout=10):
        path = os.path.join(self.folder, 'case.picture')
        with open(path, 'wb') as f:
            f.write(content)
        return fuzz_import.run_case(self.engine, 'loader', 'image', path, timeout, dict(os.environ), self.folder)

    def test_an_engine_that_ends_is_ok(self):
        self.assertEqual(self.run_with(b'fine')[:2], ('ok', 0))

    def test_the_engine_saying_it_ends_on_a_signal_is_a_crash(self):
        result, status, out = self.run_with(b'CRASH')
        self.assertEqual((result, status), ('crash', 255))
        self.assertIn('exiting on signal 11', out)

    def test_an_engine_killed_by_a_signal_is_a_crash(self):
        result, status, _ = self.run_with(b'ABORT')
        self.assertEqual(result, 'crash')
        self.assertLess(status, 0)

    def test_an_engine_past_its_time_is_a_hang(self):
        self.assertEqual(self.run_with(b'SLEEP', timeout=0.5)[:2], ('hang', None))

    def test_an_engine_gets_the_address_space_it_is_given(self):
        path = os.path.join(self.folder, 'case.picture')
        with open(path, 'wb') as f:
            f.write(b'LIMIT')
        result, status, out = fuzz_import.run_case(self.engine, 'loader', 'image', path, 10, dict(os.environ),
                                                   self.folder, 1.5)
        self.assertEqual((result, status), ('ok', 0))
        self.assertIn('limit %d' % (1536 * 1024), out)
        # (and, with none, the shell is not there at all)
        self.assertEqual(fuzz_import.engine_command('e', 'l', 'image', 'p'), ['e', '-ui', 'l', 'image', 'p'])

    def test_a_crash_through_the_limiting_shell_is_still_a_crash(self):
        path = os.path.join(self.folder, 'case.picture')
        with open(path, 'wb') as f:
            f.write(b'ABORT')
        result, status, _ = fuzz_import.run_case(self.engine, 'loader', 'image', path, 10, dict(os.environ),
                                                 self.folder, 2)
        self.assertEqual(result, 'crash')
        self.assertLess(status, 0)


@unittest.skipUnless(POSIX, 'the fuzzer runs the Linux engine')
class Run(unittest.TestCase):
    """Whole runs on the stand-in engine, from a repository of two seeds."""

    def setUp(self):
        self.work = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.work)
        self.bin = os.path.join(self.work, 'bin')
        os.makedirs(self.bin)
        fake_engine(self.bin)
        self.repo = os.path.join(self.work, 'repo')
        self.out = os.path.join(self.work, 'out')

    def picture(self, content):
        path = os.path.join(self.repo, fuzz_import.IMAGE_FILES[0])
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(content)

    def run_fuzzer(self, *extra):
        args = ['--bin', self.bin, '--repo', self.repo, '--out', self.out, '--kinds', 'image', '--jobs', '2',
                '--cases', '6', '--minutes', '5', '--seed', 'test', '--timeout', '5'] + list(extra)
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            status = fuzz_import.main(args)
        return status, stdout.getvalue(), stderr.getvalue()

    def test_a_crash_is_kept_and_fails_the_run(self):
        # The seed's first bytes survive most changes: a large file, changed
        # in a few places only, mostly after them
        self.picture(b'CRASH' + b'.' * 20000)
        status, out, _ = self.run_fuzzer()
        self.assertEqual(status, 1, out)
        self.assertIn('run seed test, 2 workers', out)
        self.assertRegex(out, r'FOUND crash-image-w\d-\d+: crash from ')
        kept = sorted(os.listdir(self.out))
        reports = [n for n in kept if n.endswith('.txt')]
        self.assertTrue(reports)
        for report in reports:
            with open(os.path.join(self.out, report)) as f:
                text = f.read()
            self.assertIn('kind: image\n', text)
            self.assertIn('run seed: test, worker ', text)
            self.assertIn('(exit status 255); run again: the same', text)
            self.assertIn(report[:-4] + '.png', kept)

    def test_a_run_with_nothing_found_passes(self):
        self.picture(b'fine' + b'.' * 100)
        status, out, _ = self.run_fuzzer()
        self.assertEqual(status, 0, out)
        self.assertIn('image     12 cases, 0 crashes, 0 hangs, 0 slow', out)
        self.assertEqual(os.listdir(self.out), [])

    def test_no_engine_or_no_seeds_cannot_run(self):
        # (the pictures made byte by byte are image seeds in any checkout)
        os.remove(os.path.join(self.bin, 'standalone-community'))
        status, _, err = self.run_fuzzer('--kinds', 'stack')
        self.assertEqual(status, 2)
        self.assertIn('no standalone engine at', err)
        self.assertIn('no seed files for stack cases', err)


class Workflow(unittest.TestCase):
    def setUp(self):
        with open(WORKFLOW) as f:
            self.text = f.read()
        self.workflow = yaml.safe_load(self.text)
        # PyYAML reads the key "on" as True
        self.on = self.workflow.get('on', self.workflow.get(True))

    def test_it_runs_every_night_by_hand_and_on_a_change_to_the_fuzzer(self):
        self.assertTrue(self.on['schedule'][0]['cron'])
        self.assertIn('workflow_dispatch', self.on)
        self.assertEqual(sorted(self.on['pull_request']['paths']),
                         ['.github/workflows/fuzz.yml', 'tools/ci/fuzz_import.py',
                          'tools/ci/fuzz_import_loader.livecodescript'])

    def test_it_fuzzes_the_engine_of_a_linux_build(self):
        steps = self.workflow['jobs']['fuzz']['steps']
        download = [s for s in steps if s.get('uses', '').startswith('actions/download-artifact')][0]
        self.assertEqual(download['with']['name'], 'OXT-Beyond-linux-x86_64-bin')
        fuzz = [s for s in steps if s.get('name') == 'Fuzz'][0]
        self.assertIn('tools/ci/fuzz_import.py', fuzz['run'])
        self.assertIn('--bin linux-x86_64-bin', fuzz['run'])
        self.assertEqual(self.workflow['permissions'], {'contents': 'read'})
        self.assertEqual(self.workflow['jobs']['fuzz']['permissions'], {'actions': 'read'})


if __name__ == '__main__':
    unittest.main()
