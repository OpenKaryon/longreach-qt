#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Build pinned legacy Simulator or unsigned ARM Qt5/Qt6 SDKs and the eight common iOS apps offline."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import re
import runpy
import shutil
import subprocess
import uuid

if not __debug__:
    raise SystemExit('iOS validation requires Python assertions enabled')

ROOT = Path(__file__).resolve().parents[3]
fresh = runpy.run_path(str(ROOT / 'scripts/build/fresh_run.py'))
source_identity = runpy.run_path(str(ROOT / 'scripts/build/source_identity.py'))['source_identity']
LABEL = 'org.openkaryon.longreach-qt.ios-examples'
select_profile = runpy.run_path(str(Path(__file__).with_name('target.py')))['select_profile']
SOURCES = {
    'qt5': ('qt-everywhere-opensource-src-5.15.19.tar.xz', '173c2326dae138bbb0d98921e9d911e55c00163d93a6db29f294b5e19ff306ae'),
    'qt6': ('qt-everywhere-src-6.8.5.tar.xz', 'c0537548bb3871cbb3cac85fb55813430d45ac4d5d4daa64bdf41f3c2ae65ff9'),
}
SHARED_SOURCES = {
    'llvm-project-21.1.8.src.tar.xz': '4633a23617fa31a3ea51242586ea7fb1da7140e426bd62fc164261fe036aa142',
    'openssl-3.5.7.tar.gz': 'a8c0d28a529ca480f9f36cf5792e2cd21984552a3c8e4aa11a24aa31aeac98e8',
}

def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(data)
    return digest.hexdigest()

def output(*args):
    return subprocess.check_output(args, text=True).strip()

def files_below(*directories):
    return sorted({p for directory in directories for p in directory.rglob('*')
                   if p.is_file() and '__pycache__' not in p.parts and p.suffix not in {'.pyc', '.pyo'}})

def ledger(paths):
    return {p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(set(paths))}

def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()

