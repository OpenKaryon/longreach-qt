#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Build pinned Qt4 Simulator or unsigned legacy ARM SDKs and the same eight common apps offline."""
from pathlib import Path
import runpy
import argparse, hashlib, importlib.util, json, re, shutil, subprocess, uuid

if not __debug__:
    raise SystemExit('iOS validation requires Python assertions enabled')

ROOT = Path(__file__).resolve().parents[3]
fresh = runpy.run_path(str(ROOT / 'scripts/build/fresh_run.py'))
source_identity = runpy.run_path(str(ROOT / 'scripts/build/source_identity.py'))['source_identity']
LABEL = 'org.openkaryon.longreach-qt.ios-examples'
IOS_LLVM_TARGETS = 'X86;ARM;AArch64'
SOURCES = {
    'openssl-3.5.7.tar.gz': 'a8c0d28a529ca480f9f36cf5792e2cd21984552a3c8e4aa11a24aa31aeac98e8',
    'qt-everywhere-opensource-src-4.8.7.tar.gz': 'e2882295097e47fe089f8ac741a95fef47e0a73a3f3cdf21b56990638f626ea0',
    'llvm-project-21.1.8.src.tar.xz': '4633a23617fa31a3ea51242586ea7fb1da7140e426bd62fc164261fe036aa142'}


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(data)
    return digest.hexdigest()


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def ledger(paths):
    return {p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(set(paths))}


def files_below(*directories):
    return [p for d in directories for p in d.rglob('*')
            if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ['.pyc', '.pyo']]


def run(command, log):
    print('Running', command[0], '; log:', log, flush=True)
    with log.open('x', encoding='utf-8') as stream:
        status = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT).returncode
    if status:
        raise SystemExit('Build failed; original container/workspace/log retained: ' + str(log))


def parse_options(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=['toolchain', 'sdk', 'examples', 'all'], default='all')
    parser.add_argument('--downloads', type=Path, default=ROOT / 'downloads')
    parser.add_argument('--target-platform', choices=['simulator', 'device'], default='simulator')
    parser.add_argument('--architecture', choices=['i386', 'armv6', 'armv7'],
                        help='Default i386 for Simulator, armv7 for unsigned device preparation')
    parser.add_argument('--sdk-version', choices=['3.2', '4.3'], default='4.3',
                        help='Original SDK and matching deployment target; 3.2 remains research')
    parser.add_argument('--sdk-archive', type=Path)
    parser.add_argument('--sdk-sha256')
    parser.add_argument('--host-archive', type=Path)
    parser.add_argument('--host-manifest', type=Path)
    parser.add_argument('--image', default='qt4-ios-i386-llvm21:toolchain')
    parser.add_argument('--jobs', type=int, default=3)
    parser.add_argument('--apps', help='Comma-separated existing common app names; default all eight')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--cache-salt', default='', help='Fresh SDK namespace; keep the same value between stages')
    parser.add_argument('--storage', choices=['volume', 'ram'], default='volume',
                        help='RAM saves checked build state to --output, including failed builds')
    parser.add_argument('--memory-gb', type=int, help='Container limit; defaults to 28 for RAM, 10 for volumes')
    parser.add_argument('--native-sdk-path', help='Absolute original SDK path on the native Mac')
    parser.add_argument('--native-developer-directory', default='/Developer')
    parser.add_argument('--application-data-version', choices=['3.2', '4.0', '4.3', '5.0'],
                        help='Application data directory version on the Mac (default: selected Simulator runtime)')
    parser.add_argument('--license-profile', choices=['gpl-enabled'], default='gpl-enabled')
    args = parser.parse_args(argv)
    args.application_data_version = args.application_data_version or args.sdk_version
    return parser, args


