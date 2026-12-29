# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Offline ARM64 header and dependency fixtures."""
import importlib.util
from pathlib import Path
import struct
import unittest

spec = importlib.util.spec_from_file_location('arm64_apps', Path(__file__).parents[1] / 'audit/arm64_apps.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def pe(machine=0xaa64, subsystem=6, library=b'kernel32.dll'):
    data = bytearray(1024)
    data[:2] = b'MZ'
    struct.pack_into('<I', data, 60, 64)
    struct.pack_into('<4sHH12xHH', data, 64, b'PE', machine, 1, 240, 2)
    struct.pack_into('<H', data, 88, 0x20b)
    struct.pack_into('<HH4xHH', data, 128, 6, 0, subsystem, 0)
    struct.pack_into('<I', data, 196, 16)
    struct.pack_into('<II', data, 208, 4096, 40)
    struct.pack_into('<III', data, 340, 4096, 512, 512)
    struct.pack_into('<I', data, 524, 4096 + 64)
    data[576:576+len(library)] = library
    return data


def macho(cpu=0x100000c, version=11, library=b'/usr/lib/libSystem.B.dylib'):
    header = struct.pack('<8I', 0xfeedfacf, cpu, 0, 2, 2, 88, 0, 0)
    target = struct.pack('<6I', 0x32, 24, 1, version << 16, 0, 0)
    return header + target + struct.pack('<6I40s', 0xc, 64, 24, 0, 0, 0, library)


class ArmTests(unittest.TestCase):
    def test_windows(self):
        for version in (6, 10):
            self.assertEqual(audit.inspect(pe(subsystem=version), True)[1], ['kernel32.dll'])
        for data in (pe(machine=0x8664), pe(subsystem=11), pe(library=b'libunwind.dll')):
            with self.assertRaises(ValueError):
                audit.inspect(data, True)

    def test_macos(self):
        self.assertIn('11.0', audit.inspect(macho(), False)[0])
        for data in (macho(cpu=0x1000007), macho(version=12), macho(library=b'@rpath/QtCore')):
            with self.assertRaises(ValueError):
                audit.inspect(data, False)
