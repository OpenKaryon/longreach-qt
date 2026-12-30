#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check Windows PEs from a static system-CRT build, without loading them.

The pilot expects the OS and subsystem versions set by the selected driver.
This only covers direct and delay imports. It cannot verify dynamic loads,
the source of static objects, or export availability on an actual target.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import struct


PROFILES = {
    # COFF machine, optional-header magic, OS and subsystem version
    "i386": (0x14C, 0x10B, (5, 1)),
    "amd64-xp": (0x8664, 0x20B, (5, 2)),
    "amd64": (0x8664, 0x20B, (6, 1)),
}
SUBSYSTEMS = {2: "gui", 3: "console"}
SYSTEM_CRT = "msvcrt.dll"
# Reject runtime families, including debug and versioned variants. Also
# reject API sets since the pilot must not rely on modern loader contracts.
EXTERNAL_RUNTIME = re.compile(
    r"api-ms-|ext-ms-|msvc[prm]|vcruntime|ucrt|concrt|vcomp|vcamp|vccorlib|"
    r"(?:lib)?(?:gcc|stdc\+\+|supc\+\+|winpthread|pthread|c\+\+|unwind|"
    r"clang_rt|clang-rt|omp|gomp|ssp|atomic|quadmath|asan|ubsan|tsan|lsan)|"
    r"mingw|cygwin|msys-"
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


class Image:
    def __init__(self, data):
        self.data = data
        require(data[:2] == b"MZ", "missing MZ signature")
        pe, = struct.unpack_from("<I", data, 60)
        require(data[pe:pe + 4] == b"PE\0\0", "missing PE signature")
        self.machine, count, size, flags = struct.unpack_from("<HH12xHH", data, pe + 4)
        require(flags & 2, "missing executable-image flag")
        self.kind = "dll" if flags & 0x2000 else "exe"
        opt = pe + 24
        self.magic, = struct.unpack_from("<H", data, opt)
        require(self.magic in (0x10B, 0x20B), "unknown optional-header format")
        self.pointer = struct.Struct("<I" if self.magic == 0x10B else "<Q")
        directories = 96 if self.pointer.size == 4 else 112
        require(directories <= size and opt + size + count * 40 <= len(data),
                "truncated optional header or section table")
        self.os_version = struct.unpack_from("<HH", data, opt + 40)
        self.sub_version = struct.unpack_from("<HH", data, opt + 48)
        self.subsystem, = struct.unpack_from("<H", data, opt + 68)
        self.dir_offset = opt + directories
        self.dir_count, = struct.unpack_from("<I", data, self.dir_offset - 4)
        require(directories + 8 * self.dir_count <= size, "truncated directory table")
        headers, = struct.unpack_from("<I", data, opt + 60)
        self.regions = [(0, headers, 0)]
        self.section_layout = []
        for i in range(count):
            base, raw_size, raw = struct.unpack_from("<III", data, opt + size + 40 * i + 12)
            virtual_size, = struct.unpack_from("<I", data, opt + size + 40 * i + 8)
            self.section_layout.append((base, virtual_size))
            self.regions.append((base, raw_size, raw))

    def region(self, rva, size):
        for base, length, start in self.regions:
            if base <= rva and rva + size <= base + length:
                pos = start + rva - base
                require(pos + size <= len(self.data), "truncated section")
                return pos, min(start + length, len(self.data))
        raise ValueError(f"unmapped RVA {rva:#x}")

    def name(self, rva, skip=0):
        pos, end = self.region(rva, skip + 1)
        pos += skip
        stop = self.data.find(b"\0", pos, end)
        require(stop > pos, "empty or unterminated import name")
        return self.data[pos:stop].decode("ascii")

    def symbols(self, table):
        width = self.pointer.size
        ordinal = 1 << (width * 8 - 1)
        start, end = self.region(table, width)
        names = []
        for pos in range(start, end - width + 1, width):
            value, = self.pointer.unpack_from(self.data, pos)
            if not value:
                require(names, "empty import thunk table")
                return names
            if value & ordinal:
                names.append(f"#{value & 0xFFFF}")
            else:
                names.append(self.name(value, skip=2))  # IMAGE_IMPORT_BY_NAME hint
        raise ValueError("unterminated import thunk table")

    def imports(self, delay=False):
        index = 13 if delay else 1
        if self.dir_count <= index:
            return {}
        rva, size = struct.unpack_from("<II", self.data, self.dir_offset + index * 8)
        if not (rva or size):
            return {}
        require(rva and size, "incomplete import directory")
        start, _ = self.region(rva, size)
        descriptor = struct.Struct("<8I" if delay else "<5I")
        result = {}
        for pos in range(start, start + size - descriptor.size + 1, descriptor.size):
            fields = descriptor.unpack_from(self.data, pos)
            if not any(fields):
                return {dll: sorted(names) for dll, names in result.items()}
            if delay:
                require(fields[0] == 1, "expected RVA-based delay imports")
                name, iat, lookup = fields[1], fields[3], fields[4]
            else:
                name, iat = fields[3], fields[4]
                lookup = fields[0] or iat
            require(name and iat and lookup, "incomplete import descriptor")
            dll = self.name(name).lower()
            require(not any(c in dll for c in "/\\:"), f"expected bare DLL name: {dll}")
            names = self.symbols(lookup)
            self.region(iat, (len(names) + 1) * self.pointer.size)
            result.setdefault(dll, set()).update(names)
        raise ValueError("unterminated import descriptor table")


def audit(data, arch, filename):
    image = Image(data)
    machine, magic, version = PROFILES[arch]
    errors = []
    if (image.machine, image.magic) != (machine, magic):
        errors.append(f"expected {arch} machine and optional-header format")
    if image.os_version != version or image.sub_version != version:
        errors.append(f"expected OS and subsystem {version[0]}.{version[1]}")
    if image.subsystem not in SUBSYSTEMS:
        errors.append("expected Windows GUI or console subsystem")
    suffix = Path(filename).suffix.lower()
    if suffix in (".exe", ".dll") and suffix != "." + image.kind:
        errors.append("file extension disagrees with DLL flag")
    imports = image.imports()
    delayed = image.imports(delay=True)
    if image.kind == "exe" and SYSTEM_CRT not in imports:
        errors.append(f"missing direct import of {SYSTEM_CRT}")
    for kind, table in (("direct", imports), ("delay", delayed)):
        for dll in sorted(table):
            if arch in ("i386", "amd64-xp") and dll == SYSTEM_CRT:
                for name in ("wcsnlen", "strnlen"):
                    if name in table[dll]:
                        errors.append(f"{kind} import unavailable on XP: {dll}!{name}")
            if ((dll != SYSTEM_CRT and EXTERNAL_RUNTIME.match(dll))
                    or (arch in ("i386", "amd64-xp") and dll == "dwmapi.dll")):
                errors.append(f"forbidden {kind} import: {dll}")
    return {
        "file": filename, "kind": image.kind, "sha256": hashlib.sha256(data).hexdigest(),
        "machine": hex(image.machine), "bits": 8 * image.pointer.size,
        "os_version": image.os_version, "subsystem_version": image.sub_version,
        "subsystem": SUBSYSTEMS.get(image.subsystem, image.subsystem),
        "imports": imports, "delay_imports": delayed, "errors": errors,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arch", required=True, choices=PROFILES)
    parser.add_argument("--json", action="store_true", help="include all imported symbols")
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args(argv)
    reports = []
    for path in args.files:
        try:
            report = audit(path.read_bytes(), args.arch, path.name)
        except (OSError, ValueError, struct.error) as exc:
            report = {"file": path.name, "errors": [str(exc)]}
        reports.append(report)
        if not args.json:
            if report["errors"]:
                print("FAIL", path, *report["errors"], sep="  ")
            else:
                print("PASS", path, args.arch, report["subsystem"], report["sha256"],
                      f"direct={len(report['imports'])}", f"delay={len(report['delay_imports'])}",
                      f"msvcrt={len(report['imports'].get(SYSTEM_CRT, []))}")
    if args.json:
        print(json.dumps(reports, sort_keys=True, indent=2))
    return int(any(report["errors"] for report in reports))


if __name__ == "__main__":
    raise SystemExit(main())
