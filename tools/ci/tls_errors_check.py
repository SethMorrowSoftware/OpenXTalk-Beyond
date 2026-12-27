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

"""Check that what goes wrong with a secure socket is the matter of that one.

  python3 tools/ci/tls_errors_check.py --engine FILE [--log FILE]
      [--timeout SECONDS]

OpenSSL has one queue of errors for all connections, and SSL_get_error takes
what it finds there for an error of the connection that it is asked about. Up
to 0.2.10 (and in LiveCode) the engine never emptied it. So a server that hung
up without the farewell of TLS, as many do, or whose certificate was refused,
left its error there, and the next secure socket that had to wait for the rest
of a record failed with it: with several downloads at once, one could end the
others. What the engine had to say of a certificate was one text for all
connections, too.

The servers here (Python's ssl) are named after what they do (SERVERS), and
tools/ci/tls-errors-check.livecodescript is their client, run by a standalone
engine with -ui. A first connection has all that it needs, and its server sends
a line a byte at a time, so that the engine has to wait for the rest of the
record again and again, while another connection comes to its end. EXPECTED says
for every connection what the script has to get, and what it got up to 0.2.10
where that was something else. The rest is as it was.

Needs the openssl command.
Exit status 0 when every check passed, 1 otherwise; under GitHub Actions a
failure is an annotation and the results go into the job summary.
"""

import argparse
import os
import re
import select
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from tls_host_check import Certificates, Name  # noqa: E402
from tls_write_check import stage_engine  # noqa: E402

SCRIPT = os.path.join(HERE, 'tls-errors-check.livecodescript')


class Expected:
    """What the script has to get of a connection: got, all that it read (a dot
    for the end of a line); error, a pattern for the socketError, or None when
    there must be none; ended, how the connection did, or None when it is open.
    old is what was different up to 0.2.10."""

    def __init__(self, name, got, error=None, ended=None, old=None):
        self.name, self.got, self.error, self.ended, self.old = name, got, error, ended, old

    def is_met_by(self, got, error, ended):
        if self.error is None:
            right = not error
        else:
            right = re.search(self.error, error) is not None
        return right and got == self.got and ended == (self.ended or '')


WHOLE = 'ONE.TWO.'
EXPECTED = (
    Expected('ANOTHER-IS-REFUSED/OTHER', '', '^-Error with certificate at depth: 0', 'error'),
    Expected('ANOTHER-IS-REFUSED/FIRST', WHOLE, old='certificate verify failed'),
    Expected('ANOTHER-HANGS-UP/OTHER', 'ONE.', 'unexpected eof while reading', 'error'),
    Expected('ANOTHER-HANGS-UP/FIRST', WHOLE, old='shutdown while in init'),
    Expected('ANOTHER-SPEAKS-NO-TLS/OTHER', '', '^error:.*SSL routines', 'error'),
    Expected('ANOTHER-SPEAKS-NO-TLS/FIRST', WHOLE),
    Expected('A-KEY-IS-REFUSED/FIRST', WHOLE),
    Expected('AFTER-ONE-WITHOUT-VERIFICATION/FIRST', 'ONE.'),
    Expected('AFTER-ONE-WITHOUT-VERIFICATION/OTHER', '', '^error:.*SSL routines', 'error',
             old='-Error with certificate at depth: 0'),
    Expected('COMMANDS-THAT-WAIT/FIRST', WHOLE),
    Expected('A-READ-AT-ONCE/FIRST', 'ONE.'),
    Expected('CERTIFICATES-NO-SUCH-FILE/FIRST', '', '^Error loading CA file and/or directory .*none.pem$', 'error'),
)

# How long a server waits for the client's next bytes, in seconds
LONGEST_WAIT = 20


def log(msg=''):
    print(msg, flush=True)


