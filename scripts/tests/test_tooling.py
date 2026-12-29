# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Lightweight tooling regressions; no Docker, guests, builds or network."""
import importlib.util
import io
import json
import tarfile
import os
import plistlib
import runpy
import shlex
import shutil
import sys
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]


def load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ensure = load('ensure', 'scripts/build/ensure-image.py')
builder = load('builder', 'scripts/build/qt6-build-project.py')
sdk = load('sdk', 'scripts/build/qt6-llvm-sdk/run.py')
runner = load('runner', 'scripts/run/run.py')
forward = load('forward', 'scripts/tests/linux-forward-check.py')


class SourceArchiveTests(unittest.TestCase):
    def test_archive_fingerprint_tracks_resources_but_not_local_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ('scripts/build/input.py', 'tests/assets/icon.png',
                         'build/output', 'downloads/source.tar', 'scripts/__pycache__/cache.pyc'):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'one')
            with patch.object(ensure, 'ROOT', root), patch.object(
                    ensure.subprocess, 'check_output', side_effect=AssertionError('archive must not query parent Git')):
                initial = ensure.fingerprint('config', 'qt6', [])
                for name in ('build/output', 'downloads/source.tar', 'scripts/__pycache__/cache.pyc'):
                    (root / name).write_bytes(b'two')
                self.assertEqual(initial, ensure.fingerprint('config', 'qt6', []))
                (root / 'tests/assets/icon.png').write_bytes(b'new shipped resource')
                self.assertNotEqual(initial, ensure.fingerprint('config', 'qt6', []))
                names = {name for name, _ in ensure.context_files(root, ['scripts', 'tests'])}
                self.assertEqual(names, {'scripts/build/input.py', 'tests/assets/icon.png'})

    def test_git_inventory_still_includes_tracked_deleted_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / '.git').write_text('gitdir: linked-worktree', encoding='utf-8')
            with patch.object(ensure, 'ROOT', root), patch.object(
                    ensure.subprocess, 'check_output', return_value='scripts/build/deleted.py\0'):
                before = ensure.fingerprint('config', 'qt6', [])
                (root / 'scripts/build').mkdir(parents=True)
                (root / 'scripts/build/deleted.py').write_text('restored', encoding='utf-8')
                self.assertNotEqual(before, ensure.fingerprint('config', 'qt6', []))


class DockerInputTests(unittest.TestCase):
    def test_selected_stage_uses_only_its_reachable_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            dockerfile = Path(tmp) / 'Dockerfile'
            dockerfile.write_text(
                "ARG SDK_IMAGE=sdk\n"
                "FROM scratch AS tools\n"
                "COPY compiler /compiler\n"
                "FROM tools AS sdk\n"
                "RUN --mount=type=bind,source=qt.tar,target=/qt.tar ./build.sh\n"
                "FROM ${SDK_IMAGE} AS examples\n"
                "COPY tests /tests\n",
                encoding='utf-8',
            )
            self.assertCountEqual(ensure.context_sources(dockerfile, {}, 'tools'), ['compiler'])
            self.assertCountEqual(ensure.context_sources(dockerfile, {}), ['compiler', 'qt.tar', 'tests'])
            self.assertCountEqual(
                ensure.context_sources(dockerfile, {'SDK_IMAGE': 'qt-sdk:current'}), ['tests'],
            )


