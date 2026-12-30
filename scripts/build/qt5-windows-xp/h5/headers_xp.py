# SPDX-License-Identifier: GPL-3.0-or-later
"""Reproduce the XP MinGW-w64 5.0.3 include tree in memory."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import tarfile

SOURCE = "6102b5f9a1a3dbd622bca4aaa4d0c7e13c7921a76a86280b8c76129681b8e171"
TREE = "b5b2a234237b9ea24b5bc101c6f0d92bf8254307bc27d0bd01166f6e03d3afb7"
ROOT = "mingw-w64-5.0.3/"
H = "mingw-w64-headers/"
RULES = (
    (H + "include/", r".+\.(?:h|c|dlg|h16|hxx|rh|ver)"),
    (H + "crt/", r".+\.(?:h|inl|h\.in)"),
    (H + "direct-x/include/", r"[^/]+\.[hi].*"),
    (H + "ddk/include/", r"ddk/[^/]+\.h"),
    ("mingw-w64-libraries/winpthreads/include/", r".+\.h"),
    ("mingw-w64-libraries/pseh/include/", r".+\.h"),
    ("mingw-w64-libraries/libmangle/include/", r"libmangle\.h"),
    ("mingw-w64-crt/libsrc/", r"[^/]+_[ip]\.c"),
)


def change(files, key, old, new):
    if files[key].count(old) != 1:
        raise ValueError(f"{key}: expected one occurrence of {old!r}")
    files[key] = files[key].replace(old, new)


def upstream(path):
    if sha256(path.read_bytes()).hexdigest() != SOURCE:
        raise ValueError("unexpected source archive")
    layers = [{} for _ in RULES]
    with tarfile.open(path, "r|gz") as src:
        for member in src:
            if not member.isfile():
                continue
            for layer, (root, mask) in zip(layers, RULES):
                if not member.name.startswith(ROOT + root):
                    continue
                name = member.name[len(ROOT + root):]
                if re.fullmatch(mask, name):
                    if name in layer:
                        raise ValueError("duplicate " + name)
                    layer[name] = src.extractfile(member).read()
    # Install DirectX after public headers, and pthreads after CRT headers.
    files = {name: data for layer in layers for name, data in layer.items()}
    for name, old, new in (
        ("_mingw.h", b"@MINGW_HAS_SECURE_API@", b"#define MINGW_HAS_SECURE_API 1"),
        ("sdks/_mingw_ddk.h", b"#if MINGW_HAS_DDK", b"#if 1"),
        ("sdks/_mingw_directx.h", b"#if MINGW_HAS_DX", b"#if 1"),
    ):
        files[name] = files.pop(name + ".in")
        change(files, name, old, new)
    change(files, "comutil.h", b"CheckError(HRESULT hr) throw() {", b"CheckError(HRESULT hr) {")
    change(files, "multimon.h", b"oi.dwOSVersionInfoSize = sizeof (osvi);",
           b"oi.dwOSVersionInfoSize = sizeof (oi);")
    return files


def prepare(files):
    # Equivalent to the i386 branch of prepare-headers.py.
    files = files.copy()
    for name in (b"_m_prefetchw", b"_mm_movedup_pd", b"_mm_movehdup_ps", b"_mm_moveldup_ps"):
        files["intrin.h"], n = re.subn(rb"(?m)^[ \t]*__MACHINEX86X[^\n]*\b" + name + rb"\([^\n]*\n",
                                        b"", files["intrin.h"])
        if n != 1:
            raise ValueError("unexpected intrinsic count")
    change(files, "comdef.h", b"__debugbreak();", b"DebugBreak();")
    change(files, "psdk_inc/intrin-impl.h", b"#if __INTRINSIC_PROLOG(_xgetbv)",
           b"#if !defined(_xgetbv) && __INTRINSIC_PROLOG(_xgetbv)")
    return files


def compare(files, path):
    prefix = "sysroot-xp/include/"
    todo = set(files)
    with tarfile.open(path, "r|*") as reference:
        for entry in reference:
            if not entry.name.startswith(prefix) or entry.isdir():
                continue
            name = entry.name[len(prefix):]
            if name not in todo or not entry.isfile() or entry.mode != 0o644:
                raise ValueError("unexpected entry " + name)
            if reference.extractfile(entry).read() != files[name]:
                raise ValueError("content mismatch " + name)
            todo.remove(name)
    if todo:
        raise ValueError("missing entries " + repr(sorted(todo)))
    print("All file paths, bytes and modes match the reference")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--compare", type=Path, help="reference i386.tar for read-only comparison")
    parser.add_argument("--out", type=Path, help="optional NEW include directory")
    parser.add_argument("--before-prepare", action="store_true", help="leave SDK Clang edits to prepare-headers.py")
    parser.add_argument("--amd64", action="store_true", help="apply the additional x64 pointer casts")
    args = parser.parse_args()
    if args.amd64 and (args.before_prepare or args.compare):
        parser.error("--amd64 expects a prepared tree without an i386 reference")
    base = upstream(args.source)
    result = prepare(base)
    manifest = "".join(f"{sha256(data).hexdigest()}  {name}\n" for name, data in sorted(result.items()))
    digest = sha256(manifest.encode("ascii")).hexdigest()
    if len(result) != 1507 or digest != TREE:
        raise ValueError(f"unexpected tree ({len(result)} paths, {digest})")
    print("Verified common XP header tree", len(result), digest)
    if args.amd64:
        for name in (b"wcschr", b"wcsrchr"):
            change(result, "stralign.h", b"return " + name + b"((PCWSTR)",
                   b"return (PUWSTR_C) " + name + b"((PCWSTR)")
    if args.compare:
        compare(result, args.compare)
    if args.out:
        args.out.mkdir(exist_ok=False)
        for name, data in (base if args.before_prepare else result).items():
            file = args.out / name
            file.parent.mkdir(parents=True, exist_ok=True)
            with file.open("xb") as stream:
                stream.write(data)
            file.chmod(0o644)


if __name__ == "__main__":
    main()
