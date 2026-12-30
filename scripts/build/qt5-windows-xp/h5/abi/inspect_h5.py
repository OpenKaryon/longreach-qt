# SPDX-License-Identifier: GPL-3.0-or-later
"""Inspect pinned H5 kit and optional probe evidence without invoking build tools."""
import argparse
import hashlib
import json
from pathlib import Path
import re

PROFILES = {
    "xp-x86": ("i686", "5.01", "t32o64", 48, "__alloca", "i386", "I386",
               "e3a4f80a0a7abadd5442939404d96b0047fd8d72ac5bc5f56d33462ef8b7e055"),
    "xp-x64": ("x86_64", "5.02", "t64o64", 88, "___chkstk_ms", "x86_64", "AMD64",
               "8e2ee03245c378a2fa9558ecc8d27afeab428ce86c8f643933a1ecd94936d1cb"),
    "win7-x64-mingw13": ("x86_64", "6.01", "t64o64", 152, "___chkstk_ms", "x86_64", "AMD64",
                          "b1513306061b21ae75df32bc51eafe33a078273ac15e0cb0643c45b63ae25ae1"),
    "win7-x64": ("x86_64", "6.01", "t64o64", 88, "___chkstk_ms", "x86_64", "AMD64",
                 "46e6806ff216b34ad1e229dc07821c453e8aab40610953f78e3f1a56d6a96ab5"),
}


# Separate pins for the compact candidate. A matching profile name alone
# must never authorize a replacement CRT or a mixture of archives.
COMPACT = {
    "xp-x86": "3bc81a2b433513cbc32572fd962f2433aea5169772c47685683cf0d4b435a9d2",
    "xp-x64": "ea26651f865a5844ef9c5396925318319e304a7422720f0a5ebc610ca94ee8e9",
    "win7-x64-mingw13": "35a808b7d54135b7fc78d2ee30943514f3c7e1b0f5bfbc4764d2413208203f7d",
}


def require(ok, message):
    if not ok:
        raise SystemExit("FAIL " + message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect_kit(kit, profile):
    cpu, version, abi, size, stack, _, _, pin = PROFILES[profile]
    manifest = kit / "libraries.json"
    actual = digest(manifest)
    compact = actual == COMPACT.get(profile)
    require(compact or actual == pin, "unexpected manifest digest")
    data = json.loads(manifest.read_bytes())
    if compact:
        require(data.get("variant") == "compact", "not a compact kit")
    for name, value in dict(target=cpu + "-w64-windows-gnu", subsystem=version,
                            consumer_profile="h5", file_abi=abi, lconv_size=size,
                            external_frame=stack).items():
        require(data[name] == value, name)
    for name, expected in data["sha256"].items():
        require(digest(kit / name) == expected, "changed input " + name)
    names = (kit / "link.rsp").read_text().splitlines()
    require(names == data["link_order"], "response order")
    print(profile, abi, "lconv", size, "stack", stack, "manifest", actual,
          len(data["sha256"]), "hashes OK")
    return names, compact


def inspect_link(prefix, profile, names, ssl, compact):
    _, version, abi, size, stack, arch, machine, _ = PROFILES[profile]
    pe, log, link_map = [Path(str(prefix) + ext).read_text(encoding="utf-8")
                         for ext in (".pe", ".log", ".map")]
    require("Machine: IMAGE_FILE_MACHINE_" + machine + " " in pe, "PE machine")
    major, minor = map(int, version.split("."))
    for field in ("OperatingSystem", "Subsystem"):
        for part, n in (("Major", major), ("Minor", minor)):
            require(re.search(rf"(?m)^\s*{part}{field}Version: {n}$", pe), field)
    require("DelayImportDescriptorSize: 0x0\n" in pe, "unexpected delay imports")
    dlls = set(re.findall(r"(?im)^\s*Name: (\S+\.dll)$", pe.lower()))
    require("msvcrt.dll" in dlls, "system msvcrt missing")
    for dll in dlls:
        require(dll == "msvcrt.dll" or not dll.startswith((
            "msvcr", "msvcp", "ucrt", "api-ms-win-crt-", "vcruntime", "libgcc",
            "libstdc++", "libwinpthread", "libunwind", "libc++", "libssl", "libcrypto",
            "qt5", "qt6")), "unexpected DLL " + dll)
    require(not re.search(r"(?i)libgcc|libstdc\+\+|msvcr100|chkstk-ms\.o|tls-lld\.o|xwin", log),
            "legacy object or library in trace")
    reads = [Path(s).name for s in re.findall(r"(?m)^ld\.lld: Reading (.+)$", log)]
    expected = [Path(name).name for name in names]
    require([name for name in reads if name in expected] == expected, "H5 libraries or order")
    require("crt2.o" in reads and reads.count("crt2.o") == 1, "startup count")
    for name in ("libmsvcrt.a", "libkernel32.a"):
        if name in reads:
            require(reads.index(name) > reads.index(expected[-1]), "early provider " + name)
    win7 = profile == "win7-x64-mingw13"
    qt_libs = ["libQt6Core.a"] if win7 else ["libQt5Core.a", "libwinpthread.a"]
    for lib in qt_libs + ["libc++.a", "libmingw32.a"] + (
            ["libssl.a", "libcrypto.a"] if ssl else []):
        require("Reading " + lib + "(" in log, "no members selected from " + lib)
    require(f"Reading libclang_rt.builtins-{arch}.a(chkstk.S.obj)" in log, "compiler-rt stack")
    tls = "lib64_libmingw32_a-tlssup.o" if win7 else "tlssup.o"
    require(f"Reading libmingw32.a({tls})" in log, "MinGW TLS")
    decorated = "_" if arch == "i386" else ""
    ownership = {
        decorated + "mainCRTStartup": "crt2.o",
        stack: "chkstk.S.obj",
        decorated + "lr_thread_shutdown": "calendar_tls.obj",
        decorated + "lr_stdio_shutdown": "stream.obj",
        decorated + "lr_locale_shutdown": "thread_mode.obj",
        decorated + "lr_u8stat64": "narrow_status.obj" if compact else "pathstat.obj",
    }
    remaining = set(ownership)
    owner = ""
    for line in link_map.splitlines():
        columns = line.split(maxsplit=3)
        if len(columns) != 4:
            continue
        token = columns[3]
        if ":(" in token:
            owner = Path(token.split(":(", 1)[0]).name
        elif token in ownership:
            require(owner == ownership[token], token + " supplied by " + owner)
            remaining.discard(token)
    require(not remaining, "missing symbols " + str(sorted(remaining)))
    for obj in ["consumer-c.o", "consumer-cxx.o", "owner.o", "calendar_tls.obj"]:
        directives = [s for s in log.splitlines() if "Directives:" in s and obj in s]
        for tag in ("LongreachFileABI=" + abi, "LongreachLconvABI=" + str(size)):
            require(any(tag in s for s in directives), obj + " missing " + tag)
    print("Selected providers, ABI tags and PE fields OK. DLLs:", " ".join(sorted(dlls)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("kit", type=Path)
    parser.add_argument("--probe", type=Path, help="prefix of .log, .map and .pe")
    parser.add_argument("--openssl", action="store_true", help="require static SSL/crypto members")
    options = parser.parse_args()
    if options.openssl and not options.probe:
        parser.error("--openssl requires --probe")
    libraries, compact = inspect_kit(options.kit, options.profile)
    if options.probe and options.profile == "win7-x64":
        parser.error("use the MinGW 13 Win7 kit for Qt6")
    if options.probe:
        inspect_link(options.probe, options.profile, libraries, options.openssl, compact)
