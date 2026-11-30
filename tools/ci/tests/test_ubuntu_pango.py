"""Tests of tools/ci/ubuntu_pango.py's download: the snapshot first, then
the archive, and nothing taken that does not match its SHA-256.

  python3 -m unittest discover -s tools/ci/tests
"""

import hashlib
import io
import os
import sys
import tempfile
import unittest
import urllib.error
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ubuntu_pango  # noqa: E402

DIGEST = hashlib.sha256(b'deb').hexdigest()


class Fetch(unittest.TestCase):
    def fetch(self, answers):
        asked = []

        def urlopen(url, timeout):
            asked.append(url)
            answer = answers[len(asked) - 1]
            if answer is None:
                raise urllib.error.HTTPError(url, 503, 'Service Unavailable', None, None)
            return io.BytesIO(answer)

        with tempfile.TemporaryDirectory() as work, mock.patch('urllib.request.urlopen', urlopen):
            with open(ubuntu_pango.fetch('p/x.deb', DIGEST, work), 'rb') as f:
                self.assertEqual(f.read(), b'deb')
        return asked

    def test_the_snapshot_alone_when_it_answers(self):
        self.assertEqual(self.fetch([b'deb']), [ubuntu_pango.SNAPSHOT + 'p/x.deb'])

    def test_the_archive_when_the_snapshot_does_not_answer(self):
        self.assertEqual(self.fetch([None, b'deb'])[1], ubuntu_pango.ARCHIVE + 'p/x.deb')

    def test_the_archive_is_held_to_the_sha256(self):
        with self.assertRaisesRegex(RuntimeError, '503.*SHA-256'):
            self.fetch([None, b'other'])

    def test_neither_answers(self):
        with self.assertRaises(RuntimeError):
            self.fetch([None, None])


if __name__ == '__main__':
    unittest.main()
