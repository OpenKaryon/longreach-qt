# SPDX-License-Identifier: GPL-3.0-or-later
"""Run the CLI against both TLS layouts and an unexpected stack helper."""
from pathlib import Path
import subprocess
import sys
import os
import tempfile
import unittest

CHECK = Path(__file__).resolve().parents[1] / "check-thread.py"


class StackProbeTests(unittest.TestCase):
    def check_profile(self, profile):
        x86 = profile == "xp-x86"
        win7 = profile == "win7-x64-mingw13"
        width = 4 if x86 else 8
        minor = 1 if x86 or win7 else 2
        major = 6 if win7 else 5
        machine = "I386" if x86 else "AMD64"
        stack, forbidden = ("__alloca", "___chkstk_ms") if x86 else ("___chkstk_ms", "__alloca")
        tls = "lib64_libmingw32_a-tlssup.o" if win7 else "tlssup.o"
        callbacks = [("A", tls), ("B", "lib64_libmingw32_a-tls_atexit.o"), ("C", tls), ("D", tls), ("Z", tls)] if win7 else [
            ("A", tls), ("C", tls), ("D", tls), ("E", "cxa_thread_atexit.cpp.obj"), ("F", "thread.c.o"), ("Z", tls)]
        names = {"__tls_start": 0x100, "__tls_end": 0x110, "__tls_used": 0x200,
                 "__tls_index": 0x300, "___xl_a": 0x400}
        mapping = "".join(f"{rva:08x} 0 0 {name if x86 else name[1:]}\n" for name, rva in names.items())
        mapping += f"00000100 00000010 4 payload.o:(.tls$A)\n00000110 {width:08x} 4 {tls}:(.tls$ZZZ)\n"
        mapping += "".join(f"{0x400+width*i:08x} {width:08x} {width} {obj}:(.CRT$XL{key})\n" for i, (key, obj) in enumerate(callbacks))
        pe = f"Machine: IMAGE_FILE_MACHINE_{machine} (1)\nImageBase: 0x400000\n"
        for key in ("OperatingSystem", "Subsystem"):
            pe += f"Major{key}Version: {major}\nMinor{key}Version: {minor}\n"
        for key, rva in {"StartAddressOfRawData":0x100, "EndAddressOfRawData":0x110, "AddressOfIndex":0x300, "AddressOfCallBacks":0x400+width}.items():
            pe += f"{key}: {0x400000+rva:#x}\n"
        cpu = "i386" if x86 else "x86_64"
        trace = f"libclang_rt.builtins-{cpu}.a(chkstk.S.obj) for {stack}\nlibmingw32.a({tls}) for tls\nlibwinpthread.a(thread.c.o) for thread\n"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"smoke.map").write_text(mapping)
            (root/"smoke.pe").write_text(pe)
            args = [sys.executable, "-B", str(CHECK), str(root/"smoke.map"), str(root/"smoke.pe"), str(root/"trace")]
            env = dict(os.environ, H5_PROFILE=profile)
            (root/"trace").write_text(trace)
            result = subprocess.run(args, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            # Ordinary substrings are harmless. A standalone wrong helper fails.
            (root/"trace").write_text(trace + "prefix" + forbidden + "suffix\n")
            self.assertEqual(subprocess.run(args, env=env, capture_output=True).returncode, 0)
            (root/"trace").write_text(trace + forbidden + "\n")
            result = subprocess.run(args, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("unexpected stack helper: " + forbidden, result.stderr)

    def test_xp_i386(self):
        self.check_profile("xp-x86")

    def test_xp_amd64(self):
        self.check_profile("xp-x64")

    def test_win7_amd64(self):
        self.check_profile("win7-x64-mingw13")