class Qt6InputTests(unittest.TestCase):
    @unittest.skipUnless(os.name == 'posix' and shutil.which('sha256sum'), 'requires GNU shell tools')
    def test_qt6_object_directory_tracks_patch_and_source_contents(self):
        text = (ROOT / 'scripts/build/qt6-linux-amd64/build-qt.sh').read_text()
        key = text[text.index('key=$('):text.index('mkdir -p "$build"')]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ('opt/qt-source.sha256', 'tmp/patches-qt6-all/example.patch',
                         'tmp/license-configure-args.sh', 'opt/longreach-llvm/bin/clang-c',
                         'opt/longreach-llvm/bin/clang-cxx', 'opt/llvm-21/bin/clang'):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'original')
            script = root / 'key.sh'
            script.write_text('set -eo pipefail\n' + key.replace('/opt/', './opt/').replace('/tmp/', './tmp/')
                              + 'echo "$build"\n')
            def directory(*args):
                return subprocess.check_output(['bash', 'key.sh', *args], cwd=root)
            original = directory()
            for item in ('tmp/patches-qt6-all/example.patch', 'opt/qt-source.sha256', 'opt/llvm-21/bin/clang'):
                path = root / item
                path.write_bytes(b'changed')
                os.utime(path, (1, 1))
                self.assertNotEqual(directory(), original)
                path.write_bytes(b'original')
                self.assertEqual(directory(), original)
            self.assertNotEqual(directory('image-a'), directory('image-b'))

    def test_build_flags_follow_the_effective_recipe(self):
        def dry_run(command, **kwargs):
            flags = command[-1].split('=', 1)[1]
            return Mock(returncode=0, stdout=f'docker build {flags} -f Dockerfile .\n')

        with tempfile.TemporaryDirectory() as tmp, patch.object(ensure, 'ROOT', Path(tmp).resolve()), \
                patch.object(ensure.subprocess, 'run', side_effect=dry_run):
            (Path(tmp) / 'Dockerfile').write_text('ARG QT_TARGET_INPUTS_IMAGE=deps\nFROM scratch\n')
            def key(flags):
                return ensure.target_inputs('make', 'sdk', ['base'], ensure.Hashes(), flags)[0]
            default = key('')
            self.assertEqual(default, key('--resource=cpu-quota=200000 --build-arg=BUILDKIT_CACHE_MOUNT_NS=fresh'))
            self.assertNotEqual(default, key('--build-arg=QT_TARGET_INPUTS_IMAGE=other'))
            self.assertNotEqual(default, key('--platform linux/arm64'))
            with self.assertRaises(SystemExit):
                key('--build-arg QT_TARGET_INPUTS_IMAGE')

    @unittest.skipUnless(shutil.which('make'), 'requires make')
    def test_qt6_compatibility_tags_are_default_only(self):
        for os_name in ('win', 'macos'):
            name = 'qt6-' + os_name + '-amd64'
            for profile in ('commercial-qt', 'gpl-enabled'):
                with patch.dict(os.environ, LICENSE_PROFILE=profile):
                    lines = ensure.docker_builds('make', name)
                self.assertEqual(name + ':llvm21' in lines[-1], profile == 'gpl-enabled')

    def test_build_labels_and_resume_are_bound_to_the_stage(self):
        target = 'linux-arm64'
        base = 'sha256:' + 'a' * 64
        key = sdk.build_input_key(target, 'toolchain', base)
        state = {'Image': base, 'Id': 'container', 'Config': {'Labels': {}},
                 'State': {'ExitCode': 0, 'OOMKilled': False, 'StartedAt': 'start', 'FinishedAt': 'end'}}
        commits = []

        def docker(*args):
            if args[0] == 'ps':
                return ''
            if args[0] == 'image':
                return base
            if args[0] == 'inspect':
                return json.dumps([state])
            if args[0] == 'commit':
                commits.append(args)
                return 'image-id'
            self.fail(args)

        with tempfile.TemporaryDirectory() as tmp, patch.object(sdk, 'ROOT', Path(tmp)), \
                patch.object(sdk, 'docker', side_effect=docker), patch.object(sdk, 'create_build') as create, \
                patch.object(sdk, 'build_input_key', return_value=key), patch.object(sdk.subprocess, 'run') as run, \
                patch.object(sdk, 'environment', return_value={'PATH': '/bin'}):
            (Path(tmp) / 'build').mkdir()
            row = sdk.stage(target, 'toolchain', Path(tmp), False, False)
            label = f'{sdk.TOOLCHAIN_INPUTS_LABEL}={key}'
            self.assertIn(label, create.call_args.args[1])
            self.assertIn('LABEL ' + label, commits[0])
            self.assertTrue(row['volume'].endswith(key))
            run.reset_mock()
            with patch.object(sdk, 'retained_build', return_value=row['volume']) as retained:
                for labels in ({}, {sdk.TOOLCHAIN_INPUTS_LABEL: 'NM'}, {sdk.TOOLCHAIN_INPUTS_LABEL: 'b'*64}):
                    state['Config']['Labels'] = dict(labels, **{'org.opencontainers.image.revision': 'unknown'})
                    with self.assertRaisesRegex(RuntimeError, 'inputs or volume'):
                        sdk.stage(target, 'toolchain', Path(tmp), False, True)
                state['Config']['Labels'] = {sdk.TOOLCHAIN_INPUTS_LABEL: key}
                with self.assertRaisesRegex(RuntimeError, 'revision changed'):
                    sdk.stage(target, 'toolchain', Path(tmp), False, True)
                state['Config']['Labels']['org.opencontainers.image.revision'] = 'unknown'
                retained.return_value = 'previous-volume'
                with self.assertRaisesRegex(RuntimeError, 'inputs or volume'):
                    sdk.stage(target, 'toolchain', Path(tmp), False, True)
                run.assert_not_called()
                retained.return_value = row['volume']
                sdk.stage(target, 'toolchain', Path(tmp), False, True)
                run.assert_called_once()

    def test_legacy_label_uses_immutable_image_for_qt_volume(self):
        def key(image, label):
            with patch.object(sdk, 'docker', return_value=json.dumps({sdk.TOOLCHAIN_INPUTS_LABEL: label})):
                return sdk.build_input_key('linux-arm64', 'qt', image)
        self.assertNotEqual(key('id-a', 'NM'), key('id-b', 'NM'))
        self.assertEqual(key('id-a', None), key('id-a', 'NM'))
        self.assertNotEqual(key('id-a', 'a'*64), key('id-a', 'b'*64))

    @unittest.skipUnless(shutil.which('make'), 'GNU make required')
    def test_local_archive_cannot_satisfy_default_make_pin(self):
        # Only the download target runs, with a local input in an isolated tree.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for relative in ('Makefile', 'scripts/fetch/fetch.py', 'scripts/fetch/qt6-fetch-source.py',
                             'scripts/fetch/sources.json'):
                (root / relative).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative, root / relative)
            shutil.copytree(ROOT / 'mk', root / 'mk')
            # Avoid evaluating the unrelated Android target inventory.
            (root / 'mk/android.mk').write_text('')
            env = dict(os.environ, QT6_SOURCE='', MAKEFLAGS='', PYTHONDONTWRITEBYTECODE='1')
            def make(*args):
                return subprocess.run(['make', 'PYTHON="' + Path(sys.executable).as_posix() + '"', *args],
                                      cwd=root, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True)
            (root / 'override.tar.xz').write_bytes(b'local archive')
            placed = make('download-qt6', 'QT6_SOURCE=override.tar.xz')
            self.assertEqual(placed.returncode, 0, placed.stderr)
            archive = root / 'downloads/qt-everywhere-src-6.8.5.tar.xz'
            self.assertEqual(archive.read_bytes(), b'local archive')
            for target in ('build-qt6-host', 'qt6-linux-amd64', 'build-qt6-linux-amd64-examples'):
                dry = make('-n', target)
                self.assertEqual(dry.returncode, 0, dry.stderr)
                self.assertIn('qt6-fetch-source.py', dry.stdout.splitlines()[0])
                self.assertIn('--sha256', dry.stdout.splitlines()[0])
            rejected = make('download-qt6')
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn('expected c0537548', rejected.stderr)
            self.assertEqual(archive.read_bytes(), b'local archive')


class DesktopManifestTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('make'), 'GNU make required')
    def test_tls_backend_and_version_pins(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copyfile(ROOT / 'Makefile', root / 'Makefile')
            shutil.copytree(ROOT / 'mk', root / 'mk')
            (root / 'mk/android.mk').write_text('')
            def dry(*args):
                return subprocess.run(['make', '-n', *args], cwd=root, env=dict(os.environ, MAKEFLAGS=''),
                                      stdin=subprocess.DEVNULL, capture_output=True, text=True)
            for image, tls in [('qt5-win-arm64', '--openssl-version none --tls-backend schannel'),
                               ('qt5-macos-arm64', '--openssl-version none --tls-backend securetransport'),
                               ('qt5-linux-amd64-llvm21', '--openssl-header "/opt/openssl-lucid/'),
                               ('qt5-linux-arm64-llvm21', '--openssl-header "/opt/openssl-3/')]:
                result = dry('qt5-extract-tests', 'QT5_IMAGE=' + image)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(tls, result.stdout)
            self.assertIn('--openssl-header /opt/openssl-3/', dry('qt4-win-amd64-smoke').stdout)
            result = dry('qt4-linux-amd64', 'QT4_VERSION=4.8.6')
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('require QT4_VERSION=4.8.7', result.stderr)

    def test_manifest_outside_checkout(self):
        manifest = load('manifest', 'scripts/tests/write_manifest.py')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / '.git').mkdir()
            manifest.ROOT = root / 'export'
            args = ['manifest', '--out', str(manifest.ROOT), '--image', 'example', '--qt-version', '5.15.19',
                    '--openssl-version', 'none', '--tls-backend', 'schannel']
            with patch.object(sys, 'argv', args), patch.object(manifest, 'subprocess') as command:
                self.assertEqual(manifest.main(images={'example': {'image_id': 'sha256:' + 'b'*64}}), 0)
                command.check_output.assert_not_called()
            data = json.loads((manifest.ROOT / 'manifest.json').read_text(encoding='utf-8'))
            self.assertEqual(data['git'], dict(branch=None, commit=None, dirty=None))
            self.assertEqual((data['openssl_version'], data['tls_backend']), ('none', 'schannel'))
            with patch.object(subprocess, 'check_output', return_value='# define OPENSSL_VERSION_STR "3.5.8"'):
                self.assertEqual(manifest.image_openssl_version('sample', '/header'), '3.5.8')

    def test_bundle_minimum_and_executable(self):
        script = str(ROOT / 'scripts/build/qt4-macos/write-bundle.py')
        apps = runner.expected_apps() | {'smoke-runner'}
        self.assertEqual(len(apps), 9)
        with tempfile.TemporaryDirectory() as tmp:
            for minimum in ('10.2', '10.4'):
                for name in apps:
                    bundle = Path(tmp) / minimum / (name + '.app')
                    executable = bundle / 'Contents/MacOS' / name
                    executable.parent.mkdir(parents=True)
                    with patch.dict(os.environ, BUNDLE=str(bundle), TARGET_NAME=name, BUNDLE_MINIMUM_OS=minimum):
                        with self.assertRaises(ValueError):
                            runpy.run_path(script)
                        executable.write_bytes(b'fixture')
                        runpy.run_path(script)
                        info = plistlib.loads((bundle / 'Contents/Info.plist').read_bytes())
                        self.assertEqual(info['LSMinimumSystemVersion'], minimum)
                        self.assertEqual(info['CFBundleExecutable'], name)
                        os.environ['BUNDLE_MINIMUM_OS'] = '10.0'
                        with self.assertRaises(ValueError):
                            runpy.run_path(script)

    @unittest.skipUnless(os.name == 'posix' or os.getenv('TEST_BASH'), 'Set TEST_BASH for Git Bash')
    def test_jaguar_packaging_failures(self):
        script = (ROOT / 'scripts/build/qt4-macos-jaguar/build-suite.sh').read_text(encoding='utf-8')
        function = script[script.index('package_app()'):script.index('bundles=()')]
        tail = script[script.index('if [ "$failures" -eq 0 ]'):]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'demo').write_bytes(b'fixture')
            (root / 'out/bin').mkdir(parents=True)
            for failure in ('python3', 'cp', 'tar', 'mv'):
                fixture = ('python3() { return 0; }\n' + failure + '() { return 1; }\n' +
                           function + 'package_app demo || exit 1\nbundles=(demo.app)\nfailures=0\n' + tail)
                result = subprocess.run([os.environ.get('TEST_BASH', 'bash'), '-c',
                                         fixture.replace('/out/', './out/')], cwd=root)
                self.assertEqual(result.returncode, 1, failure)
                self.assertFalse((root / 'out/qt4-jaguar-ppc-examples.tar.gz').exists())


