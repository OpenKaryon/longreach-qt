#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""CI-only real TLS rejection controls for the shared Qt4 loopback helper."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]

SOURCE = r'''#include <QCoreApplication>
#include "qt4-tls-loopback.h"

int main(int argc, char **argv)
{
    QCoreApplication app(argc, argv);
    struct Case { const char *name; bool trust; bool hostname; };
    const Case cases[] = {
        {"net/tls-loopback-handshake", true, true},
        {"net/tls-reject-untrusted-certificate", false, true},
        {"net/tls-reject-wrong-hostname", true, false}
    };
    int failed = 0;
    for (const Case &test : cases) {
        QString detail;
        bool ok = qt4TlsLoopback(test.trust, test.hostname, detail);
        std::printf("%s: %s (%s)\n", ok ? "PASS" : "FAIL", test.name, qPrintable(detail));
        if (!ok) ++failed;
    }
    std::printf("%d passed, %d failed, 0 skipped\n", 3 - failed, failed);
    return failed == 0 ? 0 : 1;
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--qmake', default='qmake')
    args = parser.parse_args()
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        parser.error('Security tests are CI-only; use the configured GitHub workflow')
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    qmake = shutil.which(args.qmake)
    if not qmake:
        raise RuntimeError('The pinned Qt4 host qmake is required')
    version = subprocess.check_output([qmake, '-query', 'QT_VERSION'], text=True).strip()
    if version != '4.8.7':
        raise RuntimeError('This backend regression requires Qt4.8.7, got ' + version)
    files = ['tests/common/qt4-tls-loopback.h', 'tests/common/tls-loopback-fixture.h']
    sources = {}
    for name in files:
        data = (ROOT / name).read_bytes()
        sources[name] = hashlib.sha256(data).hexdigest()
        (output / Path(name).name).write_bytes(data)
    (output / 'main.cpp').write_text(SOURCE, encoding='utf-8')
    (output / 'tls.pro').write_text(
        'TEMPLATE = app\nTARGET = qt4-tls-security\nQT = core network\n'
        'CONFIG += console c++14\nCONFIG -= app_bundle\n'
        'QMAKE_CXXFLAGS += -std=gnu++14\nSOURCES = main.cpp\n', encoding='utf-8')
    result = {'scope': 'Genuine Qt4.8.7/OpenSSL backend on CI Linux host; no iOS SDK/native qualification',
              'qt_host_version': version, 'inputs_sha256': sources, 'commands': []}
    state = output / 'result.json'
    for name, command in [('qmake', [qmake, 'tls.pro']), ('make', ['make', '-j2']),
                          ('security', [str(output / 'qt4-tls-security')])]:
        with (output / (name + '.log')).open('x') as stream:
            code = subprocess.run(command, cwd=output, stdout=stream, stderr=subprocess.STDOUT).returncode
        result['commands'].append({'phase': name, 'exit': code})
        state.write_text(json.dumps(result, indent=2) + '\n')
        print((output / (name + '.log')).read_text(), end='')
        if code:
            raise SystemExit(code)
    text = (output / 'security.log').read_text()
    for name in ['net/tls-loopback-handshake', 'net/tls-reject-untrusted-certificate',
                 'net/tls-reject-wrong-hostname']:
        if text.count('PASS: ' + name + ' (') != 1:
            raise RuntimeError('Missing unique named security result: ' + name)
    if '3 passed, 0 failed, 0 skipped' not in text or 'FAIL:' in text or 'SKIP:' in text:
        raise RuntimeError('Incomplete real TLS controls')
    result['all_three_passed'] = True
    state.write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__': main()