class Conversation:
    """The server's end of a TLS connection, with its bytes at hand."""

    def __init__(self, conn, ctx):
        self.conn = conn
        self.incoming, self.outgoing = ssl.MemoryBIO(), ssl.MemoryBIO()
        self.tls = ctx.wrap_bio(self.incoming, self.outgoing, server_side=True)
        self.received = b''
        self.ask(self.tls.do_handshake)

    def ask(self, what, *args):
        while True:
            try:
                answer = what(*args)
                self.conn.sendall(self.outgoing.read())
                return answer
            except ssl.SSLWantReadError:
                self.conn.sendall(self.outgoing.read())
                self.take()

    def take(self):
        data = self.conn.recv(65536)
        if not data:
            raise EOFError('the client has gone')
        self.incoming.write(data)

    def record(self, data):
        """The bytes of a record with data, which are still to be sent."""
        self.tls.write(data)
        return self.outgoing.read()

    def send(self, data):
        self.conn.sendall(self.record(data))

    def read(self):
        data = self.tls.read(1000)
        if not data:  # and so it would be for ever
            raise EOFError('the client has said goodbye')
        self.received += data

    def wait_for(self, words):
        while words not in self.received:
            self.ask(self.read)

    def has(self, words):
        """Whether the client has said words by now."""
        while words not in self.received:
            try:
                self.read()
            except ssl.SSLWantReadError:
                if not select.select([self.conn], [], [], 0)[0]:
                    return False
                self.take()
        return True


def good(talk):
    """All as it should be, but the second line comes a byte at a time."""
    talk.send(b'ONE\r\n')
    talk.wait_for(b'GO ON\r\n')
    record = talk.record(b'TWO' + b'-' * 4000 + b'\r\n')
    sent, more = 0, 5  # five more when the client has asked for the rest
    while more and sent < len(record) - 1:
        talk.conn.sendall(record[sent:sent + 1])
        sent += 1
        time.sleep(0.01)
        if talk.has(b'THE REST\r\n'):
            more -= 1
    talk.conn.sendall(record[sent:])
    talk.wait_for(b'no more')  # until the client closes


def hangs_up(talk):
    """The end of the connection, without that of TLS (close_notify)."""
    talk.send(b'ONE\r\n')
    time.sleep(0.3)


HOST = Name('host', 'localhost', True, names='DNS:localhost')
STRANGER = Name('stranger', 'localhost', False, common_name='localhost', names='DNS:localhost', issuer='stranger')
# What it does, its certificate, and what it does when the handshake is done
SERVERS = (
    ('good', HOST, good),
    ('stranger', STRANGER, good),
    ('hangs-up', HOST, hangs_up),
    ('speaks-no-tls', None, None),
    ('slow', HOST, good),
)


class Server:

    def __init__(self, name, cert, key, after):
        self.name, self.after, self.ctx = name, after, None
        if cert:
            self.ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            self.ctx.load_cert_chain(cert, key)
        self.listener = socket.socket()
        self.listener.bind(('127.0.0.1', 0))
        self.listener.listen(8)
        self.port = self.listener.getsockname()[1]
        self.events = []
        self.talks = []  # a thread for each connection
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        while True:
            try:
                conn, _ = self.listener.accept()
            except OSError:
                return
            talk = threading.Thread(target=self.serve, args=(conn,), daemon=True)
            talk.start()
            self.talks.append(talk)

    def serve(self, conn):
        try:
            conn.settimeout(LONGEST_WAIT)
            if self.name == 'slow':
                time.sleep(0.5)
            if self.ctx is not None:
                self.after(Conversation(conn, self.ctx))
            else:
                conn.recv(65536)
                conn.sendall(b'HTTP/1.0 400 Bad Request\r\n\r\n')
            self.events.append('%s: done' % self.name)
        except (EOFError, OSError) as e:  # an ssl.SSLError is an OSError
            self.events.append('%s: %s' % (self.name, e.__class__.__name__))
        finally:
            conn.close()

    def wait(self):
        """Until every connection has ended, which they do when the engine has.
        A thread that is still in OpenSSL while Python ends can crash it
        ("double free or corruption"), after a check that passed."""
        for talk in list(self.talks):
            talk.join(LONGEST_WAIT + 10)

    def close(self):
        self.listener.close()