class ExportTests(unittest.TestCase):
    def setUp(self):
        with patch.object(sys, 'path', [str(ROOT / 'scripts/tests'), *sys.path]):
            self.exporter = load('exporter', 'scripts/tests/export_suite.py')
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / 'tests-demo'
        self.out.mkdir()
        (self.out / 'stale.exe').write_bytes(b'old')
        self.image = 'qt4-linux-i386-llvm21'
        self.profile = 'qt4-fixed'

    def produce(self, command, check):
        self.assertTrue(check)
        stage = Path(command[-2].removesuffix(':/out'))
        folder = stage / 'bin'
        folder.mkdir()
        for name in sorted(self.exporter.expected(self.image, self.profile) | {'qt-selftest-cxx23'}):
            (folder / name).write_bytes(name.encode())
        (stage / 'elf-audit.json').write_text('{}')

    def export(self, produce, inspections=None):
        with patch.object(self.exporter.subprocess, 'run', side_effect=produce), \
                patch.object(self.exporter.write_manifest, 'source_identity', return_value={}), \
                patch.object(self.exporter.write_manifest, 'inspect_image',
                             side_effect=inspections, return_value={'image_id': 'sha256:' + 'b'*64}), \
                patch.multiple(self.exporter.write_manifest.platform, system=lambda: 'Linux',
                               machine=lambda: 'x86', release=lambda: 'test'):
            self.exporter.main([str(self.out), '--qt-version', '4.8.7', '--image', self.image,
                                '--license-profile', self.profile, '--openssl-version', '1.0.2u',
                                '--', 'docker', 'run', '-v', '@EXPORT@:/out', self.image])

    def test_release_limits_survive_image_pinning(self):
        image = 'qt6-linux-amd64-llvm21'
        command = ['docker', 'run', '--rm', '-v', '@EXPORT@:/out', image, 'bash']
        identity = 'sha256:' + 'b'*64
        with patch.object(self.exporter.write_manifest, 'inspect_image', return_value=dict(image_id=identity)), \
                patch.dict(os.environ, {}, clear=True):
            _, standalone = self.exporter.pin_commands(image, [command])
            self.assertEqual(standalone, [command[:-2] + [identity, 'bash']])
            os.environ.update(LONGREACH_FRESH_RUN='a'*32, LONGREACH_BUILDS_COORDINATED='1',
                              LONGREACH_JOB_CPUS='5', LONGREACH_JOB_MEMORY_GB='9')
            _, coordinated = self.exporter.pin_commands(image, [command])
            self.assertEqual(coordinated, [['docker', 'run', '--cpus', '5', '--memory', '9g',
                                            '--rm', '-v', '@EXPORT@:/out', identity, 'bash']])

    def test_tag_changes_during_copy(self):
        receipts = [dict(image_id='sha256:' + letter*64) for letter in 'bc']
        with self.assertRaisesRegex(ValueError, 'image changed during export'):
            self.export(self.produce, receipts)
        self.assertEqual((self.out / 'stale.exe').read_bytes(), b'old')
        self.assertFalse((self.out / 'manifest.json').exists())

    def test_partial_export_preserves_original(self):
        def partial(command, check):
            self.produce(command, check)
            (Path(command[-2].removesuffix(':/out')) / 'bin/qt-selftest').write_bytes(b'')
        for failure, error in ((partial, ValueError), (subprocess.CalledProcessError(1, 'copy'), subprocess.CalledProcessError)):
            with self.assertRaises(error):
                self.export(failure)
            self.assertEqual((self.out / 'stale.exe').read_bytes(), b'old')
            self.assertFalse((self.out / 'manifest.json').exists())

    def test_archive_and_guest_use_the_export_inventory(self):
        self.export(self.produce)
        previous, = self.root.glob('tests-demo.previous-*')
        self.assertEqual((previous / 'stale.exe').read_bytes(), b'old')
        manifest = runner.suite_manifest(self.out / 'bin')
        for stray in ('vmlinuz-2.6.8', 'qemu.log', 'sarge-initramfs.cpio.gz', 'bin/stale.exe'):
            (self.out / stray).write_bytes(b'keep')
        self.exporter.package(self.out)
        archive = self.root / 'tests-demo.tar.gz'
        with tarfile.open(archive) as package:
            names = set(package.getnames())
        apps = self.exporter.expected(self.image, self.profile) | {'qt-selftest-cxx23'}
        self.assertEqual(names, {'bin/' + app for app in apps} | {'manifest.json', 'elf-audit.json'})
        self.assertEqual(runner.suite_path(self.out, manifest), self.out / 'bin')
        for target in ('qt4-win-amd64', 'qt4-linux-amd64', 'qt4-linux-i386'):
            info = dict(manifest, image=target + '-llvm21')
            self.assertEqual(runner.pack(self.out, info)[1], runner.pack(self.out / 'bin', info)[1])
        data, _ = runner.pack(self.out / 'bin', manifest)
        with tarfile.open(fileobj=io.BytesIO(data)) as package:
            self.assertEqual(set(package.getnames()), apps | {'SHA256SUMS'})
        self.assertEqual((self.out / 'bin/stale.exe').read_bytes(), b'keep')
        original = archive.read_bytes()
        (self.out / 'bin/qt-selftest').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            self.exporter.package(self.out)
        with self.assertRaises(ValueError):
            runner.pack(self.out / 'bin', manifest)
        self.assertEqual(archive.read_bytes(), original)

    def test_desktop_payloads(self):
        matrix = load('export_matrix', 'scripts/build/desktop_targets.py')
        for target in matrix.TARGETS:
            if target.startswith('qt4-macos-'):
                continue
            image = matrix.image_of(target, 'gpl-enabled')
            root = self.root / target
            folder = root / 'bin' if matrix.suite_dir(target, 'gpl-enabled').endswith('/bin') else root
            folder.mkdir(parents=True)
            apps = self.exporter.expected(image, 'gpl-enabled')
            if target.startswith('qt4-linux-'):
                apps.add('qt-selftest-cxx23')
                (root / 'elf-audit.json').write_text('{}')
            if target.startswith('qt4-win-'):
                apps.update(('qt-selftest-cxx23', 'cxx23-probe'))
            for name in apps:
                file = folder / (name + '.exe' if '-win-' in target else name)
                if target.startswith('qt6-macos-'):
                    file = folder / (name + '.app') / 'Contents/MacOS' / name
                    file.parent.mkdir(parents=True)
                file.write_bytes(name.encode())
            records = self.exporter.payload(root, image, 'gpl-enabled')
            self.assertEqual({p.stem for p in records if not p.name.endswith('.json')}, apps)

    def test_tiger_and_jaguar_archives(self):
        for tiger in (True, False):
            image = 'qt4-macos-i386-llvm21' if tiger else 'qt4-macos-ppc-llvm21'
            root = self.root / image
            root.mkdir()
            names = ['macho-audit.json', 'macho-audit-strict.json', 'README.txt', 'LICENSE.txt'] if tiger else [
                'qt-selftest-jaguar-strict', 'qtcore-probe', 'qtgui-probe', 'qt-libraries.txt']
            for name in names:
                (root / name).write_bytes(b'metadata')
            suite = 'qt4-tiger-i386-examples.tar.gz' if tiger else 'qt4-jaguar-ppc-examples.tar.gz'
            for filename in ([suite, 'qt4-tiger-i386-strict.tar.gz'] if tiger else [suite]):
                apps = self.exporter.expected(image, self.profile) if filename == suite else {'qt-selftest'}
                with tarfile.open(root / filename, 'w:gz') as archive:
                    for app in apps:
                        archive.add(root / names[0], arcname=f'./{app}.app/Contents/MacOS/{app}')
            self.assertIn(root / suite, self.exporter.payload(root, image, self.profile))
            files = self.exporter.payload(root, image, self.profile)
            manifest = dict(image=image, artifact=dict(files=self.exporter.inventory(root, files)))
            data, sums = runner.pack(root, manifest)
            self.assertTrue(data)
            self.assertIn('  qt-selftest-cxx23', sums)
            self.assertIn('  smoke-runner.app/Contents/MacOS/smoke-runner', sums)
            with tarfile.open(root / suite, 'w:gz'):
                pass
            with self.assertRaises(ValueError):
                self.exporter.payload(root, image, self.profile)
            with self.assertRaisesRegex(ValueError, 'digest mismatch'):
                runner.pack(root, manifest)