def main():
    parser, args = parse_options()
    args.cache_salt = fresh['stage_salt'](args.cache_salt)
    architecture = args.architecture or ('armv7' if args.target_platform == 'device' else 'i386')
    if (args.target_platform == 'simulator') != (architecture == 'i386'):
        parser.error('Simulator requires i386; unsigned device preparation requires ARMv6/v7')
    memory = args.memory_gb or (28 if args.storage == 'ram' else 10)
    if not 1 <= args.jobs <= 32 or not 8 <= memory <= 128:
        parser.error('Jobs must be 1..32 and memory 8..128 GiB')
    for path in [args.native_sdk_path, args.native_developer_directory]:
        if path is not None and not path.startswith('/'):
            parser.error('Native Mac paths must be absolute')
    downloads = args.downloads.resolve()
    for name, digest in SOURCES.items():
        if not (downloads / name).is_file() or sha(downloads / name) != digest:
            parser.error('Missing input or SHA256 mismatch: ' + name)
    spec = importlib.util.spec_from_file_location('ensure_image', ROOT / 'scripts/build/ensure-image.py')
    ensure = importlib.util.module_from_spec(spec); spec.loader.exec_module(ensure)
    with ensure.build_lock():
        if output('docker', 'ps', '--filter', 'label=' + LABEL, '--format', '{{.Names}}'):
            parser.error('Another iOS build is active')
        if args.stage == 'toolchain':
            def parents():
                return {tag: output('docker', 'image', 'inspect', '--format', '{{.Id}}', tag)
                        for tag in ('longreach-llvm:21.1.8-compiler', 'qt4-macos-i386-llvm21:latest')}
            inputs = parents()
            base = json.dumps(inputs, sort_keys=True) + args.cache_salt
            compiler_files = [ROOT / p for p in [
                'patches/llvm/macos-snow-leopard/02-clang-emulated-tls.patch',
                'patches/llvm/ios-legacy/02-clang-emulated-tls.patch',
                'patches/llvm/ios-legacy/03-clang-ios32-empty-vtable.patch',
                'scripts/build/qt6-llvm-probes/build-compiler.sh']]
            key = hashlib.sha256(base.encode() + IOS_LLVM_TARGETS.encode() + b''.join(p.read_bytes() for p in compiler_files)).hexdigest()
            destination = (args.output or ROOT / 'artifacts/ios-qt4/toolchain').resolve()
            destination.mkdir(parents=True, exist_ok=True)
            run(['docker', 'build', *fresh['build_flags'](), '--network', 'none', '--build-context', 'archives=' + str(downloads),
                 '--build-arg', 'IOS_COMPILER_KEY=' + key, '--build-arg', 'IOS_LLVM_TARGETS=' + IOS_LLVM_TARGETS,
                 '--build-arg', 'PARALLEL_JOBS=' + str(args.jobs),
                 '--target', 'toolchain', '-f', str(ROOT / 'docker/qt4/ios/Dockerfile'), '-t', args.image, str(ROOT)],
                destination / ('build-' + uuid.uuid4().hex + '.log'))
            if parents() != inputs:
                raise RuntimeError('Qt4 iOS toolchain parent image changed during build')
            built = output('docker', 'image', 'inspect', '--format', '{{.Id}}', args.image)
            receipt = dict(image_id=built, base_images=inputs, cache_salt=args.cache_salt, compiler_key=key)
            (destination / ('inputs-' + uuid.uuid4().hex + '.json')).write_text(json.dumps(receipt, indent=2) + '\n')
            print('Toolchain ready:', built)
            return 0
        if not all([args.sdk_archive, args.sdk_sha256]):
            parser.error('SDK/examples require --sdk-archive and --sdk-sha256')
        if args.target_platform == 'simulator' and not all([args.host_archive, args.host_manifest]):
            parser.error('Simulator requires recorded --host-archive and --host-manifest')
        if args.target_platform == 'device' and any([args.host_archive, args.host_manifest]):
            parser.error('Device target uses original ARM SDK providers; omit Snow host inputs')
        if not re.fullmatch('[a-fA-F0-9]{64}', args.sdk_sha256):
            parser.error('Invalid SDK SHA256')
        sdk = args.sdk_archive.resolve()
        host = args.host_archive.resolve() if args.host_archive else None
        host_manifest = args.host_manifest.resolve() if args.host_manifest else None
        host_sha = json.loads(host_manifest.read_text())['archive_sha256'] if host_manifest else None
        if sha(sdk) != args.sdk_sha256.lower() or (host and sha(host) != host_sha):
            parser.error('Original SDK or host archive hash mismatch')
        destination_base = args.output.resolve() if args.output else ROOT / 'artifacts/ios-qt4'
        for path in [ROOT, downloads, sdk, host, host_manifest, destination_base]:
            if path is not None and ',' in str(path):
                parser.error('Docker bind paths must not contain commas')
        expected = [x for x in (ROOT / 'tests/expected-apps.txt').read_text().splitlines()
                    if x and not x.startswith('#') and x != 'smoke-runner']
        apps = args.apps.split(',') if args.apps else expected
        if not apps or len(set(apps)) != len(apps) or not set(apps) <= set(expected):
            parser.error('Invalid common --apps list')
        directory = ROOT / 'scripts/build/ios-qt4'
        recipes = files_below(directory, ROOT / 'patches/qt4/all', ROOT / 'patches/qt4/ios',
                              ROOT / 'patches/llvm/macos-tiger', ROOT / 'scripts/tests/ios-legacy')
        recipes += [ROOT / p for p in [
            'scripts/build/ios-qtcore/build-legacy-tls.sh',
            'patches/qt4/android/04-qpa-qt3support.patch',
            'patches/qt4/macos-tiger-llvm/02-xmlpatterns-background-mask.patch',
            'patches/qt4/macos-tiger-llvm/03-javascriptcore-ceil.patch',
            'patches/llvm/macos-snow-leopard/01-legacy-darwin-filesystem-and-clocks.patch',
            'patches/llvm/macos-snow-leopard/03-runtime-emulated-tls.patch',
            'patches/llvm/ios-legacy/01-legacy-darwin-runtime.patch',
            'patches/llvm/ios-legacy/03-clang-ios32-empty-vtable.patch',
            'patches/llvm/ios-legacy/04-ios32-aligned-allocation.patch']]
        source = source_identity(ROOT)
        image = output('docker', 'image', 'inspect', '--format', '{{.Id}}', args.image)
        baseline = ledger(recipes)
        target = architecture + '-apple-ios' + args.sdk_version + ('-simulator' if args.target_platform == 'simulator' else '')
        inputs = {'target': target, 'sdk_version': args.sdk_version,
                  'target_platform': args.target_platform, 'architecture': architecture,
                  'image_id': image, 'source': source, 'source_archives': SOURCES, 'sdk_sha256': sha(sdk),
                  'host_archive_sha256': host_sha, 'host_manifest_sha256': sha(host_manifest) if host_manifest else None,
                  'cache_salt': args.cache_salt, 'files': baseline}
        key = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
        inputs['fingerprint'] = key
        destination = args.output.resolve() if args.output else destination_base / key[:24]
        destination.mkdir(parents=True, exist_ok=True)
        inputs_path = destination / 'sdk-inputs.json'
        if inputs_path.exists():
            assert json.loads(inputs_path.read_text()) == inputs
        else:
            inputs_path.write_text(json.dumps(inputs, indent=2) + '\n')
        volume = 'longreach-ios4-sdk-' + key[:24]
        mounts = [(ROOT, '/repo'), (downloads, '/downloads'), (sdk, '/inputs/iphonesim-sdk.tar.xz'),
                  (inputs_path, '/inputs/build-inputs.json')]
        if host:
            mounts += [(host, '/inputs/snow-host-inputs.tar.bz2'), (host_manifest, '/inputs/snow-host-inputs.json')]
        client_paths = files_below(ROOT / 'tests', ROOT / 'scripts/run/ios-legacy')
        client_baseline = ledger(client_paths)
        for stage in ['sdk', 'examples'] if args.stage == 'all' else [args.stage]:
            tag = uuid.uuid4().hex[:12]; name = 'longreach-ios4-' + stage + '-' + tag
            export = destination / (stage + '-' + tag); export.mkdir()
            command = ['docker', 'run', '--name', name, '--label', LABEL + '=1', '--network', 'none',
                       '--cpus', str(args.jobs), '--memory', str(memory) + 'g']
            for mount_source, target in mounts:
                command += ['--mount', f'type=bind,source={mount_source},target={target},readonly']
            environment = {'IOS_SDK_SHA256': args.sdk_sha256.lower(), 'IOS_HOST_SHA256': host_sha or '',
                           'IOS_TARGET_PLATFORM': args.target_platform, 'IOS_TARGET_ARCH': architecture,
                           'IOS_SDK_VERSION': args.sdk_version, 'PARALLEL_JOBS': str(args.jobs),
                           'LONGREACH_SOURCE_HEAD': source['commit'] or 'unknown',
                           'IOS_NATIVE_SDK_PATH': args.native_sdk_path or '/Developer/Platforms/iPhoneSimulator.platform/Developer/SDKs/iPhoneSimulator' + args.sdk_version + '.sdk',
                           'IOS_NATIVE_DEVELOPER_DIRECTORY': args.native_developer_directory,
                           'IOS_APPLICATION_DATA_VERSION': args.application_data_version}
            if args.storage == 'ram':
                command += ['--tmpfs', '/build:rw,exec,size=' + str(memory - 4) + 'g',
                            '--mount', f'type=bind,source={export},target=/state']
                if stage == 'examples':
                    receipt = json.loads((destination / 'ram-state.json').read_text())
                    state = Path(receipt['archive'])
                    assert receipt['SDK_fingerprint'] == key and sha(state) == receipt['sha256']
                    command += ['--mount', f'type=bind,source={state},target=/inputs/build-state.tar.gz,readonly']
                    environment['IOS_STATE_SHA256'] = receipt['sha256']
                script = 'state.sh'; arguments = [stage]
            else:
                command += ['--mount', f'type=volume,source={volume},target=/build' + (',readonly' if stage == 'examples' else '')]
                script = stage + '.sh'; arguments = []
            if stage == 'examples':
                workspace = destination / ('apps-' + tag); workspace.mkdir()
                command += ['--mount', f'type=bind,source={workspace},target=/apps']
                (export / 'client-inputs.json').write_text(json.dumps({'SDK_fingerprint': key,
                    'apps': apps, 'files': client_baseline, 'source_head': source['commit'], 'source': source}, indent=2) + '\n')
                arguments += apps
            for name_env, value in environment.items():
                command += ['--env', name_env + '=' + value]
            command += ['--entrypoint', '/bin/bash', image, '/repo/scripts/build/ios-qt4/' + script, *arguments]
            run(command, destination / (stage + '-' + tag + '.log'))
            if source_identity(ROOT) != source:
                raise RuntimeError('Checkout changed during iOS build')
            assert ledger(recipes) == baseline, 'SDK recipes changed during build'
            assert ledger(client_paths) == client_baseline, 'Common app/collector sources changed during build'
            if stage == 'sdk':
                if args.storage == 'ram':
                    state = export / 'build-state.tar.gz'
                    (destination / 'ram-state.json').write_text(json.dumps({'archive': str(state),
                        'sha256': sha(state), 'SDK_fingerprint': key}, indent=2) + '\n')
                else:
                    for path in ['sdk-inputs.json', 'sdk-manifest.json', 'sdk-provider-resolution.json']:
                        subprocess.run(['docker', 'cp', name + ':/build/' + path, str(export / path)], check=True)
            else:
                shutil.copytree(workspace / 'export', export, dirs_exist_ok=True)
            print('Exported', export, '; retained container', name, flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
