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

"""tools/ci/tls_errors_check.py: what passes and what fails, from the lines
that the engine logs; that its servers do what they are named after, with
Python's own client; and that the script, the table of what is expected and the
workflows agree.

  python3 -m unittest discover -s tools/ci/tests
"""

import os
import re
import shutil
import socket
import ssl
import stat
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

CI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CI)

import tls_errors_check  # noqa: E402

REPO = os.path.dirname(os.path.dirname(CI))

# What the standalone engine of 0.2.10 (linux-x86_64) logged
OLD_ENGINE = '''\
ANOTHER-IS-REFUSED/OTHER GOT ERROR -Error with certificate at depth: 0;   issuer   = /CN=localhost;   subject  = /CN=localhost;   err 18:self-signed certificate; ENDED error
ANOTHER-IS-REFUSED/FIRST GOT ONE. ERROR error:0A000086:SSL routines::certificate verify failed ENDED error
ANOTHER-HANGS-UP/OTHER GOT ONE. ERROR error:0A000126:SSL routines::unexpected eof while reading ENDED error
ANOTHER-HANGS-UP/FIRST GOT ONE. ERROR error:0A000197:SSL routines::shutdown while in init ENDED error
ANOTHER-SPEAKS-NO-TLS/OTHER GOT ERROR error:0A00010B:SSL routines::wrong version number ENDED error
ANOTHER-SPEAKS-NO-TLS/FIRST GOT ONE.TWO. ERROR ENDED
A-KEY-IS-REFUSED/FIRST GOT ONE.TWO. ERROR ENDED
AFTER-ONE-WITHOUT-VERIFICATION/FIRST GOT ONE. ERROR ENDED
AFTER-ONE-WITHOUT-VERIFICATION/OTHER GOT ERROR -Error with certificate at depth: 0;   issuer   = /CN=localhost;   subject  = /CN=localhost;   err 18:self-signed certificate; ENDED error
COMMANDS-THAT-WAIT/FIRST GOT ONE.TWO. ERROR ENDED
A-READ-AT-ONCE/FIRST GOT ONE. ERROR ENDED
CERTIFICATES-NO-SUCH-FILE/FIRST GOT ERROR Error loading CA file and/or directory /tmp/oxt/trusted/none.pem ENDED error
QUIT'''.split('\n')
# What was logged since
NEW_LINES = '''\
ANOTHER-IS-REFUSED/FIRST GOT ONE.TWO. ERROR ENDED
ANOTHER-HANGS-UP/FIRST GOT ONE.TWO. ERROR ENDED
AFTER-ONE-WITHOUT-VERIFICATION/OTHER GOT ERROR error:0A00010B:SSL routines::wrong version number ENDED error'''.split('\n')


def name_of(line):
    return line.split(' ')[0]


NEW_ENGINE = [next((new for new in NEW_LINES if name_of(new) == name_of(line)), line) for line in OLD_ENGINE]


def failed(result):
    return [name for name, ok, _ in tls_errors_check.evaluate(result) if not ok]


class EvaluateTest(unittest.TestCase):

    def test_this_engine_passes(self):
        self.assertEqual(failed(NEW_ENGINE), [])

    def test_the_released_one_fails_where_the_table_says_so(self):
        self.assertEqual(failed(OLD_ENGINE), [x.name for x in tls_errors_check.EXPECTED if x.old])

    def test_the_table_has_what_the_released_one_said(self):
        for expected in tls_errors_check.EXPECTED:
            if expected.old:
                line = next(x for x in OLD_ENGINE if name_of(x) == expected.name)
                self.assertIn(expected.old, line)

    def test_each_line_is_needed(self):
        for line in NEW_ENGINE:
            with self.subTest(line):
                self.assertEqual(len(failed([x for x in NEW_ENGINE if x != line])), 1)

    def test_an_error_of_the_script(self):
        self.assertEqual(failed(NEW_ENGINE + ['SCRIPT-ERROR 219,1,1']), ['the script ran without an error'])

    def test_an_error_that_should_not_be_there(self):
        line = 'ANOTHER-HANGS-UP/FIRST GOT ONE.TWO. ERROR'
        result = [x.replace(line, line + ' something') for x in NEW_ENGINE]
        self.assertEqual(failed(result), ['ANOTHER-HANGS-UP/FIRST'])