class BatchResultTests(unittest.TestCase):
    def setUp(self):
        with patch.object(sys, 'path', [str(ROOT / 'scripts/build'), *sys.path]):
            self.batch = load('test_batch', 'scripts/build/build-all.py')
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = self.batch.ROOT = Path(tmp.name)

    def test_runs_and_exports_are_distinct(self):
        batch = self.batch
        first, one = batch.create_log_dir(None)
        second, two = batch.create_log_dir(None)
        self.assertNotEqual(first, second)
        self.assertNotEqual(one, two)
        with self.assertRaises(FileExistsError):
            batch.create_log_dir(first)
        (first / 'manifest.json').write_text(json.dumps(dict(image='sample', build_attempt=one)))
        self.assertFalse(batch.current_export(first, 'sample', two))
        self.assertFalse(batch.current_export(first, 'other', one))
        self.assertTrue(batch.current_export(first, 'sample', one))

    def test_retry_history_and_summary_failure(self):
        batch = self.batch
        # The scheduler gets a private lock file, fake processes and no access to Docker.
        process = Mock()
        process.run.return_value.returncode = 0
        process.Popen.return_value.poll.side_effect = [1, 0, 0]
        no_op = Mock(return_value=None)
        def fake_lock(stream):
            stream.close()
            return True

        fetch = Mock(try_lock=fake_lock)
        with patch.object(sys, 'path', list(sys.path)), patch.dict(sys.modules, {'fetch': fetch}), \
                patch.multiple(batch, create=True, docker_memory_gb=Mock(return_value=4),
                               contain_self=Mock(return_value=(True, None)), free_memory_gb=no_op,
                               install_stop_handlers=no_op, builds_left=no_op, wait=no_op, prune=no_op,
                               Step=no_op, subprocess=process), patch('builtins.print'):
            for success in (True, False):
                logs = self.root / str(success)
                args = ['build-all', '--yes', '--only', 'qt5-win-i386', '--log-dir', str(logs)]
                with patch.object(sys, 'argv', args):
                    if not success:
                        with patch.object(batch, 'write_report', side_effect=OSError('disk full')):
                            self.assertEqual(batch.main(), 1)
                        self.assertIn('summary incomplete', (logs / 'progress.log').read_text(encoding='utf-8'))
                        continue
                    self.assertEqual(batch.main(), 0)
                    result, = json.loads((logs / 'summary.json').read_text(encoding='utf-8'))
                    history = result['history']
                    self.assertEqual([x['status'] for x in history], ['FAIL', 'PASS'])
                    self.assertNotEqual(history[0]['log'], history[1]['log'])
                    for attempt in history:
                        self.assertTrue((logs / attempt['log']).is_file())
                    self.assertFalse(result['current_export_receipt'])
                    self.assertIsNone(result['artifacts_rebuilt'])


