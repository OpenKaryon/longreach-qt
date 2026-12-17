# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Match one desktop release run to its exported SDK and runtime receipts."""
import hashlib
import io
from pathlib import Path, PurePosixPath
import re
import runpy
import shlex
import tarfile

from desktop_report import expected_apps
from desktop_targets import TARGETS, image_of

ROOT = Path(__file__).resolve().parents[2]
require_modern_cpp = runpy.run_path(str(ROOT / 'scripts/tests/require-modern-cpp.py'))['require_modern_cpp']
LEGACY_ARCHIVES = {'qt4-macos-i386-llvm21': 'qt4-tiger-i386-examples.tar.gz',
                   'qt4-macos-ppc-llvm21': 'qt4-jaguar-ppc-examples.tar.gz'}


def validate_export(manifest, runner_args):
    if any(not re.fullmatch(r'--timeout=[1-9][0-9]*|--reverse', arg) for arg in shlex.split(runner_args)):
        raise ValueError('release runs allow only --timeout and --reverse')
    git = manifest.get('git', {})
    if not re.fullmatch('[a-f0-9]{40}', git.get('commit') or '') or git.get('dirty') is not False:
        raise ValueError('release runs require a verified clean recipe commit')
    profile = manifest.get('licensing', {}).get('profile')
    image = manifest.get('image')
    sdk_id = manifest.get('image_id')
    if not re.fullmatch('sha256:[a-f0-9]{64}', sdk_id or ''):
        raise ValueError('missing full SDK image ID')
    valid = {'gpl-enabled', 'lgpl-friendly', 'commercial-qt', 'qt4-fixed'}
    if profile not in valid or not image or (profile == 'qt4-fixed') != image.startswith('qt4-'):
        raise ValueError('unknown or incompatible release profile')
    if profile == 'lgpl-friendly' and '-linux-' not in image:
        raise ValueError('unsupported module filter')
    targets = [name for name in TARGETS if image_of(name, profile) == image]
    if len(targets) != 1:
        raise ValueError('image is outside the desktop matrix')
    images = manifest.get('images', [])
    if not images or not manifest.get('artifact', {}).get('files'):
        raise ValueError('missing export inventory or image receipts')
    for item in images:
        if item.get('revision') != git['commit'] or not re.fullmatch('sha256:[a-f0-9]{64}', item.get('image_id') or ''):
            raise ValueError('image provenance does not match the clean export commit')
    if images[0].get('image') != image or images[0].get('image_id') != sdk_id:
        raise ValueError('SDK receipt does not match the selected image')
    if not re.fullmatch('[a-f0-9]{64}', images[0].get('inputs_sha256') or ''):
        raise ValueError('missing SDK input fingerprint')
    if any(r.get('sdk_base') != sdk_id for r in images[1:]):
        raise ValueError('examples image is not bound to this SDK')
    if image.startswith('qt4-') or (image.startswith('qt5-') and not image.startswith(('qt5-win-arm64', 'qt5-macos-arm64'))):
        if len(images) != 2 or images[1].get('image') != image + '-examples':
            raise ValueError('missing examples image receipt')
    return targets[0]


def legacy_bundles(root, manifest):
    """Expand only the audited bundle and strict probe from Qt4 Mac exports."""
    image = manifest['image']
    suite_name = LEGACY_ARCHIVES[image]
    records = {record['path']: record for record in manifest['artifact']['files']}

    def verified(name):
        data = (root / name).read_bytes()
        if name not in records or hashlib.sha256(data).hexdigest() != records[name]['sha256']:
            raise ValueError(f'archive or probe digest mismatch: {name}')
        return data

    def files(name, apps):
        entries = {}
        with tarfile.open(fileobj=io.BytesIO(verified(name)), mode='r:gz') as archive:
            for entry in archive:
                if entry.isdir():
                    continue
                path = PurePosixPath(entry.name)
                if (not entry.isfile() or path.is_absolute() or '..' in path.parts or not path.parts
                        or path.parts[0] not in {a + '.app' for a in apps}
                        or str(path) in entries or any(c in str(path) for c in '\r\n\\')):
                    raise ValueError(f'unexpected bundle member: {entry.name}')
                entries[str(path)] = archive.extractfile(entry).read()
        if any(not entries.get(f'{app}.app/Contents/MacOS/{app}') for app in apps):
            raise ValueError('incomplete Mac bundle export')
        return entries

    entries = files(suite_name, expected_apps() | {'smoke-runner'})
    if 'tiger' in suite_name:
        strict = files('qt4-tiger-i386-strict.tar.gz', {'qt-selftest'})['qt-selftest.app/Contents/MacOS/qt-selftest']
    else:
        strict = verified('qt-selftest-jaguar-strict')
    entries['qt-selftest-cxx23'] = strict
    return entries


def evidence(out, sums):
    proof = dict(received_sha256=None, cpp23=None, verified=False)
    try:
        received = (out / 'smoke-checksums.log').read_bytes()
        proof['received_sha256'] = hashlib.sha256(received).hexdigest()
        if not sums or received != sums.encode():
            raise ValueError('received payload differs from the exported suite')
        if (out / 'smoke-release.txt').read_text(encoding='ascii').strip() != 'PASS':
            raise ValueError('missing successful runner completion')
        modern = (out / 'smoke-cpp23.log').read_text(encoding='utf-8', errors='replace')
        proof['cpp23'] = require_modern_cpp(modern)
        proof['verified'] = True
    except (OSError, RuntimeError, ValueError) as error:
        proof['error'] = str(error)
    return proof
