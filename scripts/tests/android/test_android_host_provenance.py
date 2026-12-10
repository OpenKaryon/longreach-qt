# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared target metadata and explicitly requested host attachments; no SDK build."""
import ast
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
HELPER = ROOT / 'scripts/build/android-api21/attach-host-provenance.py'
spec = importlib.util.spec_from_file_location('attach_android_host_provenance', HELPER)
host = importlib.util.module_from_spec(spec); spec.loader.exec_module(host)


class HostProvenance(unittest.TestCase):
    def test_shared_api21_writer_supports_qt5_without_qt6_host_files(self):
        # Execute the production body with only its absolute filesystem roots
        # redirected to a valid small target-only metadata fixture. Reintroducing
        # unconditional Qt6 host files fails this ordinary Qt5 compatibility case.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            values = {
                'ndk/source.properties': b'Pkg.Revision = 27.0.fixture',
                'ndk/toolchains/llvm/prebuilt/linux-x86_64/sysroot/usr/lib/aarch64-linux-android/21/libc.so': b'platform fixture',
                'ndk/sources/android/cpufeatures/cpu-features.h': b'cpu header fixture',
                'opt/longreach-android-api21/sysroot/usr/include/android/api-level.h': b'target header fixture',
                'opt/longreach-android-api21/include/c++/v1/version': b'C++ header fixture',
                'opt/longreach-android-api21/lib/libc++_shared.so': b'target runtime fixture',
                'work/api21/llvm-project-21.1.8.src/compiler-rt/lib/builtins/atomic.c': b'atomic source fixture',
                'repo/scripts/build/android-api21/generic-atomics.sh': b'atomic recipe fixture',
            }
            for name, content in values.items():
                path = root / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(content)
            (root / 'out').mkdir()
            path = ROOT / 'scripts/build/qt6-android/input-provenance.py'
            tree = ast.parse(path.read_text(), filename=str(path))
            class RedirectRoots(ast.NodeTransformer):
                def visit_Call(self, node):
                    self.generic_visit(node)
                    if (isinstance(node.func, ast.Name) and node.func.id == 'Path' and node.args
                            and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)
                            and node.args[0].value.startswith('/')):
                        node.args[0] = ast.copy_location(ast.Constant(str(root / node.args[0].value.lstrip('/'))), node.args[0])
                    return node
            tree = ast.fix_missing_locations(RedirectRoots().visit(tree))
            with patch.dict(os.environ, {'ANDROID_ABI': 'arm64-v8a'}), redirect_stdout(io.StringIO()):
                exec(compile(tree, str(path), 'exec'), {'__name__': '__main__', '__file__': str(path)})
            report = json.loads((root / 'out/platform-input-provenance.json').read_text())
            self.assertEqual(report['abi'], 'arm64-v8a')
            self.assertEqual(report['target'], 'aarch64-linux-android21')
            self.assertEqual(report['libcxx_shared_sha256'], hashlib.sha256(values['opt/longreach-android-api21/lib/libc++_shared.so']).hexdigest())
            self.assertEqual(len(report['ndk_platform_input_hashes']), 2)
            self.assertEqual(len(report['effective_header_sha256']), 1)
            self.assertEqual(len(report['consumer_cxx_header_sha256']), 1)
            self.assertNotIn('host_dependencies', report)
            self.assertNotIn('qt_host_tools_sha256', report)

    def test_generic_host_attachment_preserves_target_fields_without_qt_tools(self):
        with tempfile.TemporaryDirectory() as directory:
            recipe = Path(directory) / 'recipe.py'; recipe.write_bytes(b'host dependency recipe fixture')
            target = {'abi': 'arm64-v8a', 'libcxx_shared_sha256': 'c' * 64}
            dependencies = {'installed_packages': {'git': {'version': '1.0-fixture'}}}
            report = host.attach(target, dependencies, recipe)
            self.assertEqual(report['abi'], target['abi'])
            self.assertEqual(report['libcxx_shared_sha256'], target['libcxx_shared_sha256'])
            self.assertEqual(report['host_dependencies'], dependencies)
            self.assertEqual(report['host_dependencies_recipe_sha256'], hashlib.sha256(recipe.read_bytes()).hexdigest())
            self.assertEqual(report['host_provenance_recipe_sha256'], hashlib.sha256(HELPER.read_bytes()).hexdigest())
            self.assertEqual(target, {'abi': 'arm64-v8a', 'libcxx_shared_sha256': 'c' * 64})
            self.assertNotIn('qt_host_tools_sha256', report)

    def test_qt6_host_tool_bytes_are_recorded_only_when_explicitly_requested(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); (root / 'libexec').mkdir(); (root / 'bin').mkdir()
            (root / 'libexec/moc').write_bytes(b'moc fixture'); (root / 'bin/qsb').write_bytes(b'qsb fixture')
            recipe = root / 'recipe.py'; recipe.write_bytes(b'host recipe fixture')
            report = host.attach({'abi': 'x86'}, {'schema_version': 1}, recipe, root)
            self.assertEqual(report['qt_host_tools_sha256'], {
                'moc': hashlib.sha256(b'moc fixture').hexdigest(),
                'qsb': hashlib.sha256(b'qsb fixture').hexdigest()})


if __name__ == '__main__': unittest.main()