class ConsumerBuildTests(unittest.TestCase):
    def test_nonempty_export_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(builder.subprocess, 'run') as run:
            old = Path(tmp) / 'old.exe'
            old.write_bytes(b'old')
            with self.assertRaises(SystemExit):
                builder.build_project(Path(tmp), Path(tmp), 'win-amd64',
                                      builder.PLATFORM_CONFIG['win-amd64'], 'existing-image')
            run.assert_not_called()
            self.assertEqual(old.read_bytes(), b'old')

    @unittest.skipUnless(sys.platform.startswith('linux'), 'requires an ELF host')
    def test_linux_helper_script_is_not_an_application(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(builder.subprocess, 'run') as run:
            run.return_value.returncode = 0
            builder.build_project(Path(tmp), Path(tmp) / 'out', 'linux-amd64',
                                  builder.PLATFORM_CONFIG['linux-amd64'], 'existing-image')
            line, = [s for s in run.call_args.args[0][-1].splitlines() if '7f454c46' in s]
        command = 'for artifact in "$@"; do\n' + line + '\necho "$artifact"\ndone'
        self.assertEqual(subprocess.check_output(
            ['bash', '-c', command, 'test', __file__, sys.executable], text=True).splitlines(), [sys.executable])

    def test_explicit_jobs_reaches_consumer_build(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(builder.platform, 'system', return_value='Linux'), \
                patch.object(builder.subprocess, 'run') as run:
            run.return_value.returncode = 0
            builder.build_project(Path(tmp), Path(tmp) / 'out', 'linux-amd64',
                                  builder.PLATFORM_CONFIG['linux-amd64'], 'existing-image', jobs=1)
            script = run.call_args.args[0][-1]
            self.assertIn('cmake --build . --parallel 1', script)
            self.assertNotIn('-maxdepth 1', script)
            self.assertIn('7f454c46', script)


class GuestRunnerTests(unittest.TestCase):
    def run_windows(self, direct, starts, report):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = Path(tmp.name)
        base = r'C:\qtkit-run'
        previous = base + r'\smoke-report.txt'
        guest = {previous: b'old successful report'}
        launches = []

        def fake_vmrun(host, command, vmx, *args, check=True):
            code = 0
            if command == 'runProgramInGuest':
                launches.append(args)
                if starts:
                    # The copied runner is in the freshly created directory.
                    directory = next(name for name in created if name != base)
                    guest[directory + r'\smoke-report.txt'] = report
                else:
                    code = 1
            elif command == 'createDirectoryInGuest':
                created.append(args[0])
            elif command == 'copyFileFromGuestToHost':
                if args[0] in guest:
                    Path(args[1]).write_bytes(guest[args[0]])
                else:
                    code = 1
            return subprocess.CompletedProcess([], code, stdout='', stderr='')

        created = []
        host = {'os': 'windows', 'vmx': 'example.vmx', 'user': 'example', 'direct': direct}
        with patch.object(runner, 'password', return_value='example'), patch.object(
                runner, 'suite_files', return_value=[]), patch.object(runner, 'vmrun', side_effect=fake_vmrun):
            if starts:
                runner.run_vmware(host, out, out, '--timeout=10')
                self.assertEqual((out / 'smoke-report.txt').read_bytes(), report)
            else:
                with self.assertRaisesRegex(SystemExit, 'No report from the new VMware run'):
                    runner.run_vmware(host, out, out, '--timeout=10')
                self.assertFalse((out / 'smoke-report.txt').exists())
        self.assertEqual(guest[previous], b'old successful report')
        self.assertEqual(len(created), 2)
        self.assertNotEqual(created[0], created[1])
        self.assertEqual(len(Path(created[1].replace('\\', '/')).name), 8)
        self.assertEqual(len(launches), 1)

    def test_unix_workspace_is_fresh_and_quotes_the_parent(self):
        host = {'dir': "/tmp/Old user's files"}
        first, prepare, enter = runner.guest_workspace(host)
        second, _, _ = runner.guest_workspace(host)
        self.assertNotEqual(first, second)
        self.assertEqual(first.rsplit('/', 1)[0], host['dir'])
        self.assertEqual(shlex.split(prepare)[:10],
                         ['umask', '077', '&&', 'mkdir', '-p', host['dir'], '&&', 'mkdir', first, '&&'])
        self.assertIn('cd ' + shlex.quote(first), enter)
        self.assertIn(first.split('/run-')[-1], prepare)
        self.assertIn('.run-id', enter)
        for directory in ('', '/', '/tmp/../other', 'relative'):
            with self.assertRaises(SystemExit):
                runner.guest_workspace({'dir': directory})

    def test_unix_backends_send_only_to_new_directories(self):
        host = {'target': 'fixture', 'vmx': 'fixture', 'vm': 'example', 'dir': '/tmp/shared files'}
        old_files = {host['dir'] + '/notes.txt': 'keep'}
        for backend in ('ssh', 'vmware', 'virtualbox'):
            with self.subTest(backend=backend), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp)
                calls = []

                def record(*args, **kwargs):
                    command = args[0] if isinstance(args[0], list) else args[1:]
                    calls.append(command)
                    if command[0] == 'copyFileFromGuestToHost':
                        Path(command[-1]).write_text('SHA256_OK' if command[-2].endswith('checksums-result.txt') else '')
                    return subprocess.CompletedProcess(command, 0, stdout=archive, stderr='')

                archive, _ = runner.pack(out)
                with patch.object(runner, 'password', return_value='mock'), \
                        patch.object(runner.subprocess, 'run', side_effect=record), \
                        patch.object(runner, 'vmrun', side_effect=record), \
                        patch.object(runner, 'vbox', side_effect=record):
                    runner.BACKENDS[backend](dict(host), out, out, '--only=qt-selftest')
                prepared = next(c[-1] for c in calls if 'umask 077' in c[-1])
                directory = shlex.split(prepared)[8]
                self.assertTrue(directory.startswith(host['dir'] + '/run-'))
                for command in calls:
                    self.assertNotIn('rm -rf', command[-1])
                    if command[0] in ('copyto', 'copyFileFromHostToGuest'):
                        self.assertEqual(command[-1], directory + '/suite.tar.gz')
                        self.assertNotIn(command[-1], old_files)
                    if 'cd ' in command[-1]:
                        self.assertIn('cd ' + shlex.quote(directory), command[-1])
                        self.assertIn('.run-id', command[-1])

    def test_failed_loader_cannot_reuse_report(self):
        for direct in (False, True):
            with self.subTest(direct=direct):
                self.run_windows(direct, False, b'')

    def test_success_collects_only_the_new_report(self):
        self.run_windows(False, True, b'fresh report')

    def test_virtualbox_credentials_precede_guest_argv(self):
        host = {'vm': 'example', 'user': 'example', '_password': 'example'}
        with patch.object(runner.subprocess, 'run') as run:
            run.return_value.returncode = 0
            runner.vbox(host, 'run', '--exe', '/bin/sh', '--', '/bin/sh', '-c', 'true')
            argv = run.call_args.args[0]
            self.assertLess(argv.index('--username'), argv.index('--'))
            self.assertLess(argv.index('--password'), argv.index('--'))
            self.assertEqual(argv[argv.index('--') + 1:], ['/bin/sh', '-c', 'true'])

    def test_virtualbox_rejects_unsupported_os_before_guest_operations(self):
        with patch.object(runner, 'vbox') as vbox:
            with self.assertRaisesRegex(SystemExit, 'supports Linux'):
                runner.run_virtualbox({'os': 'windows'}, None, None, '')
            vbox.assert_not_called()


class RunResultTests(unittest.TestCase):
    APPS = ('qt-selftest', 'widgets-gallery', 'graphics-gallery', 'quick-qml-gallery',
            'gl-heavy-gallery', 'painting-lab', 'multimedia-lab', 'network-gui')

    def run_result(self, rows, totals, runner_args='', *, exit_code=0, hashes=None, manifest=None, transcript=''):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / 'smoke-report.txt').write_text(transcript + '--- summary ---\n' + '\n'.join(rows) + '\n\n' + totals + '\n')
            if exit_code is not None:
                runner.save_exit(out, exit_code)
            if hashes is None:
                hashes = {name: 'a'*64 for name in (*self.APPS, 'smoke-runner')}
            sums = ''.join(f'{digest}  {name}\n' for name, digest in hashes.items())
            return runner.result(out, Path('tests-qt5-linux-amd64'), sums, 'target', 'guest', 'method',
                                 runner_args, manifest)

    @staticmethod
    def row(app, tag='PASS'):
        suite = {'graphics-gallery': 'graphics', 'quick-qml-gallery': 'quick-qml',
                 'gl-heavy-gallery': 'gl-heavy'}.get(app, app)
        return f'{tag}  {app:<20}  ---- {suite}: 3 passed, 0 failed, 1 skipped ----'

    def test_conflicting_totals_wrong_suite_missing_hash_or_failed_exit(self):
        rows = [self.row(app) for app in self.APPS]
        totals = '8 passed, 0 failed, 0 not built for this platform'
        for change in ('\n0 passed, 8 failed, 0 not built for this platform', '\nFAIL  qt-selftest'):
            self.assertEqual(self.run_result(rows, totals + change)['status'], 'FAIL')
        for code in (None, 1, -9):
            self.assertEqual(self.run_result(rows, totals, exit_code=code)['status'], 'FAIL')
        self.assertEqual(self.run_result(rows, totals, hashes={})['status'], 'FAIL')
        rows[0] = rows[0].replace('---- qt-selftest:', '---- wrong:')
        self.assertEqual(self.run_result(rows, totals)['status'], 'FAIL')

    def test_gallery_requires_render_summary(self):
        totals = '1 passed, 0 failed, 0 not built'
        for app, title in [('quick-qml-gallery', 'quick-qml-gallery-render'), ('gl-heavy-gallery', 'gl-gallery'),
                           ('widgets-gallery', 'widgets-gallery-render-only')]:
            args = '--only=' + app + ' --app-arg=--gallery-selftest'
            self.assertEqual(self.run_result([self.row(app)], totals, args)['status'], 'FAIL')
            rows = [f'PASS  {app}  ---- {title}: 3 passed, 0 failed, 1 skipped ----']
            self.assertEqual(self.run_result(rows, totals, args)['status'], 'FAIL')
            marker = {'quick-qml-gallery': 'qml/gallery-artifact/00', 'gl-heavy-gallery': 'gl-qt3d',
                      'widgets-gallery': 'gallery/save-contact-sheet'}[app]
            log = f'=== {app} --gallery-selftest ===\nPASS: {marker}\n'
            self.assertEqual(self.run_result(rows, totals, args, transcript=log)['status'], 'PASS')

    def test_lgpl_requires_verified_seven_app_linux_profile(self):
        apps = set(self.APPS) - {'gl-heavy-gallery'}
        hashes = {name: 'a'*64 for name in apps | {'smoke-runner'}}
        manifest = {'licensing': {'profile': 'lgpl-friendly'},
                    'artifact': {'binaries': [dict(name=name, sha256=value) for name, value in hashes.items()]}}
        def check(names):
            totals = f'{len(names)} passed, 0 failed, 0 not built'
            return self.run_result([self.row(name) for name in names], totals,
                                   hashes=hashes, manifest=manifest)['status']
        self.assertEqual(check(apps), 'FAIL')
        for target in ('qt5-linux-amd64', 'qt5-linux-i386', 'qt5-linux-arm64', 'qt6-linux-amd64', 'qt6-linux-arm64'):
            manifest['image'] = target + '-llvm21-lgpl-friendly'
            self.assertEqual(check(apps), 'PASS')
            self.assertEqual(check(apps - {'painting-lab'}), 'FAIL')
        hashes['smoke-runner'] = 'b'*64
        self.assertEqual(check(apps), 'FAIL')

    def test_forward_rejects_partial_or_failed_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            def verdict(code=0):
                return forward.summarize('qt4-linux-amd64', 'centos-7', out, code)['status']
            report = out / 'smoke-report.txt'
            valid = '--- summary ---\n' + '\n'.join(self.row(app) for app in self.APPS)
            valid += '\n8 passed, 0 failed, 0 not built for this platform\n'
            report.write_text(valid)
            self.assertEqual(verdict(), 'FAIL')
            (out / 'ldd-missing.txt').write_text('')
            self.assertEqual(verdict(), 'PASS')
            self.assertEqual(verdict(1), 'FAIL')
            for text in ('1 passed, 0 failed, 7 not built for this platform', valid.replace('0 failed, 1 skipped', '9 failed, 1 skipped'),
                         valid.replace('PASS  qt-selftest', 'FAIL  qt-selftest'), valid + valid):
                report.write_text(text)
                self.assertEqual(verdict(), 'FAIL')

    def test_full_report_passes(self):
        doc = self.run_result([self.row(app) for app in self.APPS],
                              '8 passed, 0 failed, 0 not built for this platform')
        self.assertEqual(doc['status'], 'PASS')
        self.assertEqual(doc['missing_applications'], [])

    def test_missing_or_unbuilt_application_fails(self):
        rows = [self.row(app) for app in self.APPS[:-1]]
        rows.append('SKIP  network-gui           not built for this platform')
        doc = self.run_result(rows, '7 passed, 0 failed, 1 not built for this platform')
        self.assertEqual(doc['status'], 'FAIL')
        self.assertEqual(doc['summary']['apps_not_built'], 1)
        self.assertEqual(doc['missing_applications'], ['network-gui'])

    def test_only_run_expects_one_application(self):
        doc = self.run_result([self.row('qt-selftest')], '1 passed, 0 failed, 0 not built for this platform',
                              '--timeout=900 --only=qt-selftest')
        self.assertEqual(doc['status'], 'PASS')

    def test_duplicate_zero_check_or_inconsistent_reports_fail(self):
        rows = [self.row(app) for app in self.APPS]
        for changed in (rows + [rows[0]], [row.replace('3 passed', '0 passed') for row in rows]):
            with self.subTest(rows=changed):
                self.assertEqual(self.run_result(changed, '8 passed, 0 failed, 0 not built')['status'], 'FAIL')
        self.assertEqual(self.run_result(rows, '1 passed, 0 failed, 0 not built')['status'], 'FAIL')

    def test_quoted_only_selection(self):
        doc = self.run_result([self.row('qt-selftest')], '1 passed, 0 failed, 0 not built',
                              '--only="qt-selftest"')
        self.assertEqual(doc['status'], 'PASS')

    def test_checksum_failure_stops_vmware_and_virtualbox_runs(self):
        source = (ROOT / 'scripts/run/run.py').read_text(encoding='utf-8')
        self.assertNotIn('SHA256SUMS > checksums.log 2>&1;', source)


