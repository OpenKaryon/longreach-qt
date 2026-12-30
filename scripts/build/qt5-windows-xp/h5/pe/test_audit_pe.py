# SPDX-License-Identifier: GPL-3.0-or-later
"""In-memory examples for the static PE audit. No target execution."""

import contextlib
import io
import json
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

from audit_pe import audit, main


def fixture(direct="MSVCRT.DLL", delay=None, *, x64=False, dll=False):
    """One file-backed section with separate import and delay directories."""
    data = bytearray(0x800)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 60, 0x80)
    data[0x80:0x84] = b"PE\0\0"
    machine, size, magic, version, pointer = (
        (0x8664, 240, 0x20B, 6, "Q") if x64 else (0x14C, 224, 0x10B, 5, "I"))
    struct.pack_into("<HH12xHH", data, 0x84, machine, 1, size, 0x2002 if dll else 2)
    opt = 0x98
    struct.pack_into("<H", data, opt, magic)
    struct.pack_into("<HH4xHH", data, opt + 40, version, 1, version, 1)
    struct.pack_into("<I4xH", data, opt + 60, 0x200, 2)
    dirs = opt + size - 128
    struct.pack_into("<I", data, dirs - 4, 16)
    struct.pack_into("<IIII", data, opt + size + 8, 0x600, 0x1000, 0x600, 0x200)
    for index, name, pos in ((1, direct, 0x200), (13, delay, 0x400)):
        if not name:
            continue
        rva = pos - 0x200 + 0x1000
        if index == 1:  # no OriginalFirstThunk, use FirstThunk
            struct.pack_into("<II", data, dirs + 8, rva, 40)
            struct.pack_into("<5I", data, pos, 0, 0, 0, rva + 64, rva + 128)
        else:
            struct.pack_into("<II", data, dirs + 104, rva, 64)
            struct.pack_into("<8I", data, pos, 1, rva + 64, rva + 96,
                             rva + 160, rva + 128, 0, 0, 0)
        data[pos + 64:pos + 64 + len(name)] = name.encode("ascii")
        ordinal = (1 << (63 if x64 else 31)) | 42
        struct.pack_into("<" + pointer * 2, data, pos + 128, rva + 192, ordinal)
        data[pos + 194:pos + 200] = b"malloc"
    return data


class AuditTests(unittest.TestCase):
    def test_import_kinds_and_widths(self):
        for arch in ("i386", "amd64"):
            result = audit(fixture(delay="USER32.dll", x64=arch == "amd64"), arch, "a.exe")
            self.assertEqual(result["errors"], [])
            self.assertEqual(result["imports"], {"msvcrt.dll": ["#42", "malloc"]})
            self.assertEqual(result["delay_imports"], {"user32.dll": ["#42", "malloc"]})

    def test_system_crt_is_mandatory_for_executables(self):
        for delay in (None, "msvcrt.dll"):
            result = audit(fixture("kernel32.dll", delay), "i386", "a.exe")
            self.assertIn("missing direct import of msvcrt.dll", result["errors"])
        self.assertEqual(audit(fixture(None, dll=True), "i386", "a.dll")["errors"], [])
        self.assertTrue(audit(fixture(None, dll=True), "i386", "a.exe")["errors"])

    def test_runtime_families_in_either_table(self):
        for dll in ("MSVCR100.dll", "ucrtbase.dll", "vcruntime140_1.dll", "msvcp140d.dll",
                    "api-ms-win-crt-stdio-l1-1-0.dll", "ext-ms-test.dll", "libgcc_s_sjlj-1.dll",
                    "libstdc++-6.dll", "libwinpthread-1.dll", "libc++.dll", "libunwind.dll",
                    "clang_rt.asan_dynamic-i386.dll", "msvcrtd.dll"):
            with self.subTest(dll=dll):
                normal = audit(fixture(dll, dll=True), "i386", "a.dll")
                delayed = audit(fixture(delay=dll), "i386", "a.exe")
                self.assertEqual(normal["errors"], [f"forbidden direct import: {dll.lower()}"])
                self.assertEqual(delayed["errors"], [f"forbidden delay import: {dll.lower()}"])

    def test_header_contract(self):
        self.assertTrue(audit(fixture(), "amd64", "a.exe")["errors"])
        for offset, value in ((0x84, 0x8664), (0x98 + 40, 6), (0x98 + 50, 2), (0x98 + 68, 1)):
            data = fixture()
            struct.pack_into("<H", data, offset, value)
            self.assertTrue(audit(data, "i386", "a.exe")["errors"])

    def test_incomplete_or_unsupported_delay_imports(self):
        for offset, value in ((0x400, 0), (0x98 + 96 + 104 + 4, 32)):
            data = fixture(delay="kernel32.dll")
            struct.pack_into("<I", data, offset, value)
            with self.assertRaises(ValueError):
                audit(data, "i386", "a.exe")

    def test_xp_x64_does_not_accept_win7(self):
        data = fixture(x64=True)
        self.assertTrue(audit(data, "amd64-xp", "a.exe")["errors"])
        struct.pack_into("<HH4xHH", data, 0x98 + 40, 5, 2, 5, 2)
        self.assertFalse(audit(data, "amd64-xp", "a.exe")["errors"])
        self.assertTrue(audit(data, "amd64", "a.exe")["errors"])

    def test_xp_specific_imports(self):
        for name in (b"wcsnlen", b"strnlen"):
            data = fixture()
            data[0x2c2:0x2c9] = name
            result = audit(data, "i386", "a.exe")
            self.assertIn("msvcrt.dll!" + name.decode(), " ".join(result["errors"]))
        self.assertTrue(audit(fixture(delay="dwmapi.dll"), "i386", "a.exe")["errors"])

    def test_xp_x64_excludes_vista_imports(self):
        for dll in ("msvcrt.dll", "dwmapi.dll"):
            data = fixture(delay=dll, x64=True)
            struct.pack_into("<HH4xHH", data, 0x98 + 40, 5, 2, 5, 2)
            if dll == "msvcrt.dll":
                data[0x2c2:0x2c9] = b"wcsnlen"
            errors = audit(data, "amd64-xp", "a.exe")["errors"]
            self.assertEqual(len(errors), 1)
            self.assertIn(dll, errors[0])

    def test_json_and_exit_status(self):
        out = io.StringIO()
        with patch.object(Path, "read_bytes", side_effect=[b"MZ", fixture()]):
            with contextlib.redirect_stdout(out):
                status = main(["--arch", "i386", "--json", "bad.exe", "good.exe"])
        self.assertEqual(status, 1)
        bad, good = json.loads(out.getvalue())
        self.assertTrue(bad["errors"])
        self.assertFalse(good["errors"])


if __name__ == "__main__":
    unittest.main()
