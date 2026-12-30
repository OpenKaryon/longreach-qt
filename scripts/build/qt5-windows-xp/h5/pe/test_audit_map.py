# SPDX-License-Identifier: GPL-3.0-or-later
"""Small LLD COFF rows, with the same x86 decoration as the real maps."""
import contextlib
import gzip
import io
import json
from pathlib import Path
import tempfile
import unittest

from audit_map import inspect_map, main
from test_audit_pe import fixture


HEADER = """Address  Size     Align Out     In      Symbol
00001000 00000600  4096 .text
00001000 00000040    16         /sys/lib/crt2.o:(.text)
00001000 00000000     0                 mainCRTStartup
"""


def text(member, *symbols):
    rows = f"00001040 00000020     4         {member}:(.text)\n"
    return rows + "".join(f"00001040 00000000     0                 {s}\n" for s in symbols)


def check(body, *, x86=False, xp=False):
    head = HEADER.replace("mainCRTStartup", "_mainCRTStartup") if x86 else HEADER
    return inspect_map(io.StringIO(head + body), 0x14c if x86 else 0x8664,
                       [(0x1000, 0x600)], xp or x86)


class ProviderTests(unittest.TestCase):
    def test_bad_definitions_and_aliases(self):
        names = ("malloc", "calloc", "free", "realloc", "_aligned_malloc", "_aligned_free",
                 "_aligned_offset_realloc", "_beginthreadex", "_endthreadex", "lr_start_thread",
                 "_popen", "_wpopen", "_pclose", "printf", "vfprintf", "fwprintf", "vfwprintf",
                 "sprintf_s", "_vsnprintf", "lr_render", "__ms_fwprintf", "CreateThread")
        for symbol in names:
            with self.subTest(symbol=symbol):
                rows = text("path with spaces/custom.lib(other.obj)", symbol, symbol)
                self.assertEqual(check(rows)["forbidden"], [(symbol, "other.obj")])

    def test_x86_c_and_stdcall(self):
        bad = check(text("x.o", "__aligned_malloc", "_lr_invoke_worker@4",
                         "_fprintf", "_CreateThread@24"), x86=True)
        self.assertEqual({name for name, _ in bad["forbidden"]},
                         {"_aligned_malloc", "lr_invoke_worker", "fprintf", "CreateThread"})

    def test_dead_section_and_live_member(self):
        stripped = text("worker_start.obj")
        self.assertTrue(check(stripped)["forbidden"])
        self.assertFalse(check(stripped.replace("00000020", "00000000"))["forbidden"])

    def test_local_import_pointer(self):
        rows = """00002000 00000010 4096 .rdata
00002000 00000008 8 compat.obj:(.rdata$__imp_malloc)
00002000 00000000 0 __declspec(dllimport) malloc
00002008 00000008 8 compat.obj:(.rdata$__imp_free)
00002008 00000000 0 __imp_free
"""
        bad = inspect_map(io.StringIO(HEADER + rows), 0x8664,
                          [(0x1000, 0x600), (0x2000, 16)], False)
        self.assertEqual(bad["forbidden"], [("free", "compat.obj"), ("malloc", "compat.obj")])

    def test_no_substring_matches(self):
        rows = text("qt.obj", "QString::asprintf(char const*, ...)", "qMallocAligned",
                    "lr_thread_detach", "lr_thread_shutdown", "lr_thread_calendar",
                    "lr_stream_forget", "__mingw_sscanf", ".refptr.__imp_free")
        self.assertEqual(check(rows), {"forbidden": [], "mingw": []})

    def test_mingw_is_reported_by_symbol_and_member(self):
        rows = text("lib64_libmingwex_a-mingw_printf.o", "__mingw_printf")
        rows += text("lib64_libmsvcrt_extra_a-vsprintf_s.o", "vsprintf_s")
        self.assertEqual(len(check(rows)["mingw"]), 2)
        self.assertFalse(check(rows)["forbidden"])
        self.assertTrue(check(text("unknown.obj", "__mingw_printf"))["forbidden"])
        self.assertTrue(check(text("stdio_print.obj", "__mingw_printf"))["forbidden"])

    def test_mingw_owner_must_match_profile(self):
        for name, old, new in (("__mingw_printf", "stdio_mingw_printf.c.o",
                                "lib64_libmingwex_a-mingw_printf.o"),
                               ("__ms_vsnprintf", "stdio_vsnprintf.c.o",
                                "lib64_libmingwex_a-vsnprintf.o")):
            self.assertTrue(check(text(old, name), xp=True)["mingw"])
            self.assertTrue(check(text(new, name))["mingw"])
            self.assertTrue(check(text(old, name))["forbidden"])
            self.assertTrue(check(text(new, name), xp=True)["forbidden"])

    def test_duplicate_symbol_with_different_owners(self):
        rows = text("pngerror.o", "_fprintf") + text("mine.obj", "_fprintf")
        rows += text("stdio_mingw_vfprintf.c.o", "___mingw_vfprintf")
        result = check(rows, x86=True)
        self.assertEqual(result["forbidden"], [("fprintf", "mine.obj")])
        self.assertEqual(len(result["mingw"]), 2)
        self.assertTrue(check(text("pngerror.o", "fprintf"))["forbidden"])

    def test_invalid_or_unrelated_map(self):
        for value in ("", "other format", HEADER.replace("00000600", "00000611"),
                      HEADER.replace("crt2.o", "wrong.o"), HEADER + "truncated\n",
                      HEADER + "garbage fields 0 symbol\n"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                inspect_map(io.StringIO(value), 0x8664, [(0x1000, 0x600)], False)

    def test_pe_import_does_not_hide_static_provider(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            root = Path(tmp)
            exe = root / "probe.exe"
            exe.write_bytes(fixture(x64=True))
            result = root / "audit.json"
            args = ["--json", str(result), str(exe)]
            self.assertEqual(main(args), 1)
            mapping = exe.with_suffix(".map")
            mapping.write_text(HEADER + text("adapter.obj", "malloc"))
            self.assertEqual(main(args), 1)
            self.assertEqual(json.loads(result.read_text())[0]["forbidden"],
                             [["malloc", "adapter.obj"]])
            mapping.unlink()
            with gzip.open(root / "probe.map.gz", "wt") as stream:
                stream.write(HEADER)
            self.assertEqual(main(args), 0)
