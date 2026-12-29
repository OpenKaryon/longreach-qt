# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Offline checks for paired Android packages."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[3]
with patch.object(sys, 'path', [str(ROOT / 'scripts/build'), *sys.path]):
    import android_pair as pair


class PackagingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / 'base'
        self.alt = pair.sibling_of(self.root)
        self.target = pair.TARGETS['qt5-android-amd64']
        self.root.mkdir()
        self.write(self.root)
        self.alt.mkdir()
        self.write(self.alt)

    @staticmethod
    def write(directory, so=b'library', abi='x86_64'):
        with zipfile.ZipFile(directory / 'a.apk', 'w') as archive:
            archive.writestr('AndroidManifest.xml', directory.name)
            archive.writestr(f'lib/{abi}/libapp.so', so)

    @staticmethod
    def inspect(root, target, sdk, level):
        return dict(generation='same', sdk_image_id='image', examples_manifest_sha256='hash',
                    files={'a.apk': pair.common.digest(root / 'a.apk')}, signing_inputs=str(level)), {'jdk': '1'}

    def test_controlled_copy(self):
        names = ['sdk-image-id.txt', 'examples-sdk-image-id.txt', 'examples-manifest.json', 'native/app.so']
        for name in names:
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b'input')
        out = self.root.parent / 'new'
        pair.copy_inputs(self.root, out, {'files': {'native/app.so': 'hash'}})
        self.assertEqual({p.relative_to(out).as_posix() for p in out.rglob('*') if p.is_file()}, set(names))
        with self.assertRaises(FileExistsError):
            pair.copy_inputs(self.root, out, {'files': {}})

    def test_existing_generation_preserved(self):
        with patch.object(pair.subprocess, 'run') as command:
            with self.assertRaisesRegex(ValueError, 'Preserving'):
                pair.package(self.root, self.target, None, 'pwsh')
            command.assert_not_called()

    def test_failure_leaves_retry_path_free(self):
        root = self.root.parent / 'retry'
        root.mkdir()
        sibling = pair.sibling_of(root)
        with patch.object(pair, 'inspect'), patch.object(pair, 'inputs'), \
                patch.object(pair, 'copy_inputs', side_effect=lambda src, out, meta: out.mkdir()), \
                patch.object(pair, 'compare', return_value={'verified': True}), \
                patch.object(pair.subprocess, 'run', side_effect=[RuntimeError('interrupted'), None]):
            with self.assertRaisesRegex(RuntimeError, 'interrupted'):
                pair.package(root, self.target, None, 'pwsh')
            self.assertFalse(sibling.exists())
            partial, = root.parent.glob(sibling.name + '.partial-*')
            pair.package(root, self.target, None, 'pwsh')
            self.assertTrue(partial.is_dir())
            self.assertEqual(pair.common.read_json(sibling / 'apk-pair.json'), {'verified': True})

    def test_pair_recheck_and_native_identity(self):
        with patch.object(pair, 'inspect', self.inspect):
            result = pair.compare(self.root, self.alt, self.target, None)
            self.assertNotEqual(result['target21']['files'], result['target24']['files'])
            self.assertFalse(result['same_signing_inputs'])
            pair.common.write_json(self.alt / 'apk-pair.json', result)
            self.assertEqual(pair.verify(self.root, self.target, None), result)
            with zipfile.ZipFile(self.alt / 'a.apk', 'a') as archive:
                archive.writestr('asset', b'changed')
            with self.assertRaisesRegex(ValueError, 'Stale'):
                pair.verify(self.root, self.target, None)
            self.write(self.alt, b'different')
            with self.assertRaisesRegex(ValueError, 'Native bytes'):
                pair.compare(self.root, self.alt, self.target, None)
            self.write(self.alt, abi='x86')
            with self.assertRaisesRegex(ValueError, 'library'):
                pair.compare(self.root, self.alt, self.target, None)

    def test_mixed_generations_and_partial_sets(self):
        left = self.inspect(self.root, self.target, None, 21)
        for key in ('generation', 'files', 'sdk_image_id', 'examples_manifest_sha256', 'tool'):
            right, tools = self.inspect(self.alt, self.target, None, 24)
            if key == 'tool':
                tools['jdk'] = '2'
            else:
                right[key] = {} if key == 'files' else 'changed'
            with patch.object(pair, 'inspect', side_effect=[left, (right, tools)]):
                with self.assertRaises(ValueError):
                    pair.compare(self.root, self.alt, self.target, None)


if __name__ == '__main__':
    unittest.main()