def parse_options(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('generation', choices=SOURCES)
    parser.add_argument('--stage', choices=['sdk', 'examples', 'all'], default='all')
    parser.add_argument('--downloads', type=Path, default=ROOT / 'downloads')
    parser.add_argument('--target-platform', choices=['simulator', 'device'], default='simulator')
    parser.add_argument('--architecture', choices=['i386', 'armv6', 'armv7'],
                        help='Default i386 for Simulator; explicit ARM CPU required for unsigned device preparation')
    parser.add_argument('--sdk-version', choices=['4.0', '4.3', '5.0'],
                        help='Qt5: original 4.0 or 4.3 (default); Qt6: original 5.0')
    parser.add_argument('--sdk-archive', '--sdk43', dest='sdk43', type=Path, required=True,
                        help='Device target SDK; Simulator Qt5 target SDK or Qt6 runtime SDK4.3 input')
    parser.add_argument('--sdk-sha256', '--sdk43-sha256', dest='sdk43_sha256')
    parser.add_argument('--sdk50', type=Path)
    parser.add_argument('--sdk50-sha256', default='75ecb9b5e77742a00307219d6117d7d43fdefa90e51ae0457f39f87170702366')
    parser.add_argument('--host-archive', type=Path)
    parser.add_argument('--host-manifest', type=Path)
    parser.add_argument('--image')
    parser.add_argument('--native-sdk-path', help='Absolute SDK path on the native Mac; default /Developer platform SDK')
    parser.add_argument('--native-developer-directory', default='/Developer')
    parser.add_argument('--application-data-version', choices=['3.2', '4.0', '4.3', '5.0'],
                        help='Application data directory version on the Mac (default: selected Simulator runtime)')
    parser.add_argument('--jobs', type=int, default=3)
    parser.add_argument('--apps', help='Comma-separated existing common app names; default all eight')
    parser.add_argument('--cache-salt', default='', help='Fresh SDK namespace; use the same value for both stages')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--storage', choices=['volume', 'ram'], default='volume')
    parser.add_argument('--memory-gb', type=int,
                        help='Defaults to 28 for RAM, 10 for volumes; RAM state is saved to --output')
    parser.add_argument('--license-profile', choices=['gpl-enabled'], default='gpl-enabled')
    args = parser.parse_args(argv)
    try:
        target = select_profile(args.generation, args.sdk_version, args.target_platform, args.architecture)
    except ValueError as error:
        parser.error(str(error))
    args.application_data_version = args.application_data_version or target['version']
    return parser, args, target


def main():
    parser, args, target = parse_options()
    args.cache_salt = fresh['stage_salt'](args.cache_salt)
    memory = args.memory_gb or (28 if args.storage == 'ram' else 10)
    minimum_memory = 12 if args.storage == 'ram' else 8
    if not 1 <= args.jobs <= 32 or not minimum_memory <= memory <= 128:
        parser.error('Jobs must be 1..32; memory 8..128 GiB (at least 12 for RAM)')
    sdk_version = target['version']
    device = target['platform'] == 'device'
    if device and any([args.host_archive, args.host_manifest, args.sdk50, args.native_sdk_path]):
        parser.error('Device target uses its original ARM SDK; omit Simulator/Snow host inputs')
    if not device and not all([args.host_archive, args.host_manifest]):
        parser.error('Simulator requires recorded --host-archive and --host-manifest')
    if args.sdk43_sha256 is None:
        if device or sdk_version == '4.0':
            parser.error('Device SDKs and Simulator SDK4.0 require an explicit --sdk-sha256')
        args.sdk43_sha256 = 'd1ef27d945f5a24c6482342c2b5683e6aa63b3b8cc926f2d6614a17ffb1319c4'
    if not re.fullmatch('[a-fA-F0-9]{64}', args.sdk43_sha256):
        parser.error('Invalid SDK SHA256')
    if args.generation == 'qt6' and not device and args.sdk50 is None:
        parser.error('Qt6 requires the original --sdk50 in addition to the SDK4.3 runtime inputs')
    for path in [args.native_developer_directory, args.native_sdk_path]:
        if path is not None and not path.startswith('/'):
            parser.error('Native Mac paths must be absolute')
    downloads = args.downloads.resolve()
    sdk43 = args.sdk43.resolve()
    host = args.host_archive.resolve() if args.host_archive else None
    host_manifest = args.host_manifest.resolve() if args.host_manifest else None
    sdk50 = args.sdk50.resolve() if args.sdk50 else None
    for path in [ROOT, downloads, sdk43, host, host_manifest, *([sdk50] if sdk50 else [])]:
        if path is not None and ',' in str(path):
            parser.error('Docker bind paths must not contain commas')
    expected_apps = [name for name in (ROOT / 'tests/expected-apps.txt').read_text().splitlines()
                     if name and not name.startswith('#') and name != 'smoke-runner']
    apps = args.apps.split(',') if args.apps else expected_apps
    if not apps or len(set(apps)) != len(apps) or not set(apps) <= set(expected_apps):
        parser.error('--apps must select distinct common examples')
    spec = importlib.util.spec_from_file_location('ensure_image', ROOT / 'scripts/build/ensure-image.py')
    ensure = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ensure)
    with ensure.build_lock():
        if output('docker', 'ps', '--filter', 'label=' + LABEL, '--format', '{{.Names}}'):
            raise SystemExit('Another iOS build is active')
        archives = {**SHARED_SOURCES, SOURCES[args.generation][0]: SOURCES[args.generation][1]}
        for name, digest in archives.items():
            if sha(downloads / name) != digest:
                parser.error('Missing input or SHA256 mismatch: ' + name)
        host_sha = json.loads(host_manifest.read_text())['archive_sha256'] if host_manifest else None
        if (host and sha(host) != host_sha) or sha(sdk43) != args.sdk43_sha256.lower():
            parser.error('Original SDK or host archive hash mismatch')
        if sdk50 and sha(sdk50) != args.sdk50_sha256.lower():
            parser.error('Original SDK5.0 hash mismatch')
        source = source_identity(ROOT)
        image = output('docker', 'image', 'inspect', '--format', '{{.Id}}', args.image or
                       ('qt4-ios-i386-llvm21:toolchain' if args.generation == 'qt5' else 'qt6-ios-i386-llvm21:toolchain'))
        paths = files_below(ROOT / 'patches/llvm/macos-tiger', ROOT / f'patches/{args.generation}/all',
                            ROOT / f'patches/{args.generation}/ios-legacy-core',
                            ROOT / f'patches/{args.generation}/ios-legacy-gui',
                            ROOT / f'patches/{args.generation}/ios-legacy-modules')
        paths += [ROOT / 'scripts/build/ios-legacy' / name for name in ['run.py', 'state.sh', 'sdk.sh', 'prepare.py', 'manifest.py', 'target.py']]
        paths += [ROOT / 'scripts/build/ios-qt4' / name for name in ['prepare-sdk.sh', 'prepare-sdk.py', 'verify-frontend.sh', 'build-runtime.sh', 'target.sh']]
        if device:
            paths.append(ROOT / 'scripts/build/ios-legacy/build-arm-builtins.sh')
        paths += files_below(ROOT / 'scripts/build/ios-qt4/compat-headers')
        paths += [ROOT / 'scripts/tests/ios-legacy/compiler-driver.sh',
                  ROOT / 'scripts/build/ios-qtcore/build-legacy-tls.sh',
                  ROOT / 'patches/llvm/macos-snow-leopard/01-legacy-darwin-filesystem-and-clocks.patch',
                  ROOT / 'patches/llvm/macos-snow-leopard/03-runtime-emulated-tls.patch',
                  ROOT / 'patches/llvm/ios-legacy/01-legacy-darwin-runtime.patch',
                  ROOT / 'patches/llvm/ios-legacy/03-clang-ios32-empty-vtable.patch',
                  ROOT / 'patches/llvm/ios-legacy/04-ios32-aligned-allocation.patch']
        if args.generation == 'qt6':
            paths += files_below(ROOT / 'patches/qt6/ios')
        else:
            paths += [ROOT / 'patches/qt5/linux-arm64-llvm/02-mapbox-clang21.patch',
                      ROOT / 'patches/qt5/macos-llvm/01-qtscript-use-ceil-helper.patch']
        paths.append(ROOT / 'scripts/build/ios-imageformats.py')
        inputs = {'generation': args.generation, 'sdk_version': sdk_version,
                  'architecture': 'i386', 'archives': archives, 'sdk43_sha256': args.sdk43_sha256.lower(),
                  'sdk50_sha256': args.sdk50_sha256.lower() if sdk50 else None,
                  'host_archive_sha256': host_sha, 'host_manifest_sha256': sha(host_manifest) if host_manifest else None,
                  'image_id': image, 'source': source, 'cache_salt': args.cache_salt,
                  'imageformats': {'tiff': 'bundled', 'webp': 'bundled'}, 'files': ledger(paths)}
        if device:
            # Keep historical Simulator fields and IDs distinct from the
            # original device SDK, which is not an SDK4.3 Simulator provider.
            inputs['sdk43_sha256'] = None
            inputs.update(target_platform='device', architecture=target['architecture'],
                          target=target['triple'], sdk_sha256=args.sdk43_sha256.lower())
        key = fingerprint(inputs)
        inputs['fingerprint'] = key
        destination = (args.output or ROOT / 'artifacts/ios-legacy' / args.generation / key[:24]).resolve()
        if ',' in str(destination):
            parser.error('Docker bind paths must not contain commas')
        destination.mkdir(parents=True, exist_ok=True)
        input_path = destination / 'sdk-inputs.json'
        sdk_recipe_baseline = inputs['files']
        if args.stage == 'examples':
            stored = json.loads(input_path.read_text())
            for field in inputs:
                if field not in {'files', 'fingerprint'}:
                    assert stored[field] == inputs[field], 'SDK input differs: ' + field
            # Earlier recipe manifests included client-only helpers. Validate
            # every actual SDK dependency while preserving their original ID.
            assert all(stored['files'].get(name) == digest for name, digest in sdk_recipe_baseline.items()), 'SDK recipe differs'
            inputs = stored
            key = inputs['fingerprint']
        elif input_path.exists():
            assert json.loads(input_path.read_text()) == inputs
        else:
            input_path.write_text(json.dumps(inputs, indent=2) + '\n')
        app_paths = files_below(ROOT / 'tests', ROOT / 'scripts/run/ios-legacy')
        app_paths += [ROOT / 'scripts/build/ios-legacy' / name for name in ['examples.sh', 'export.py', 'target.py']]
        app_paths += [ROOT / 'scripts/build/ios-qt4/application-entry.cpp']
        app_recipe_baseline = ledger(app_paths)
        kit_volume, sdk_volume = ['longreach-ios-legacy-' + kind + '-' + key[:24] for kind in ['runtime', 'sdk']]
        mounts = [f'type=bind,source={ROOT},target=/repo,readonly',
                  f'type=bind,source={downloads},target=/downloads,readonly',
                  f'type=bind,source={sdk43},target=/inputs/' + ('target-sdk.tar.xz' if device else 'iphonesim-sdk.tar.xz') + ',readonly',
                  f'type=bind,source={input_path},target=/inputs/build-inputs.json,readonly']
        if host:
            mounts += [f'type=bind,source={host},target=/inputs/snow-host-inputs.tar.bz2,readonly',
                       f'type=bind,source={host_manifest},target=/inputs/snow-host-inputs.json,readonly']
        if sdk50:
            mounts += [f'type=bind,source={sdk50},target=/inputs/sdk50.tar.xz,readonly']
        for stage in ['sdk', 'examples'] if args.stage == 'all' else [args.stage]:
            name = 'longreach-ios-legacy-' + stage + '-' + uuid.uuid4().hex[:12]
            export = destination / name
            export.mkdir()
            command = ['docker', 'run', '--name', name, '--label', LABEL + '=1', '--network', 'none',
                       '--cpus', str(args.jobs), '--memory', str(memory) + 'g']
            stage_mounts = list(mounts)
            state_environment = {}
            if args.storage == 'ram':
                # The two limits share the container memory limit; reserve 4 GiB
                # for compilers, linkers and archive buffers outside tmpfs.
                build_size = min(10, (memory - 4) // 2)
                command += ['--tmpfs', f'/build:rw,exec,size={build_size}g',
                            '--tmpfs', f'/work:rw,exec,size={memory - 4 - build_size}g']
                stage_mounts += [f'type=bind,source={export},target=/state']
                if stage == 'examples':
                    receipt = json.loads((destination / 'ram-state.json').read_text())
                    assert receipt['SDK_fingerprint'] == key
                    for kind in ['build', 'work']:
                        state = Path(receipt[kind]['archive'])
                        assert sha(state) == receipt[kind]['sha256'], 'RAM state changed: ' + kind
                        stage_mounts += [f'type=bind,source={state},target=/inputs/{kind}-state.tar.gz,readonly']
                        state_environment['IOS_' + kind.upper() + '_STATE_SHA256'] = receipt[kind]['sha256']
            else:
                stage_mounts += [f'type=volume,source={kit_volume},target=/build' + (',readonly' if stage == 'examples' else ''),
                                 f'type=volume,source={sdk_volume},target=/work' + (',readonly' if stage == 'examples' else '')]
            if stage == 'examples':
                client_path = destination / (name + '-client-inputs.json')
                client_inputs = {'generation': args.generation, 'sdk_fingerprint': key, 'source': source,
                                 'apps': apps, 'files': app_recipe_baseline,
                                 'native_sdk_path': args.native_sdk_path,
                                 'native_developer_directory': args.native_developer_directory,
                                 'application_data_version': args.application_data_version}
                if device:
                    client_inputs = {k: v for k, v in client_inputs.items() if not k.startswith('native_') and k != 'application_data_version'}
                    client_inputs.update(target_platform='device', architecture=target['architecture'])
                with client_path.open('x') as stream:
                    json.dump(client_inputs, stream, indent=2)
                    stream.write('\n')
                workspace = destination / (name + '-apps')
                workspace.mkdir()
                stage_mounts += [f'type=bind,source={workspace},target=/apps',
                                 f'type=bind,source={client_path},target=/inputs/client-inputs.json,readonly']
            for mount in stage_mounts:
                command += ['--mount', mount]
            environment = {'PARALLEL_JOBS': str(args.jobs), 'IOS_SDK_SHA256': args.sdk43_sha256.lower(),
                           'IOS_HOST_SHA256': host_sha or '', 'IOS_SDK_VERSION': sdk_version if device or args.generation == 'qt5' else '4.3',
                           'LONGREACH_SOURCE_HEAD': source['commit'] or 'unknown', **state_environment}
            if device:
                environment.update(IOS_TARGET_PLATFORM='device', IOS_TARGET_ARCH=target['architecture'],
                                   IOS_SDK_ARCHIVE='/inputs/target-sdk.tar.xz')
            else:
                environment.update(IOS_NATIVE_SDK_PATH=args.native_sdk_path or
                                   '/Developer/Platforms/iPhoneSimulator.platform/Developer/SDKs/iPhoneSimulator' + inputs['sdk_version'] + '.sdk',
                                   IOS_NATIVE_DEVELOPER_DIRECTORY=args.native_developer_directory,
                                   IOS_APPLICATION_DATA_VERSION=args.application_data_version)
            for name_env, value in environment.items():
                command += ['--env', name_env + '=' + value]
            command += ['--entrypoint', '/bin/bash', image, '/repo/scripts/build/ios-legacy/' +
                        ('state.sh' if args.storage == 'ram' else stage + '.sh')]
            if args.storage == 'ram':
                command += [stage]
            command += [args.generation]
            if stage == 'examples':
                command += [';'.join(apps)]
            log = destination / (name + '.log')
            print('Running', stage, name, '; log:', log, flush=True)
            with log.open('x') as stream:
                result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT)
            if result.returncode:
                raise SystemExit('Build failed; retained container, workspace, state and log: ' + str(log))
            if source_identity(ROOT) != source:
                raise RuntimeError('Checkout changed during iOS build')
            if ledger(paths) != sdk_recipe_baseline:
                raise SystemExit('SDK recipes changed during build; retained evidence: ' + name)
            if stage == 'examples' and ledger(app_paths) != app_recipe_baseline:
                raise SystemExit('Client sources changed during build; retained evidence: ' + name)
            if stage == 'sdk':
                if args.storage == 'ram':
                    receipt = {'SDK_fingerprint': key}
                    for kind in ['build', 'work']:
                        state = export / (kind + '-state.tar.gz')
                        receipt[kind] = {'archive': str(state), 'sha256': sha(state)}
                    (destination / 'ram-state.json').write_text(json.dumps(receipt, indent=2) + '\n')
                else:
                    for filename in ['sdk-inputs.json', 'sdk-manifest.json', 'sources-prepared.json']:
                        subprocess.run(['docker', 'cp', name + ':/work/' + filename, str(export / filename)], check=True)
            if stage == 'examples':
                shutil.copytree(workspace / 'export', export, dirs_exist_ok=True)
            print('Exported', export, '; retained container:', name, flush=True)
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
