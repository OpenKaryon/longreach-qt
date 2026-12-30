#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check a Windows C++ thread probe using GNU LLD map, llvm-readobj and LLD trace."""
import os
import re
import sys
from pathlib import Path

if len(sys.argv) != 4:
    sys.exit("usage: check-thread.py THREAD.map THREAD.pe THREAD.trace")
mapping, pe, trace = (Path(f).read_text(encoding="utf-8", errors="replace") for f in sys.argv[1:])


def require(condition, message):
    if not condition:
        sys.exit(message)


def pe_value(key):
    found = re.findall(r"^\s*" + key + r": (0x[\da-fA-F]+|\d+)\b", pe, re.M)
    require(len(found) == 1, "missing or ambiguous PE field: " + key)
    return int(found[0], 0)


profile = os.environ.get("H5_PROFILE", "xp-x86")
machine, version, width = {
    "xp-x86": ("I386", (5, 1), 4),
    "xp-x64": ("AMD64", (5, 2), 8),
    "win7-x64-mingw13": ("AMD64", (6, 1), 8),
}[profile]
win7 = profile == "win7-x64-mingw13"


def rva(name):
    if width == 8:
        name = name[1:]  # x64 COFF does not add the i386 leading underscore
    addresses = set(re.findall(r"^\s*([\da-fA-F]+)\s+\S+\s+\S+\s+" + re.escape(name) + r"\s*$", mapping, re.M))
    require(len(addresses) == 1, "missing or ambiguous map symbol: " + name)
    return int(addresses.pop(), 16)


require("Machine: IMAGE_FILE_MACHINE_" + machine in pe, "unexpected PE machine")
for key in ("OperatingSystem", "Subsystem"):
    require((pe_value("Major" + key + "Version"), pe_value("Minor" + key + "Version")) == version,
            "expected PE " + key + " for " + profile)
base = pe_value("ImageBase")
start, end = rva("__tls_start"), rva("__tls_end")
require(start < end and not start <= rva("__tls_used") < end, "invalid TLS directory placement")
for key, address in (("StartAddressOfRawData", start), ("EndAddressOfRawData", end),
                     ("AddressOfIndex", rva("__tls_index")), ("AddressOfCallBacks", rva("___xl_a") + width)):
    require(pe_value(key) == base + address, "PE and map disagree on " + key)

sections = re.findall(r"^\s*([\da-fA-F]+)\s+([\da-fA-F]+)\s+\d+\s+(\S+):\(([^)]+)\)", mapping, re.M)
callbacks = []
for address, size, obj, section in sections:
    pos, length = int(address, 16), int(size, 16)
    if section == ".tls" or section.startswith(".tls$"):
        if section == ".tls$ZZZ":
            require(pos == end and length == width, "misplaced end marker")
        elif length:
            require(start <= pos < pos + length <= end, "TLS data outside template: " + obj)
    if section.startswith(".CRT$XL"):
        callbacks.append((section[7:], obj, pos, length))
expected = [("A", "tlssup.o"), ("C", "tlssup.o"), ("D", "tlssup.o"),
            ("E", "cxa_thread_atexit.cpp.obj"), ("F", "thread.c.o"), ("Z", "tlssup.o")]
tls = "tlssup.o"
if win7:
    tls = "lib64_libmingw32_a-tlssup.o"
    expected = [("A", tls), ("B", "lib64_libmingw32_a-tls_atexit.o"), ("C", tls), ("D", tls), ("Z", tls)]
require(len(callbacks) == len(expected), "review changed TLS callback list: " + str(callbacks))
for i, ((key, obj), (actual, source, address, size)) in enumerate(zip(expected, callbacks)):
    require(key == actual and source == obj and size == width and address == rva("___xl_a") + width * i,
            "review TLS callback layout: " + str(callbacks))
cpu, stack, forbidden = ("i386", "__alloca", "___chkstk_ms") if width == 4 else ("x86_64", "___chkstk_ms", "__alloca")
require(f"libclang_rt.builtins-{cpu}.a(chkstk.S.obj) for {stack}" in trace, "expected compiler-rt stack probe")
require(f"libmingw32.a({tls}) for " in trace, "missing MinGW TLS provider")
if not win7:
    require("libwinpthread.a(thread.c.o) for " in trace or "libpthread.a(thread.c.o) for " in trace,
            "missing static pthread provider")
require(not re.search(r"\b" + forbidden + r"\b", mapping + trace + pe), "unexpected stack helper: " + forbidden)
for token in ("chkstk-ms.o", "tls-lld.o", "libgcc", "msvcr100"):
    require(token not in (mapping + trace + pe).lower(), "unexpected legacy input: " + token)
print(f"{profile} TLS RVA {start:#x}..{end:#x}, {len(callbacks)} callback slots, compiler-rt {stack}")
