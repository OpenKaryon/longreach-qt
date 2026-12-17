# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Test run scopes with mocked engine inventory and only temporary receipts."""
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
fresh = runpy.run_path(str(ROOT / 'scripts/build/fresh_run.py'))
EMPTY = "Images 0 0 0B\nContainers 0 0 0B\nLocal Volumes 0 0 0B\nBuild Cache 0 0 0B"


class FreshRunTests(unittest.TestCase):
    def test_scopes_and_inconsistent_overrides(self):
        first, second = [fresh['environment']('engine', {}) for _ in range(2)]
        run = first['LONGREACH_FRESH_RUN']
        self.assertNotEqual(run, second['LONGREACH_FRESH_RUN'])
        with patch.dict(os.environ, first, clear=True):
            for key in ('IOS4_CACHE_SALT', 'IOS_CACHE_SALT', 'IOS_LEGACY_CACHE_SALT'):
                self.assertEqual(fresh['stage_salt'](first[key]), run)
            self.assertEqual(fresh['build_flags'](), ['--build-arg=BUILDKIT_CACHE_MOUNT_NS=' + run])
            with self.assertRaises(ValueError):
                fresh['stage_salt']('old')
            with self.assertRaises(ValueError):
                fresh['environment']('engine', first)

    def test_qt6_volume_changes_across_runs(self):
        sdk = runpy.run_path(str(ROOT / 'scripts/build/qt6-llvm-sdk/run.py'))
        keys = []
        for _ in range(2):
            with patch.dict(os.environ, fresh['environment']('engine', {}), clear=True):
                key = sdk['build_input_key']('linux-arm64', 'toolchain', 'image')
                self.assertEqual(key, sdk['build_input_key']('linux-arm64', 'toolchain', 'image'))
                keys.append(key)
        self.assertNotEqual(*keys)

    def test_empty_engine_required(self):
        env = fresh['environment']('engine', {})
        for usage in (EMPTY, '', *(EMPTY.replace(k+' 0', k+' 1') for k in
                                   ('Images', 'Containers', 'Local Volumes', 'Build Cache'))):
            with patch('subprocess.check_output', side_effect=['Driver: docker', 'engine-id', usage]):
                if usage == EMPTY:
                    self.assertEqual(fresh['check_engine'](env), 'engine-id')
                else:
                    with self.assertRaises(ValueError):
                        fresh['check_engine'](env)

    def test_one_run_for_the_whole_sequence(self):
        launch = fresh['launch']
        with tempfile.TemporaryDirectory() as work, patch.dict(os.environ, {}, clear=True), \
                patch.dict(launch.__globals__, ROOT=Path(work), check_engine=lambda env: 'engine-id'), \
                patch('runpy.run_path', return_value={'source_identity': lambda root: {'dirty': False}}), \
                patch('subprocess.run') as child:
            child.return_value.returncode = 0
            self.assertEqual(launch('engine', ['sequence']), 0)
            namespace = child.call_args.kwargs['env']['LONGREACH_FRESH_RUN']
            self.assertIn(namespace, (Path(work) / 'build/fresh-run.json').read_text())
            with self.assertRaisesRegex(ValueError, 'empty local'):
                launch('engine', ['next'])
            child.assert_called_once()
