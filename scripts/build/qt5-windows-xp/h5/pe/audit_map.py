#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check GNU-style LLD COFF maps alongside the H5 PE import audit."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

from audit_pe import Image, require


HEX = re.compile(r"[0-9a-fA-F]+")
# These functions belong to the system CRT. A local definition can coexist
# with a perfectly valid msvcrt import elsewhere in the same executable.
FORBIDDEN = re.compile(
    r"(?:lr_)?(?:_?(?:malloc|calloc|realloc|recalloc|free|aligned_(?:offset_)?"
    r"(?:malloc|realloc|recalloc|free|msize)|w?popen|pclose|(?:begin|end)thread(?:ex)?)"
    r"|(?:__ms_|_)?v?(?:f|s|sn|as)?w?printf(?:_s)?(?:_l)?)"
    r"|lr_(?:start_thread|invoke_worker|render)|(?:CreateThread|ExitThread|TerminateThread)"
)
MINGW_PRINT = re.compile(r"__mingw_(?:v?(?:f|s|sn|as)?w?printf|w?pformat)")
# These members themselves implement excluded functionality. Also catch
# live sections with local names or no symbols after garbage collection.
EXCLUDED_MEMBERS = {
    "aligned.obj", "stdio_print.obj", "stdio_wprint.obj", "worker_start.obj",
    "thread_iat.obj", "pipe_iat.obj",
}
# Qt5 XP's MinGW 5 header emits local C99 forwarding functions in consumers.
# Inventory these separately. Never exempt the same names in a CRT object.
HEADER_WRAPPERS = {
    "fprintf": {"pngerror.o"},
    "snprintf": {"system_error.cpp.obj", "bdf.o", "jerror.o", "tif_codec.o",
                 "tif_dirinfo.o", "tif_getimage.o"},
}


def classify(symbol, member, xp):
    if MINGW_PRINT.fullmatch(symbol):
        # Both XP's source-based build and MinGW 13's archive naming scheme.
        stem = symbol[2:]
        expected = f"stdio_{stem}.c.o" if xp else f"lib64_libmingwex_a-{stem}.o"
        return "mingw" if member == expected else "forbidden"
    if not FORBIDDEN.fullmatch(symbol):
        return None
    if (not xp and symbol in {"sprintf_s", "vsprintf_s"}
            and member == f"lib64_libmsvcrt_extra_a-{symbol}.o"):
        return "mingw"
    if xp and member in HEADER_WRAPPERS.get(symbol, ()):
        return "mingw"
    if symbol == "__ms_vsnprintf":
        expected = "stdio_vsnprintf.c.o" if xp else "lib64_libmingwex_a-vsnprintf.o"
        return "mingw" if member == expected else "forbidden"
    return "forbidden"


def inspect_map(lines, machine, layout, xp):
    require(next(lines, "").split() == "Address Size Align Out In Symbol".split(),
            "expected LLD COFF map header")
    i386 = machine == 0x14c
    require(i386 or machine == 0x8664, "expected i386 or amd64")
    found = {"forbidden": set(), "mingw": set()}
    sections = []
    output = member = ""
    startup = False
    for number, line in enumerate(lines, 2):
        fields = line.split(None, 3)
        if not fields:
            continue
        if len(fields) != 4:
            raise ValueError(f"invalid map row {number}")
        address, size, align, value = fields
        if not align.isdecimal() or not HEX.fullmatch(address) or not HEX.fullmatch(size):
            raise ValueError(f"invalid numeric field at row {number}")
        value = value.rstrip()
        if align != "0":
            if value.startswith(".") and ":(" not in value:
                sections.append((int(address, 16), int(size, 16)))
                output, member = value, ""
                continue
            obj, sep, section = value.partition(":(")
            if not sep or not section.endswith(")") or not output:
                raise ValueError(f"invalid input section at row {number}")
            member = obj.replace("\\", "/").rsplit("/", 1)[-1]
            if member.endswith(")"):
                member = member.rsplit("(", 1)[-1][:-1]
            if output == ".text" and member in EXCLUDED_MEMBERS and int(size, 16):
                found["forbidden"].add(("[code]", member))
            continue
        if output not in (".text", ".rdata", ".data") or not member:
            continue
        # A local data definition of __imp_* can redirect calls to an
        # adapter. Imported thunks and .refptr references are not providers.
        if output != ".text":
            if value.startswith("__declspec(dllimport) "):
                value = value.split(" ", 1)[1]
            elif value.startswith("__imp_"):
                value = value[6:]
            else:
                continue
        if not value or len(value) > 60 or " " in value:
            continue
        if i386:
            value = value.removeprefix("_").split("@", 1)[0]
        if value == "mainCRTStartup" and member == "crt2.o" and output == ".text":
            startup = True
        kind = classify(value, member, xp)
        if kind:
            found[kind].add((value, member))
    require(sections == layout, "map sections do not match PE addresses and sizes")
    require(startup, "missing mainCRTStartup from crt2.o")
    return {key: sorted(items) for key, items in found.items()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map-dir", type=Path, help="default: next to each executable")
    parser.add_argument("--json", type=Path, help="save providers and PE hashes even on failure")
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args(argv)
    reports = []
    failed = False
    for exe in args.files:
        path = (args.map_dir or exe.parent) / (exe.stem + ".map")
        if not path.exists() and path.with_suffix(".map.gz").exists():
            path = path.with_suffix(".map.gz")
        report = {"file": exe.name, "map": path.name}
        reports.append(report)
        try:
            image = Image(exe.read_bytes())
            report["sha256"] = hashlib.sha256(image.data).hexdigest()
            reader = gzip.open if path.suffix == ".gz" else open
            with reader(path, "rt", encoding="utf-8", errors="replace") as stream:
                report.update(inspect_map(stream, image.machine, image.section_layout,
                                          image.os_version[0] == 5))
            status = "FAIL" if report["forbidden"] else "PASS"
            failed |= bool(report["forbidden"])
            print(status, exe.name, "forbidden:", len(report["forbidden"]),
                  "MinGW:", len(report["mingw"]))
            for kind in ("forbidden", "mingw"):
                for name, owner in report[kind]:
                    print(f"  {kind}: {name} in {owner}")
        except (ValueError, OSError, EOFError, struct.error) as error:
            failed = True
            report["error"] = str(error)
            print("FAIL", exe.name, error, file=sys.stderr)
    if args.json:
        args.json.write_text(json.dumps(reports, indent=2) + "\n", encoding="utf-8")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