class ServersTest(unittest.TestCase):
    """Python's own client with each of the servers"""

    def setUp(self):
        if not shutil.which('openssl'):
            self.skipTest('no openssl command')
        self.work = tempfile.mkdtemp(prefix='oxt-tlserrors-test-')
        self.addCleanup(shutil.rmtree, self.work, True)
        self.certificates = tls_errors_check.Certificates(self.work)

    def connect(self, name, trust=True):
        _, certificate, after = next(x for x in tls_errors_check.SERVERS if x[0] == name)
        server = tls_errors_check.Server(name, certificate and self.certificates.make(certificate),
                                         self.certificates.key, after)
        self.addCleanup(server.close)
        self.server = server
        ctx = ssl.create_default_context(cafile=self.certificates.path('ca.pem'))
        # (Python 3.13 asks for more of a certificate than the engine does)
        ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT
        if not trust:
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
        raw = socket.create_connection(('127.0.0.1', server.port), timeout=10)
        self.addCleanup(raw.close)
        client = ctx.wrap_socket(raw, server_hostname='localhost', suppress_ragged_eofs=False)
        self.addCleanup(client.close)
        return client

    def test_the_good_one_sends_a_record_in_parts(self):
        for name in ('good', 'slow'):
            with self.subTest(name):
                client = self.connect(name)
                self.assertEqual(client.recv(100), b'ONE\r\n')
                client.settimeout(0.3)
                client.sendall(b'GO ON\r\n')
                with self.assertRaises(TimeoutError if sys.version_info >= (3, 10) else socket.timeout):
                    client.recv(10000)
                client.settimeout(10)
                client.sendall(b'THE REST\r\n')
                self.assertEqual(client.recv(10000), b'TWO' + b'-' * 4000 + b'\r\n')

    def test_the_client_says_it_all_at_once(self):
        client = self.connect('good')
        for words in (b'GO ON\r\n', b'THE REST\r\n'):
            client.sendall(words)
        self.assertEqual(client.recv(100), b'ONE\r\n')
        self.assertEqual(client.recv(10000), b'TWO' + b'-' * 4000 + b'\r\n')

    def test_the_stranger_is_refused(self):
        with self.assertRaises(ssl.SSLCertVerificationError):
            self.connect('stranger')

    def test_one_hangs_up_without_a_farewell(self):
        client = self.connect('hangs-up')
        self.assertEqual(client.recv(100), b'ONE\r\n')
        with self.assertRaises(ssl.SSLEOFError):
            client.recv(100)

    def test_a_connection_ends_with_the_clients_goodbye(self):
        """It read nothing over and over instead, until the check was over"""
        for words in (b'', b'GO ON\r\n'):
            with self.subTest(words):
                client = self.connect('good')
                self.assertEqual(client.recv(100), b'ONE\r\n')
                client.sendall(words)
                client.settimeout(0.2)
                try:
                    client.unwrap()  # says it, and waits for the server's
                except OSError:
                    pass
                self.server.talks[0].join(10)
                self.assertFalse(self.server.talks[0].is_alive())
                self.assertEqual(self.server.events, ['good: EOFError'])

    def test_one_speaks_no_tls(self):
        with self.assertRaises(ssl.SSLError):
            self.connect('speaks-no-tls')


@unittest.skipIf(sys.platform == 'win32', 'the stand-in for the engine is a script')
class WaitTest(unittest.TestCase):

    # It says goodbye to nobody, like an engine that quits
    ENGINE = '''#!%s
import os, socket, ssl
ctx = ssl.create_default_context()
ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
port = int(os.environ['OXT_TLSERRORS_PORTS'].split(',')[1])
ctx.wrap_socket(socket.create_connection(('127.0.0.1', port), 10)).recv(100)
os._exit(0)
'''

    def test_the_servers_are_done_before_the_check_is(self):
        """Python can crash when it ends while a thread is still in OpenSSL"""
        if not shutil.which('openssl'):
            self.skipTest('no openssl command')
        work = tempfile.mkdtemp(prefix='oxt-tlserrors-test-')
        self.addCleanup(shutil.rmtree, work, True)
        engine = os.path.join(work, 'engine')
        with open(engine, 'w', encoding='utf-8') as f:
            f.write(self.ENGINE % sys.executable)
        os.chmod(engine, stat.S_IRWXU)
        with open(os.path.join(work, 'revsecurity.so'), 'wb'):
            pass
        done = []

        def slow_to_end(talk):
            talk.send(b'ONE\r\n')
            time.sleep(0.7)
            done.append(threading.current_thread())

        def evaluate(*args):
            return [('the servers are done', len(done) == 1 and not done[0].is_alive(), repr(done))]

        with mock.patch.object(tls_errors_check, 'SERVERS', (('good', tls_errors_check.HOST, slow_to_end),)), \
                mock.patch.object(tls_errors_check, 'evaluate', evaluate), \
                mock.patch.object(tls_errors_check, 'log'), \
                mock.patch.dict(os.environ, GITHUB_ACTIONS=''):
            self.assertEqual(tls_errors_check.main(['--engine', engine]), 0)


class AgreementTest(unittest.TestCase):

    def read(self, *path):
        with open(os.path.join(REPO, *path), encoding='utf-8') as f:
            return f.read()

    def test_the_script_has_every_case(self):
        script = self.read('tools', 'ci', 'tls-errors-check.livecodescript')
        startup = script[script.index('on startup'):script.index('end startup')]
        cases = [('CERTIFICATES-' if command == 'teCertificates' else '') + case
                 for command, case in re.findall(r'(te(?!Log)\w+) "([A-Z-]+)"', startup)]
        expected = [x.name.split('/')[0] for x in tls_errors_check.EXPECTED]
        self.assertEqual(cases, list(dict.fromkeys(expected)))

    def test_the_script_has_every_server(self):
        script = self.read('tools', 'ci', 'tls-errors-check.livecodescript')
        for name, _, _ in tls_errors_check.SERVERS:
            self.assertIn('"%s"' % name, script)
        for name in ('$OXT_TLSERRORS_LOG', '$OXT_TLSERRORS_PORTS', '$OXT_TLSERRORS_FOLDER'):
            self.assertIn(name, script)

    def test_the_workflow_runs_it_on_the_standalone_engine(self):
        self.assertRegex(self.read('.github', 'workflows', 'build-linux.yml'),
                         r'tools/ci/tls_errors_check\.py --engine "\$OXT_ROOT/Runtime/Linux/\$folder/Standalone"')


if __name__ == '__main__':
    unittest.main()
