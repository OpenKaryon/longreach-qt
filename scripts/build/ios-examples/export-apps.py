#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Package the existing common examples as flat iOS Simulator app bundles."""
from pathlib import Path
import hashlib
import json
import plistlib
import re
import shutil
import subprocess
import sys

generation, names, output = sys.argv[1:]
version = {"qt5": "5.15.19", "qt6": "6.8.5"}[generation]
destination = Path(output)
items = []
for name in names.split(";"):
    source = Path("/apps/build") / name / (name + ".app")
    target = destination / source.name
    if target.exists():
        raise SystemExit("Refuse to replace an exported bundle: " + str(target))
    shutil.copytree(source, target, symlinks=True)
    with (target / "Info.plist").open("rb") as stream:
        info = plistlib.load(stream)
    minimum = {"qt5": "12.0", "qt6": "16.0"}[generation]
    if (info.get("CFBundleSupportedPlatforms") != ["iPhoneSimulator"]
            or info.get("MinimumOSVersion") != minimum):
        raise SystemExit("Unexpected bundle platform or deployment target: " + name)
    binary = target / info["CFBundleExecutable"]
    metadata = subprocess.check_output([
        "/opt/llvm-21/bin/llvm-readobj", "--file-headers", "--macho-version-min", "--needed-libs",
        str(binary)], text=True)
    if "Arch: x86_64" not in metadata or "Format: Mach-O" not in metadata:
        raise SystemExit("Unexpected executable identity: " + name)
    platform = re.search(r"Platform: iossimulator\s+Version: (\S+)\s+SDK: (\S+)", metadata)
    modern_platform = bool(platform and platform.groups() == (minimum, "17.2"))
    # ld64 uses the older iPhoneOS version command for Simulator deployment12.
    # x86_64 plus this command and the Simulator plist identify that legacy ABI.
    legacy = re.search(r"Cmd: LC_VERSION_MIN_IPHONEOS\s+Size: \d+\s+Version: (\S+)\s+SDK: (\S+)", metadata)
    legacy_platform = generation == "qt5" and legacy and legacy.groups() == (minimum, "17.2")
    if not modern_platform and not legacy_platform:
        raise SystemExit("Unexpected Mach-O platform, deployment target or SDK: " + name)
    (destination / (name + ".macho.txt")).write_text(metadata)
    item = dict(name=name, bundle=target.name, bundle_id=info["CFBundleIdentifier"],
                executable_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(), qt_version=version,
                architecture="x86_64", platform="iPhoneSimulator",
                minimum_os_version=minimum, sdk_version="17.2",
                macho_version_command="LC_BUILD_VERSION" if modern_platform else "LC_VERSION_MIN_IPHONEOS")
    item["result_artifact"] = "selftest-results.txt"
    if name == "graphics-gallery":
        item["required_artifacts"] = ["graphics-gallery-pages.png", "graphics-shaped-window.png"]
    if name == "widgets-gallery":
        item["required_artifacts"] = ["widgets-gallery-pages.png"]
    items.append(item)
(destination / "apps.json").write_text(json.dumps(dict(apps=items), indent=2) + "\n")
shutil.copyfile("/repo/scripts/run/ios-simulator.py", destination / "ios-simulator.py")
shutil.copyfile("/build/sdk-inputs.json", destination / "sdk-inputs.json")
shutil.copyfile("/build/sdk-manifest.json", destination / "sdk-manifest.json")
if Path("/build/cache-provenance.json").is_file():
    shutil.copyfile("/build/cache-provenance.json", destination / "cache-provenance.json")
(destination / "compiler.txt").write_text(subprocess.check_output(
    ["/opt/llvm-21/bin/clang++", "-target",
     "x86_64-apple-ios" + {"qt5": "12.0", "qt6": "16.0"}[generation] + "-simulator",
     "--version"], text=True))
if Path("/build/runtime/availability-macho.txt").is_file():
    runtime = destination / "compiler-rt"
    runtime.mkdir()
    for name in ("availability-macho.txt", "availability-symbols.txt"):
        shutil.copyfile(Path("/build/runtime") / name, runtime / name)
    shutil.copyfile("/build/ios-compiler-rt/LICENSE.TXT", runtime / "LICENSE.TXT")
# Qt5 keeps license files at repository roots; Qt6 uses LICENSES directories.
licenses = destination / "licenses"
licenses.mkdir()
if Path("/build/runtime/lib/libc++.a").is_file():
    runtime_licenses = licenses / "llvm-runtime"
    runtime_licenses.mkdir()
    for component in ("libcxx", "libcxxabi"):
        shutil.copyfile(Path("/build/runtime/share/licenses") / (component + "-LICENSE.txt"),
                        runtime_licenses / (component + "-LICENSE.txt"))
    # libc/shared supplies floating-point charconv utilities in LLVM21.
    shutil.copyfile("/build/llvm-runtime-source/libc/LICENSE.TXT",
                    runtime_licenses / "libc-LICENSE.txt")
module_roots = [("qtbase", Path("/build") / (generation + "-src"))]
module_roots += [(path.name, path) for path in sorted((Path("/build") / (generation + "-modules")).iterdir()) if path.is_dir()]
for module, root in module_roots:
    for path in sorted(root.glob("LICENSE*")):
        target = licenses / (module + "-" + path.name)
        if path.is_file():
            shutil.copyfile(path, target)
        elif path.is_dir():
            shutil.copytree(path, target)
if json.loads(Path("/build/sdk-inputs.json").read_text()).get("imageformats"):
    shutil.copytree(Path("/build") / (generation + "-sdk/share/licenses/qtimageformats"),
                    licenses / "qtimageformats-thirdparty")
for name in ("configure.log", "build.log"):
    shutil.copyfile(Path("/apps") / name, destination / name)
print("Packaged common examples:", ", ".join(item["name"] for item in items))
