# SPDX-License-Identifier: GPL-3.0-or-later
"""Check public CRT staging, exports and the independent Qt4 prerequisites."""
import importlib.util
import json
from pathlib import Path
import subprocess
import runpy
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("public_crt", ROOT / "scripts/build/qt5-windows-xp/h5/public-crt.py")
CRT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CRT)


class WindowsCrtRoutes(unittest.TestCase):
    def make(self, target, *args):
        return subprocess.check_output(["make", "-n", target, *args], cwd=ROOT, text=True,
                                       encoding="utf-8", errors="replace")

    def test_crt_lock_is_an_sdk_input_only(self):
        ensure = runpy.run_path(str(ROOT / "scripts/build/ensure-image.py"))
        paths = ensure["context_sources"](
            ROOT / "docker/qt5/windows/Dockerfile", {"XP_ARCH": "i386"}, "sdk")
        self.assertIn("scripts/build/qt5-windows-xp/h5", paths)
        paths = ensure["context_sources"](
            ROOT / "docker/qt6/windows/amd64/Dockerfile", {}, "qt")
        self.assertIn("scripts/build/qt5-windows-xp/h5", paths)
        paths = ensure["context_sources"](
            ROOT / "docker/qt5/windows/Dockerfile-qt4-toolchain", {}, "toolchain")
        self.assertNotIn("scripts/build/qt5-windows-xp/h5", paths)

    def test_openssl_archive_participates_in_toolchain_resume_key(self):
        spec = importlib.util.spec_from_file_location("crt_sdk_run", ROOT / "scripts/build/qt6-llvm-sdk/run.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with patch.object(module, "input_key", side_effect=lambda base, files: files):
            files = module.build_input_key("windows-amd64", "toolchain", "sha256:test")
        self.assertIn(ROOT / "downloads/openssl-3.5.7.tar.gz", files)

    def test_shipped_lock_uses_a_complete_public_revision(self):
        record = json.loads((ROOT / "scripts/build/qt5-windows-xp/h5/crt-source.json").read_text())
        self.assertEqual(CRT.pin(record), record["revision"])
        self.assertEqual(len(record["wcsnlen_sha256"]), 64)

    def test_exact_public_pin_required(self):
        record = {"repository": "https://github.com/OpenKaryon/longreach-crt.git", "revision": "a" * 40}
        self.assertEqual(CRT.pin(record), "a" * 40)
        for value in (None, "", "main", "44e37ea", "a" * 39, "a" * 41):
            with self.subTest(value=value), self.assertRaises(ValueError):
                CRT.pin(dict(record, revision=value))

    def test_private_repository_is_not_the_default(self):
        with self.assertRaises(ValueError):
            CRT.pin(dict(repository="file:///old-lab", revision="a" * 40))

    def test_qt4_retains_legacy_toolchains(self):
        for arch in ("i386", "amd64"):
            text = self.make(f"qt5-win-{arch}-llvm-toolchain")
            lines = [line for line in text.splitlines() if "-f docker/qt5/windows/" in line]
            self.assertEqual(len(lines), 1)
            self.assertIn("Dockerfile-qt4-toolchain", lines[0])
            self.assertIn("--target toolchain", lines[0])
            self.assertNotIn("h5kit", text)
            self.assertNotIn("public-crt", text)

    def test_win95_floor_is_not_xp_or_sse2(self):
        text = (ROOT / "docker/qt4/windows/i386/Dockerfile").read_text()
        self.assertIn("-march=pentium -mno-sse -mno-sse2", text)
        self.assertIn("qt4-win95/prepare-llvm.sh", text)
        self.assertIn("openssl-1.0.2u.tar.gz", text)
        text = self.make("qt4-win-i386")
        self.assertIn('--target "qt5-win-i386-llvm-toolchain"', text)
        self.assertNotIn("Dockerfile-h5", text)

    def test_both_xp_profiles_use_the_new_recipe(self):
        for arch in ("i386", "amd64"):
            text = self.make(f"qt5-win-{arch}")
            own = [line for line in text.splitlines() if f"-t qt5-win-{arch}-llvm21 " in line]
            self.assertEqual(len(own), 1)
            self.assertIn("-f docker/qt5/windows/Dockerfile ", own[0])
            self.assertNotIn("Dockerfile-qt4-toolchain", own[0])
            self.assertIn("mingw-5.0.3.tar.gz", text)
        text = (ROOT / "docker/qt5/windows/Dockerfile").read_text()
        self.assertIn("public-crt.py build", text)
        self.assertIn("git ca-certificates", text)
        self.assertNotIn("COPY --from=xp", text)
        self.assertNotIn("COPY --from=h5kit", text)

    def test_win7_uses_both_crypto_backends_and_manifest_export(self):
        text = (ROOT / "docker/qt6/windows/amd64/Dockerfile").read_text()
        self.assertIn("H5_PREPARE_OPENSSL=1", text)
        self.assertIn("public-crt.py build", text)
        self.assertIn("prepare.sh windows-amd64 --h5", text)
        text = self.make("qt6-win-amd64-smoke")
        self.assertIn("export_suite.py", text)
        self.assertIn("/h5/export-suite.sh", text)
        self.assertIn("--openssl-header /opt/openssl-3/include/openssl/opensslv.h", text)

    def test_lgpl_restriction_is_preserved(self):
        for target in ("qt5-win-i386", "qt6-win-amd64"):
            result = subprocess.run(["make", "-n", target, "LICENSE_PROFILE=lgpl-friendly"],
                                    cwd=ROOT, text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("docker build ", result.stdout)
