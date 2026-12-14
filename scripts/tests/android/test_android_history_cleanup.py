# SPDX-License-Identifier: GPL-3.0-or-later
"""Retention keeps current inputs and limits only explicitly selected histories."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('history_cleanup', Path(__file__).resolve().parents[2] / 'build/android-api21/cleanup-history.py')
history = importlib.util.module_from_spec(spec)
spec.loader.exec_module(history)


class AndroidHistoryCleanup(unittest.TestCase):
    def test_apk_dry_run_and_apply_keep_latest_and_current(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'example.apk').write_bytes(b'current')
            (root / 'sdk-image-id.txt').write_text('unchanged SDK')
            paths = []
            for i, data in enumerate((b'current', b'old', b'latest')):
                sha = hashlib.sha256(data).hexdigest()
                path = root / 'apk-history' / sha
                path.mkdir(parents=True)
                (path / 'example.apk').write_bytes(data)
                os.utime(path, ns=((i + 1) * 1000000000, (i + 1) * 1000000000))
                paths.append(path)
            preview = history.cleanup(root, 'apk', keep=1)
            self.assertEqual(preview['removed_or_planned'], [paths[1].relative_to(root).as_posix()])
            self.assertTrue(all(p.exists() for p in paths))
            applied = history.cleanup(root, 'apk', keep=1, apply=True)
            self.assertEqual(preview['removed_or_planned'], applied['removed_or_planned'])
            self.assertTrue(paths[0].exists() and paths[2].exists())
            self.assertFalse(paths[1].exists())
            self.assertEqual((root / 'example.apk').read_bytes(), b'current')
            self.assertEqual((root / 'sdk-image-id.txt').read_text(), 'unchanged SDK')

    def test_legacy_referenced_backup_is_retained_and_unknown_files_survive(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            parent = root / 'qt4-android-x86_64'
            active = parent / 'quick'
            active.mkdir(parents=True)
            old = parent / ('quick.legacy-' + '1' * 32)
            removable = parent / ('quick.legacy-' + '2' * 32)
            for path in (old, removable):
                path.mkdir()
                (path / 'configure').write_text('source backup')
            (active / '.longreach-prepared-source.json').write_text(json.dumps({'legacy_archive': str(old)}))
            unknown = root / 'unrelated-backup'
            unknown.mkdir()
            (unknown / 'keep.txt').write_text('keep')
            result = history.cleanup(root, 'legacy', keep=0, apply=True)
            self.assertEqual(result['removed_or_planned'], [removable.relative_to(root).as_posix()])
            self.assertTrue(old.exists() and active.exists() and unknown.exists())

    def test_both_legacy_uuid_apk_name_formats_are_bounded(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            previous = root / 'previous'
            previous.mkdir()
            for i, suffix in enumerate(('1' * 32, '22222222-2222-2222-2222-222222222222')):
                p = previous / ('example-' + suffix + '.apk')
                p.write_bytes(b'old')
                os.utime(p, ns=((i + 1) * 1000000000, (i + 1) * 1000000000))
            (previous / 'notes.txt').write_text('keep')
            result = history.cleanup(root, 'apk', keep=1, apply=True)
            self.assertEqual(len(result['removed_or_planned']), 1)
            self.assertEqual(len(list(previous.glob('*.apk'))), 1)
            self.assertTrue((previous / 'notes.txt').exists())

    def test_tampered_content_history_is_rejected_without_removal(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            path = root / 'previous' / ('a' * 64)
            path.mkdir(parents=True)
            (path / 'example.apk').write_bytes(b'not the recorded hash')
            with self.assertRaisesRegex(ValueError, 'Unverified APK history'):
                history.cleanup(root, 'apk', keep=0, apply=True)
            self.assertTrue(path.exists())


if __name__ == '__main__':
    unittest.main()
