# SPDX-License-Identifier: GPL-3.0-or-later
"""Host metadata serialization and compiler/pin input guards; no SDK build."""
import copy
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('qt6_host_dependencies', ROOT / 'scripts/build/android-api21/host-dependencies.py')
host = importlib.util.module_from_spec(spec); spec.loader.exec_module(host)


def baseline():
    return {'schema_version': 1, 'compiler': {'version': 'clang version 21.1.8',
            'tools': {'clang-21': {'path': '/opt/llvm-21/bin/clang', 'sha256': 'c' * 64}},
            'resource_files': {'lib/clang/21/include/stddef.h': 'd' * 64}},
            'apt_inputs': {'file_sha256': {'sources.list': 'e' * 64},
                           'ubuntu_snapshots': ['20261019T000000Z']}}


class HostDependencies(unittest.TestCase):
    def test_installed_versions_and_architecture_qualifiers_survive_collection(self):
        rows = '\n'.join(name + ':amd64\t2:1.0-fixture\tinstall ok installed' for name in host.PACKAGES)
        with patch.object(host, 'output', return_value=rows) as command:
            result = host.packages()
        self.assertEqual(len(result), 20)
        self.assertEqual(result['openjdk-17-jdk-headless'],
                         {'binary_package': 'openjdk-17-jdk-headless:amd64', 'version': '2:1.0-fixture'})
        self.assertEqual(command.call_args.args[0], 'dpkg-query')
        self.assertIn('libx11-xcb1', command.call_args.args)

    def test_matching_pinned_host_metadata_retains_immutable_image_and_inputs(self):
        original = baseline(); current = copy.deepcopy(original)
        packages = {name: {'version': '1.0'} for name in host.PACKAGES}
        result = host.verify(original, current, packages, 'sha256:' + 'a' * 64)
        self.assertEqual(result['external_image_id'], 'sha256:' + 'a' * 64)
        self.assertEqual(result['compiler'], original['compiler'])
        self.assertEqual(result['apt_inputs']['ubuntu_snapshots'], ['20261019T000000Z'])
        self.assertEqual(result['installed_packages'], packages)
        self.assertEqual(current, original)

    def test_recipe_built_dependencies_do_not_claim_an_external_image(self):
        original = baseline()
        result = host.verify(original, copy.deepcopy(original), {name: {} for name in host.PACKAGES}, '')
        self.assertIsNone(result['external_image_id'])

    def test_qt5_collects_and_binds_its_three_required_host_packages(self):
        names = host.PACKAGES_BY_QT[5]
        self.assertEqual(names, ('git', 'openjdk-17-jdk-headless', 'pkg-config'))
        rows = '\n'.join(name + ':amd64\t1.0-fixture\tinstall ok installed' for name in names)
        with patch.object(host, 'output', return_value=rows) as command:
            installed = host.packages(names)
        result = host.verify(baseline(), baseline(), installed, 'sha256:' + 'a' * 64, names)
        self.assertEqual(result['required_packages'], list(names))
        self.assertEqual(set(result['installed_packages']), set(names))
        self.assertEqual(command.call_args.args[-3:], names)

    # Input rejection and credential-exclusion coverage is run in CI only.
    def test_qt6_still_requires_its_full_graphics_host_dependency_set(self):
        installed = {name: {} for name in host.PACKAGES_BY_QT[5]}
        with self.assertRaisesRegex(ValueError, 'Incomplete installed host dependency set'):
            host.verify(baseline(), baseline(), installed, 'sha256:' + 'a' * 64)

    def test_changed_compiler_resources_are_rejected(self):
        original = baseline(); current = copy.deepcopy(original)
        current['compiler']['resource_files']['lib/clang/21/include/stddef.h'] = 'f' * 64
        with self.assertRaisesRegex(ValueError, 'compiler/resources'):
            host.verify(original, current, {name: {} for name in host.PACKAGES}, 'sha256:' + 'a' * 64)

    def test_changed_apt_configuration_is_rejected(self):
        original = baseline(); current = copy.deepcopy(original)
        current['apt_inputs']['file_sha256']['sources.list'] = 'f' * 64
        with self.assertRaisesRegex(ValueError, 'APT sources/configuration'):
            host.verify(original, current, {name: {} for name in host.PACKAGES}, 'sha256:' + 'a' * 64)

    def test_external_host_cache_cannot_silently_use_unpinned_sources(self):
        original = baseline(); original['apt_inputs']['ubuntu_snapshots'] = []
        with self.assertRaisesRegex(ValueError, 'pinned Ubuntu snapshot'):
            host.verify(original, copy.deepcopy(original), {name: {} for name in host.PACKAGES}, 'sha256:' + 'a' * 64)

    def test_external_image_identity_is_required_for_cached_provider(self):
        original = baseline()
        with self.assertRaisesRegex(ValueError, 'immutable image ID'):
            host.verify(original, copy.deepcopy(original), {name: {} for name in host.PACKAGES}, 'mutable-tag:latest')

    def test_installed_target_sdk_is_not_a_host_dependency_provider(self):
        with patch.object(host.Path, 'glob', return_value=[Path('/opt/qt6-android-x86-llvm')]):
            with self.assertRaisesRegex(ValueError, 'host-only dependency image'):
                host.reject_target_tree()

    def test_apt_authentication_files_and_arbitrary_urls_are_not_serialized(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'sources.list'
            source.write_text('deb https://snapshot.ubuntu.com/ubuntu/20261019T000000Z/ jammy main\n')
            (root / 'auth.conf').write_text('private fixture credential')
            (root / 'auth.conf.d').mkdir()
            (root / 'auth.conf.d/token').write_text('second private fixture credential')
            source_sha = hashlib.sha256(source.read_bytes()).hexdigest()
            result = host.apt_inputs(root)
        self.assertEqual(result, {'ubuntu_snapshots': ['20261019T000000Z'],
                                 'file_sha256': {'sources.list': source_sha}})


if __name__ == '__main__': unittest.main()
