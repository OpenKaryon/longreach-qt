#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Export genuine common legacy Simulator apps and the shared native collector."""
from pathlib import Path
import hashlib
import importlib.util
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import uuid

generation, names = sys.argv[1:]
version, sdk_version, major = {'qt5': ('5.15.19', '4.3', 5), 'qt6': ('6.8.5', '5.0', 6)}[generation]
sdk_version = json.loads(Path('/work/sdk-inputs.json').read_text())['sdk_version']
assert sdk_version in (['4.0', '4.3'] if generation == 'qt5' else ['5.0'])
expectation_path = Path(__file__).resolve().parents[2] / 'run/ios-legacy/expectations.py'
spec = importlib.util.spec_from_file_location('ios_expectations', expectation_path)
expectations = importlib.util.module_from_spec(spec)
spec.loader.exec_module(expectations)
expected_checks, expectation_provenance = expectations.profile(generation, sdk_version)
required = {'widgets-gallery': ['widgets-gallery-pages.png', 'widgets-gallery-compact.png'],
            'graphics-gallery': ['graphics-gallery-pages.png', 'graphics-shaped-window.png'],
            'painting-lab': ['painting-lab-pages.png']}
repo = Path('/repo')
out = Path('/apps/export')
out.mkdir()
run = uuid.uuid4().hex
apps = []
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

for name in names.split(';'):
    bundle = out / (name + '.app')
    shutil.copytree(Path('/apps/build') / name / bundle.name, bundle)
    info_path = bundle / 'Info.plist'
    info = plistlib.loads(info_path.read_bytes())
    assert info['MinimumOSVersion'] == sdk_version
    assert info['CFBundleSupportedPlatforms'] == ['iPhoneSimulator']
    assert info['CFBundleExecutable'] == name
    info['CFBundleIdentifier'] = 'org.openkaryon.longreach-qt.' + generation + '.' + run + '.' + name
    info_path.write_bytes(plistlib.dumps(info))
    binary = bundle / name
    binary.chmod(0o755)
    metadata = subprocess.check_output(['/opt/llvm-21/bin/llvm-readobj', '--file-headers',
                                       '--macho-version-min', '--needed-libs', str(binary)], text=True)
    assert 'Format: Mach-O 32-bit i386' in metadata and 'MH_NOUNDEFS' in metadata, name
    command = re.search(r'Cmd: LC_VERSION_MIN_IPHONEOS\s+Size: \d+\s+Version: (\S+)\s+SDK: (\S+)', metadata)
    assert command and command.groups() == (sdk_version, sdk_version), name
    needed = re.search(r'NeededLibraries\s*\[([^]]*)\]', metadata)
    assert needed and all(line.strip().startswith(('/System/Library/', '/usr/lib/'))
                          for line in needed[1].splitlines() if line.strip()), name
    (out / (name + '-macho.txt')).write_text(metadata)
    symbols = subprocess.check_output(['/opt/llvm-21/bin/llvm-nm', str(binary)], text=True)
    assert re.search(r' [tT] _main$', symbols, re.M), name
    assert re.search(r' T __Z5qMainiPPc$', symbols, re.M), name
    if name in ['qt-selftest', 'network-gui']:
        assert re.search(r' [tT] _OPENSSL_init_ssl$', symbols, re.M), name
    apps.append({'name': name, 'bundle': bundle.name, 'bundle_id': info['CFBundleIdentifier'],
                 'qt_version': version, 'arguments': ['--longreach-return-grace-ms=1000', '-platform', 'ios', '--selftest'],
                 'summary_format': 'smoke', 'expected_counts': expectations.counts(expected_checks[name]),
                 'expected_checks': expected_checks[name], 'required_artifacts': required.get(name, [])})
for name in ['guest-run.py', 'legacy-session.m', 'check-rejected-identity.py']:
    shutil.copyfile(repo / 'scripts/run/ios-legacy' / name, out / name)
shutil.copytree(repo / 'scripts/run/ios-legacy/iossim-reference', out / 'iossim-reference')
for source in ['/work/sdk-inputs.json', '/work/sdk-manifest.json', '/work/sources-prepared.json', '/apps/source-inputs-sha256.json', '/inputs/client-inputs.json']:
    shutil.copyfile(source, out / Path(source).name)
licenses = out / 'licenses'
licenses.mkdir()
for component in ['libcxx', 'libcxxabi', 'compiler-rt']:
    source = Path('/build/licenses') / (component + '-LICENSE.txt')
    if not source.is_file():
        source = Path('/build/llvm-source') / component / 'LICENSE.TXT'
    shutil.copyfile(source, licenses / (component + '-LICENSE.txt'))
for module in ['qtbase', *json.loads(Path('/work/sources-prepared.json').read_text())['modules']]:
    for path in (Path('/work/sources') / module).glob('LICENSE*'):
        if path.is_file():
            shutil.copyfile(path, licenses / (module + '-' + path.name))
        elif path.is_dir():
            shutil.copytree(path, licenses / (module + '-' + path.name))
shutil.copytree('/work/tls/share/licenses/legacy-tls', licenses / 'tls')
if json.loads(Path('/work/sdk-inputs.json').read_text()).get('imageformats'):
    shutil.copytree(Path('/work') / (generation + '-sdk/share/licenses/qtimageformats'),
                    licenses / 'qtimageformats-thirdparty')
files = {p.relative_to(out).as_posix(): sha(p) for p in sorted(out.rglob('*')) if p.is_file()}
manifest = {'payload_id': run, 'qt_major': major, 'continue_after_failure': True,
            'scope': 'Fresh common legacy i386 Simulator applications. Native qualification is a separate step.',
            'files': files, 'apps': apps, 'native_expectation_provenance': expectation_provenance}
manifest['simulator_profile'] = {
    'sdk_version': sdk_version, 'sdk_path': os.environ['IOS_NATIVE_SDK_PATH'],
    'developer_directory': os.environ['IOS_NATIVE_DEVELOPER_DIRECTORY'],
    'application_data_version': os.environ['IOS_APPLICATION_DATA_VERSION']}
sdk = Path('/work/sdk-original' if generation == 'qt6' else '/build/sdk-original') / ('iPhoneSimulator' + sdk_version + '.sdk')
runtime = plistlib.loads((sdk / 'System/Library/CoreServices/SystemVersion.plist').read_bytes())
assert runtime['ProductVersion'] == sdk_version
frameworks = {name: sha(sdk / 'System/Library/Frameworks' / (name + '.framework') / name)
              for name in ['Foundation', 'CoreFoundation', 'UIKit', 'OpenGLES']}
manifest['simulator_profile'].update(runtime_build=runtime['ProductBuildVersion'], device_family=1,
    runtime_framework_sha256=frameworks,
    runtime_service_sha256={'SpringBoard': sha(sdk / 'System/Library/CoreServices/SpringBoard.app/SpringBoard')})
(out / 'payload.json').write_text(json.dumps(manifest, indent=2) + '\n')
for filename, focused in expectations.audio_output_payloads(manifest).items():
    (out / filename).write_text(json.dumps(focused, indent=2) + '\n')
for filename, focused in expectations.focused_payloads(manifest, generation).items():
    (out / filename).write_text(json.dumps(focused, indent=2) + '\n')
print('Exported common apps:', len(apps), '; named expectations are independently pinned, with the explicit I-5 inventory change.')
