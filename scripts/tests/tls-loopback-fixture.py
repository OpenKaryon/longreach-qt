#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""CI-only expiry/identity check for the public Qt5/Qt6 loopback fixture."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def pem(source, name):
    matches = re.findall(r'static const char ' + re.escape(name) + r'\[\]\s*=\s*(.*?);', source, re.S)
    if len(matches) != 1:
        raise ValueError('Expected exactly one ' + name)
    tokens = re.findall(r'"(?:[^"\\]|\\.)*"', matches[0])
    if not tokens or re.sub(r'"(?:[^"\\]|\\.)*"|\s+', '', matches[0]):
        raise ValueError('Unsupported fixture string syntax')
    return ''.join(json.loads(token) for token in tokens)


def openssl(*args):
    return subprocess.run(['openssl', *map(str, args)], check=True, capture_output=True, text=True).stdout


def validity_error(start, end, now, days):
    if start > now:
        return 'not yet valid; check producer and guest UTC clocks'
    if end <= now + timedelta(days=days):
        return 'expires within %d days; rotate CA, leaf and server key together' % days
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--minimum-days', type=int, default=180)
    args = parser.parse_args()
    if args.minimum_days < 1:
        parser.error('--minimum-days must be positive')
    source = (ROOT / 'tests/common/tls-loopback-fixture.h').read_text(encoding='utf-8')
    now = datetime.now(timezone.utc)
    with tempfile.TemporaryDirectory(prefix='loopback-fixture-') as tmp:
        tmp = Path(tmp)
        for label, name in [('ca', 'kTlsVerifiedLoopbackCa'), ('leaf', 'kTlsVerifiedLoopbackCert')]:
            path = tmp / (label + '.pem')
            path.write_text(pem(source, name), encoding='ascii')
            dates = dict(line.split('=', 1) for line in openssl('x509', '-in', path, '-noout', '-dates').splitlines())
            parse = lambda value: datetime.strptime(value, '%b %d %H:%M:%S %Y GMT').replace(tzinfo=timezone.utc)
            error = validity_error(parse(dates['notBefore']), parse(dates['notAfter']), now, args.minimum_days)
            print('%s: %s to %s UTC' % (label, dates['notBefore'], dates['notAfter']))
            if error:
                raise ValueError(label + ': ' + error + '; see docs/tls-loopback-fixture.md')
        # Verify the currently embedded trust relationship and hostname too.
        print(openssl('verify', '-purpose', 'sslserver', '-verify_hostname', 'localhost',
                      '-CAfile', tmp / 'ca.pem', tmp / 'leaf.pem').strip())
        key = tmp / 'server.pem'
        key.write_text(pem(source, 'kTlsVerifiedLoopbackKey'), encoding='ascii')
        if openssl('x509', '-in', tmp / 'leaf.pem', '-pubkey', '-noout') != openssl('pkey', '-in', key, '-pubout'):
            raise ValueError('Leaf and public test server key do not match')


if __name__ == '__main__':
    main()
