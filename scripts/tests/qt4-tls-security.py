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
#include <openssl/ssl.h>
#include <cstring>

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
    // Diagnose the real backend after the cases, preserving their cold-start
    // behavior. These temporary SSL contexts do not change Qt's global policy.
    std::printf("OBSERVE: ssl/backend - headers=%lx runtime=%lx %s\n",
                static_cast<unsigned long>(OPENSSL_VERSION_NUMBER),
                OpenSSL_version_num(), OpenSSL_version(OPENSSL_VERSION));
    const QList<QSslCipher> supported = QSslSocket::supportedCiphers();
    std::printf("OBSERVE: ssl/qt-supported-count - %d\n", supported.size());
    for (const QSslCipher &cipher : supported)
        std::printf("OBSERVE: ssl/qt-supported - %s %s\n",
                    qPrintable(cipher.name()), qPrintable(cipher.protocolString()));
    QSslSocket selection;
    selection.setCiphers("AES128-GCM-SHA256");
    const QList<QSslCipher> selected = selection.ciphers();
    std::printf("OBSERVE: ssl/qt-selected-count - %d\n", selected.size());
    for (const QSslCipher &cipher : selected)
        std::printf("OBSERVE: ssl/qt-selected - %s %s\n",
                    qPrintable(cipher.name()), qPrintable(cipher.protocolString()));
    SSL_CTX *context = SSL_CTX_new(TLS_client_method());
    if (context) {
        for (int pass = 0; pass != 2; ++pass) {
            if (pass == 1 && SSL_CTX_set_cipher_list(context, "ALL") != 1) break;
            SSL *socket = SSL_new(context);
            if (!socket) break;
            const STACK_OF(SSL_CIPHER) *ciphers = SSL_get_ciphers(socket);
            std::printf("OBSERVE: ssl/raw-%s-count - %d\n",
                        pass ? "supported" : "default", sk_SSL_CIPHER_num(ciphers));
            for (int i = 0; i < sk_SSL_CIPHER_num(ciphers); ++i) {
                const SSL_CIPHER *cipher = sk_SSL_CIPHER_value(ciphers, i);
                if (std::strcmp(SSL_CIPHER_get_name(cipher), "AES128-GCM-SHA256") == 0) {
                    char description[512];
                    std::printf("OBSERVE: ssl/raw-%s-selected - %s",
                                pass ? "supported" : "default",
                                SSL_CIPHER_description(cipher, description, sizeof(description)));
                }
            }
            SSL_free(socket);
        }
        SSL_CTX_free(context);
    }
    std::printf("%d passed, %d failed, 0 skipped\n", 3 - failed, failed);
    return failed == 0 ? 0 : 1;
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--qmake', default='qmake')
    parser.add_argument('--openssl-include', type=Path, required=True)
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
              'qt_host_version': version, 'inputs_sha256': sources, 'commands': [],
              'openssl_header_sha256': {name: hashlib.sha256((args.openssl_include / 'openssl' / name).read_bytes()).hexdigest()
                  for name in ['ssl.h', 'opensslv.h', 'configuration.h']}}
    state = output / 'result.json'
    for name, command in [('qmake', [qmake, 'tls.pro', 'INCLUDEPATH+=' + str(args.openssl_include.resolve())]), ('make', ['make', '-j2']),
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