class GuestChecksumTests(unittest.TestCase):
    def check_vmware(self, verdict):
        launched = []
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            def fake_vmrun(host, command, *args, **kwargs):
                if command == 'copyFileFromGuestToHost':
                    if args[-2].endswith('/checksums-result.txt'):
                        Path(args[-1]).write_text(verdict)
                    elif args[-2].endswith('/files.lst'):
                        Path(args[-1]).write_text('')
                if command == 'runScriptInGuest' and './smoke-runner' in args[-1]:
                    launched.append(args[-1])
                return subprocess.CompletedProcess([], 0, '', '')
            with patch.object(runner, 'password', return_value='fixture'), patch.object(runner, 'pack', return_value=(b'fixture', '')), patch.object(runner, 'vmrun', side_effect=fake_vmrun):
                if verdict == 'SHA256_OK':
                    runner.run_vmware({'vmx': 'fixture.vmx'}, out, out, '')
                else:
                    with self.assertRaisesRegex(SystemExit, 'SHA256 verification'):
                        runner.run_vmware({'vmx': 'fixture.vmx'}, out, out, '')
        return launched

    def test_failed_guest_checksums_stop_even_if_tools_return_zero(self):
        self.assertEqual(self.check_vmware('failed'), [])

    def test_confirmed_guest_checksums_allow_launch(self):
        self.assertEqual(len(self.check_vmware('SHA256_OK')), 1)


