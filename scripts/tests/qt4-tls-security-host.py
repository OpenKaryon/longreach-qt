#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""CI-only pinned Qt4/OpenSSL build for genuine backend certificate rejection tests."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import urllib.request

ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(data)
    return value.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        parser.error('Security build/tests are CI-only; use the configured GitHub workflow')
    if sys.platform != 'linux' or platform.machine().lower() not in ('x86_64', 'amd64'):
        parser.error('This backend regression requires the CI Linux amd64 host')
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    for program in ['g++', 'make', 'perl', 'git']:
        if not shutil.which(program):
            raise RuntimeError('Missing CI build tool: ' + program)
    state = root / 'backend-build.json'
    record = {'scope': 'Actual pinned Qt4.8.7/OpenSSL3.5.7 Linux host backend only',
              'target_iOS_qualified': False, 'commands': [], 'archives': {}, 'patches': {}}
    def save():
        state.write_text(json.dumps(record, indent=2) + '\n')
    def run(name, command, cwd, environment=None):
        log = root / (name + '.log')
        with log.open('x') as stream:
            code = subprocess.run(command, cwd=cwd, env=environment,
                                  stdout=stream, stderr=subprocess.STDOUT).returncode
        record['commands'].append({'phase': name, 'command': command, 'exit': code,
                                   'log_sha256': sha(log), 'log_bytes': log.stat().st_size})
        save()
        print(name, 'exit', code, 'log SHA256', sha(log), flush=True)
        if code:
            print(log.read_text(errors='replace'))
            raise SystemExit(code)
    catalog = json.loads((ROOT / 'scripts/fetch/sources.json').read_text())
    downloads = root / 'downloads'
    downloads.mkdir()
    unpacked = root / 'source'
    unpacked.mkdir()
    for filename in ['qt-everywhere-opensource-src-4.8.7.tar.gz', 'openssl-3.5.7.tar.gz']:
        matches = [entry for entry in catalog['archives'] if entry['file'] == filename]
        if len(matches) != 1:
            raise RuntimeError('Missing unique pinned CI source: ' + filename)
        entry = matches[0]
        archive = downloads / filename
        failures = []
        for index, url in enumerate([entry['url'], catalog['archive_mirror'] + filename]):
            partial = downloads / (filename + '.partial-' + str(index))
            try:
                with urllib.request.urlopen(url, timeout=60) as response, partial.open('xb') as stream:
                    shutil.copyfileobj(response, stream)
                if sha(partial) != entry['sha256']:
                    raise RuntimeError('Pinned source SHA256 differs: ' + filename)
                partial.rename(archive)
                record['archives'][filename] = {'sha256': sha(archive), 'url': url, 'prior_failures': failures}
                save()
                break
            except Exception as error:
                failures.append({'url': url, 'error': str(error)})
        else:
            raise RuntimeError('Both pinned source endpoints failed: ' + repr(failures))
        with tarfile.open(archive, 'r:gz') as stream:
            stream.extractall(unpacked, filter='data')
    qt = unpacked / 'qt-everywhere-opensource-src-4.8.7'
    openssl = unpacked / 'openssl-3.5.7'
    tls = root / 'tls'
    for patch in sorted((ROOT / 'patches/qt4/all').glob('*.patch')):
        run('patch-' + patch.stem, ['git', 'apply', str(patch)], qt)
        record['patches'][patch.relative_to(ROOT).as_posix()] = sha(patch)
    socket_source = qt / 'src/network/ssl/qsslsocket.cpp'
    content = socket_source.read_text()
    begin = content.index('void QSslSocket::setCiphers(const QString &ciphers)')
    end = content.index('\n}\n', begin) + 3
    selector = content[begin:end]
    if 'setCiphers(selected);' not in selector or 'const QList<QSslCipher> supported = supportedCiphers();' not in selector:
        raise RuntimeError('The actual CI build source lost the required cipher-name selector')
    record['qsslsocket_source_sha256'] = sha(socket_source)
    record['cipher_name_selector_source'] = selector
    save()
    print('Actual patched Qt4 cipher selector SHA256', sha(socket_source), flush=True)
    print(selector, flush=True)
    run('openssl-configure', ['perl', 'Configure', 'linux-x86_64', 'no-shared', 'no-dso',
        'no-tests', 'no-module', 'no-asm', '--prefix=' + str(tls), '--libdir=lib'], openssl)
    run('openssl-build', ['make', '-j2', 'build_libs'], openssl)
    run('openssl-install', ['make', 'install_dev'], openssl)
    spec = qt / 'mkspecs/linux-longreach-ci'
    spec.mkdir()
    shutil.copyfile(qt / 'mkspecs/linux-g++/qplatformdefs.h', spec / 'qplatformdefs.h')
    (spec / 'qmake.conf').write_text('include(../linux-g++/qmake.conf)\n'
        'QMAKE_CFLAGS += -fcommon\nQMAKE_CXXFLAGS += -std=gnu++98\n')
    environment = dict(os.environ, OPENSSL_LIBS='-L' + str(tls / 'lib') + ' -lssl -lcrypto -ldl -pthread',
                       CXXFLAGS='-std=gnu++98', CFLAGS='-fcommon')
    run('qt-configure', [str(qt / 'configure'), '-prefix', str(qt), '-opensource', '-confirm-license',
        '-release', '-static', '-platform', 'linux-longreach-ci', '-no-gui', '-no-qt3support',
        '-no-webkit', '-no-phonon', '-no-phonon-backend', '-no-dbus', '-no-cups', '-no-nis',
        '-no-icu', '-no-glib', '-no-gtkstyle', '-no-script', '-no-scripttools', '-no-declarative',
        '-no-multimedia', '-no-xmlpatterns', '-no-accessibility', '-no-opengl', '-no-pch',
        '-nomake', 'examples', '-nomake', 'demos', '-nomake', 'tests', '-nomake', 'docs',
        '-nomake', 'translations', '-openssl-linked', '-I' + str(tls / 'include'), '-L' + str(tls / 'lib')], qt, environment)
    if 'openssl-linked' not in (qt / 'mkspecs/qconfig.pri').read_text().split():
        raise RuntimeError('The actual CI Qt4 backend was not configured with linked SSL')
    run('qt-core-network-build', ['make', '-C', 'src', '-j2', 'sub-moc', 'sub-corelib', 'sub-network'], qt, environment)
    libraries = [qt / 'lib/libQtCore.a', qt / 'lib/libQtNetwork.a', tls / 'lib/libssl.a', tls / 'lib/libcrypto.a']
    record['actual_library_sha256'] = {str(path.relative_to(root)): sha(path) for path in libraries}
    save()
    run('actual-qt4-backend-security', [sys.executable, str(ROOT / 'scripts/tests/qt4-tls-security.py'),
        str(root / 'security'), '--qmake', str(qt / 'bin/qmake'),
        '--openssl-include', str(tls / 'include')], root)
    print((root / 'actual-qt4-backend-security.log').read_text(), end='')
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    main()