LINE = re.compile(r'^(\S+) GOT ?(.*?) ERROR ?(.*?) ENDED ?(.*)$')


def evaluate(result):
    """[(name, ok, detail)] for the lines that the engine wrote"""
    got = {}
    for line in result:
        m = LINE.match(line)
        if m:
            got[m.group(1)] = tuple(x.strip() for x in m.groups()[1:])
    checks = []
    errors = [x for x in result if x.startswith('SCRIPT-ERROR')]
    checks.append(('the script ran without an error', not errors, '; '.join(errors)))
    for expected in EXPECTED:
        was = got.get(expected.name)
        checks.append((expected.name, was is not None and expected.is_met_by(*was), repr(was)))
    checks.append(('the engine quit when it was done', 'QUIT' in result, ''))
    return checks


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--engine', required=True, help='the standalone engine to run')
    ap.add_argument('--log', help='write the results to this file too')
    ap.add_argument('--timeout', type=int, default=90, help='seconds the engine may take')
    args = ap.parse_args(argv)
    engine = os.path.abspath(args.engine)

    lines, problems, servers = [], [], []
    work = tempfile.mkdtemp(prefix='oxt-tlserrors-')
    try:
        for name in ('making', 'here'):
            os.mkdir(os.path.join(work, name))
        certificates = Certificates(os.path.join(work, 'making'))
        # What the script has for its sslCertificates
        folder = os.path.join(work, 'trusted')
        os.mkdir(folder)
        shutil.copy(certificates.path('ca.pem'), folder)
        engine = stage_engine(engine, work)
        for name, certificate, after in SERVERS:
            servers.append(Server(name, certificate and certificates.make(certificate), certificates.key, after))
        result_log = os.path.join(work, 'engine.log')
        env = dict(os.environ)
        env.update({'OXT_TLSERRORS_LOG': result_log, 'OXT_TLSERRORS_FOLDER': folder,
                    'OXT_TLSERRORS_PORTS': '\n'.join('%s,%d' % (x.name, x.port) for x in servers)})
        log('Engine %s' % engine)
        proc = subprocess.Popen([engine, '-ui', SCRIPT], cwd=os.path.join(work, 'here'), env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        try:
            output, _ = proc.communicate(timeout=args.timeout)
        except subprocess.TimeoutExpired:
            lines.append('INFO the engine timed out after %d seconds' % args.timeout)
            proc.kill()
            output, _ = proc.communicate()
        for server in servers:
            server.wait()
        output = output.decode('utf-8', 'replace')
        result = []
        if os.path.exists(result_log):
            with open(result_log, encoding='utf-8', errors='replace') as f:
                result = [x.rstrip('\r\n') for x in f if x.strip()]
        lines += ['INFO engine: ' + x for x in result]
        lines += ['INFO server: ' + x for server in servers for x in server.events]
        for name, ok, detail in evaluate(result):
            lines.append('%s %s%s' % ('PASS' if ok else 'FAIL', name, (': ' + detail) if detail and not ok else ''))
            if not ok:
                problems.append('%s%s' % (name, (': ' + detail) if detail else ''))
        if problems and output.strip():
            lines.append('INFO engine output: ' + output[-2000:])
    except (RuntimeError, subprocess.CalledProcessError, OSError) as e:
        problems.append(str(e))
        lines.append('FAIL ' + str(e))
    finally:
        for server in servers:
            server.close()
        shutil.rmtree(work, ignore_errors=True)

    log('\n'.join(lines))
    if args.log:
        with open(args.log, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')
    if os.environ.get('GITHUB_ACTIONS') == 'true':
        for p in problems:
            print('::error title=TLS errors check::%s' % p.replace('\n', ' '))
        summary = os.environ.get('GITHUB_STEP_SUMMARY')
        if summary:
            with open(summary, 'a', encoding='utf-8') as f:
                f.write('### TLS errors check\n\n```\n%s\n```\n' % '\n'.join(lines))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