class ForwardMatrixTests(unittest.TestCase):
    @unittest.skipUnless(os.name == 'posix' or os.getenv('TEST_BASH'), 'Set TEST_BASH for Git Bash')
    def test_dependency_check_fails_closed(self):
        guest = forward.GUEST.format(install='true', apps='demo')
        check = guest[guest.index('mkdir /tmp/run'):guest.index('# By default')]
        for ldd, expected in [('return 1', 4), ('true', 4), ('echo "libxcb => not found"', 4),
                              ('echo "libxcb => /lib/libxcb.so"', 0)]:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / 'in').mkdir()
                (root / 'out').mkdir()
                (root / 'in/demo').write_bytes(b'test')
                fixture = 'ldd() { ' + ldd + '; }\n' + check.replace('/tmp/run', 'run')
                fixture = fixture.replace('/out/', '../out/').replace('/in/', '../in/')
                result = subprocess.run([os.environ.get('TEST_BASH', 'bash'), '-c', fixture], cwd=root)
                self.assertEqual(result.returncode, expected, ldd)

    def test_forward_uses_the_exported_generation(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(forward, 'ROOT', Path(tmp)), \
                patch.object(forward.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, '', '')) as run:
            for target in forward.SUITES:
                old = Path(tmp) / 'artifacts' / ('tests-' + target)
                old.mkdir(parents=True)
                (old / 'smoke-runner').touch()
                with self.assertRaises(FileNotFoundError):
                    forward.run_pair(target, 'centos-7', Path(tmp))
                new = Path(str(old) + '-llvm21')
                if target.startswith('qt4-'):
                    new = new / 'bin'
                new.mkdir(parents=True)
                (new / 'smoke-runner').touch()
                self.assertEqual(forward.run_pair(target, 'centos-7', Path(tmp))['status'], 'FAIL')
                self.assertIn(str(new.resolve()) + ':/in:ro', run.call_args.args[0])
                with self.assertRaises(FileExistsError):
                    forward.run_pair(target, 'centos-7', Path(tmp))

    def test_empty_forward_selection_is_an_error(self):
        with patch.object(sys, 'argv', ['check', '--suite', 'qt4-linux-i386', '--distro', 'arch-latest']), \
                patch('sys.stderr'), self.assertRaises(SystemExit) as result:
            forward.main()
        self.assertEqual(result.exception.code, 2)

    def test_every_supported_pair_has_packages(self):
        count = 0
        for suite in forward.SUITES.values():
            for distro in forward.DISTROS.values():
                if suite[1] == 'i386' and distro[1] == 'arch' or distro[2] < suite[3]:
                    continue
                with self.subTest(arch=suite[1], family=distro[1], kind=suite[2]):
                    self.assertIn('xvfb', forward.install_command(distro[1], suite[1], suite[2]).lower())
                    count += 1
        self.assertGreater(count, 20)


if __name__ == '__main__':
    unittest.main()
