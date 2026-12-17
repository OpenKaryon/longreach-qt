# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Offline module metadata and license index fixtures."""
import json
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[2]
manifest = runpy.run_path(str(ROOT / 'scripts/tests/write_manifest.py'))
texts = runpy.run_path(str(ROOT / 'scripts/licenses/check_texts.py'))


class LicenseInventoryTests(unittest.TestCase):
    def test_expression_coverage(self):
        index = json.loads(texts['INDEX'].read_text(encoding='utf-8'))
        texts['verify_texts'](index)
        verify = texts['verify_expression']
        verify('MIT AND (LGPL-2.1-or-later OR Apache-2.0 WITH LLVM-exception)', index)
        verify('LicenseRef-Qt-Commercial OR GPL-3.0-or-later WITH GCC-exception-3.1', index)
        for expression in ['MIT OR Unknown', 'MIT AND (BSL-1.0 OR ISC', 'MIT WITH Unknown',
                           'MIT ISC', 'MIT OR', 'LLVM-exception', 'ISC WITH MIT', 'LicenseRef-Unknown']:
            with self.subTest(expression=expression), self.assertRaises(ValueError):
                verify(expression, index)

    def test_input_paths_and_headers(self):
        data = json.loads(manifest['LINK_INPUTS'].read_text(encoding='utf-8'))
        self.assertFalse(data['link_maps_verified'])
        for route in data['routes']:
            for path in route['recipe']:
                self.assertTrue((ROOT / path).is_file(), path)
            for item in route['inputs']:
                text = (ROOT / item['source']).read_text(encoding='utf-8')
                self.assertIn('SPDX-License-Identifier: ' + item['source_spdx'], text[:180])
                self.assertTrue(item['objects'])
                if item['generated']:
                    self.assertEqual(item['objects'], ['stubs.o', 'resolve.o'])
                    self.assertTrue(item['archives'])

    def test_profile_is_independent_of_application_and_object_review(self):
        binaries = [{'name': name} for name in ('qt-selftest', 'quick-qml-gallery', 'network-gui')]
        def block(profile, qt, image):
            return manifest['license_block'](profile, qt, manifest['DEFAULT_LICENSE_MATRIX'], binaries, image)
        for arch in ('amd64', 'i386', 'arm64'):
            result = block('lgpl-friendly', '5.15.19', f'qt5-linux-{arch}-llvm21-lgpl-friendly')
            self.assertEqual(result['profile_scope'], 'module-selection')
            self.assertFalse(result['linked_objects_verified'])
            self.assertEqual(set(result['recipe_routes_to_review']), {'lucid-xcb', 'lucid-optional', 'linux-wayland'})
            for app in result['applications'].values():
                self.assertEqual(app['potential_module_profile'], 'gpl-enabled')
                self.assertTrue(app['potential_gpl_modules'])
                self.assertNotIn('profile', app)
        result = block('qt4-fixed', '4.8.7', 'qt4-macos-ppc-llvm21')
        self.assertEqual(result['profile_scope'], 'fixed-recipe')
        self.assertEqual(result['recipe_routes_to_review'], ['jaguar-driver'])
        self.assertFalse(result['linked_objects_verified'])
        result = block('commercial-qt', '6.8.5', 'qt6-linux-amd64-llvm21-commercial-qt')
        self.assertEqual(result['recipe_routes_to_review'], ['linux-wayland'])
        self.assertFalse(result['commercial_agreement_verified'])
        for qt, image in [('4.8.7', 'qt4-linux-amd64-llvm21'), ('5.15.19', 'qt5-win-arm64')]:
            with self.assertRaises(ValueError):
                block('lgpl-friendly', qt, image)
