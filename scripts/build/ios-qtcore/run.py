#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Build the experimental x86_64 iOS Simulator QtCore control, offline."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import runpy
import subprocess
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
fresh = runpy.run_path(str(ROOT / 'scripts/build/fresh_run.py'))
DEFAULT_SDK = "apple-ios/apple-xcode15.2-iPhoneSimulator17.2-sdk-resolved.tar.xz"
DEFAULT_SDK_SHA = "f07e891fe382bc139d6480b16dc48b85c18d0644da38a43fb4b32e9a20e404c2"
SOURCES = {
    "qt5": ("qt-everywhere-opensource-src-5.15.19.tar.xz",
            "173c2326dae138bbb0d98921e9d911e55c00163d93a6db29f294b5e19ff306ae"),
    "qt6": ("qt-everywhere-src-6.8.5.tar.xz",
            "c0537548bb3871cbb3cac85fb55813430d45ac4d5d4daa64bdf41f3c2ae65ff9"),
}
LABEL = "org.openkaryon.longreach-qt.ios-core"
LLVM_SOURCE = ("llvm-project-21.1.8.src.tar.xz",
               "4633a23617fa31a3ea51242586ea7fb1da7140e426bd62fc164261fe036aa142")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def output(*args: str) -> str:
    return subprocess.check_output(args, text=True).strip()


def check_file(path: Path, expected: str) -> None:
    if not path.is_file() or sha256(path) != expected:
        raise SystemExit(f"Missing input or SHA256 mismatch: {path}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generation", choices=SOURCES)
    parser.add_argument("--downloads", type=Path, default=ROOT / "downloads")
    parser.add_argument("--sdk-archive", type=Path,
                        help="Owner-provided xz tar with iPhoneSimulator.sdk/ at its root")
    parser.add_argument("--sdk-sha256", help="Required for a custom SDK archive")
    parser.add_argument("--image", help="Ready LLVM21 macOS image, used for Linux host tools")
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--license-profile", choices=["gpl-enabled"], default="gpl-enabled")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not 1 <= args.jobs <= 32:
        parser.error("--jobs must be between 1 and 32")
    if args.sdk_archive and not args.sdk_sha256:
        parser.error("--sdk-sha256 is required with --sdk-archive")
    downloads = args.downloads.resolve()
    sdk = (args.sdk_archive or downloads / DEFAULT_SDK).resolve()
    sdk_sha = args.sdk_sha256 or DEFAULT_SDK_SHA
    if not re.fullmatch(r"[a-fA-F0-9]{64}", sdk_sha):
        parser.error("--sdk-sha256 must contain 64 hexadecimal digits")
    sdk_sha = sdk_sha.lower()
    for path in (ROOT, downloads, sdk):
        if "," in str(path):
            parser.error("Docker bind paths must not contain commas")

    spec = importlib.util.spec_from_file_location("ensure_image", ROOT / "scripts/build/ensure-image.py")
    ensure = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ensure)
    # Share the existing SDK build lock; a second build fails before starting Docker.
    with ensure.held(ensure.BUILD_LOCK, wait=False, busy=ensure.ONE_BUILD):
        if output("docker", "ps", "--filter", f"label={LABEL}", "--format", "{{.Names}}"):
            raise SystemExit("Another iOS QtCore build is running; leave it undisturbed")
        source_name, source_sha = SOURCES[args.generation]
        check_file(downloads / source_name, source_sha)
        check_file(downloads / LLVM_SOURCE[0], LLVM_SOURCE[1])
        check_file(sdk, sdk_sha)
        image = args.image or f"{args.generation}-macos-amd64-llvm21:latest"
        image_id = output("docker", "image", "inspect", "--format", "{{.Id}}", image)
        files = sorted((ROOT / "scripts/build/ios-qtcore").glob("*"))
        files += sorted((ROOT / f"patches/{args.generation}/all").glob("*.patch"))
        if args.generation == "qt6":
            files += sorted((ROOT / "patches/qt6/ios").glob("*.patch"))
        files += [ROOT / "scripts/tests/ios-qtcore/core-probe.cpp"]
        files += [ROOT / "scripts/build/ios-examples/build-availability.sh"]
        inputs = {str(path.relative_to(ROOT)).replace("\\", "/"): sha256(path)
                  for path in files if path.is_file()}
        manifest = dict(generation=args.generation, image_id=image_id, cache_salt=fresh['stage_salt'](),
                        llvm_source_sha256=LLVM_SOURCE[1],
                        sdk_sha256=sdk_sha, sdk_version="17.2", source_sha256=source_sha,
                        architecture="x86_64", files=inputs)
        fingerprint = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
        manifest["fingerprint"] = fingerprint
        volume = f"longreach-ios-core-{args.generation}-{fingerprint[:24]}"
        name = f"longreach-ios-core-{args.generation}-{uuid.uuid4().hex[:12]}"
        destination = (args.output or ROOT / "artifacts" / "ios-qtcore" /
                       args.generation / fingerprint[:24]).resolve()
        destination.mkdir(parents=True, exist_ok=True)
        (destination / "inputs.json").write_text(json.dumps(manifest, indent=2) + "\n")
        script = "; ".join([
            "set -euo pipefail",
            f"bash /repo/scripts/build/ios-qtcore/prepare.sh {args.generation}",
            "cp /repo/scripts/tests/ios-qtcore/core-probe.cpp /build/core-probe.cpp",
            f"bash /repo/scripts/build/ios-qtcore/configure-{args.generation}.sh",
            f"bash /repo/scripts/build/ios-qtcore/build-{args.generation}.sh",
            f"bash /repo/scripts/build/ios-qtcore/build-{args.generation}-probe.sh",
            "bash /repo/scripts/build/ios-qtcore/export.sh " + args.generation,
        ])
        command = ["docker", "run", "--name", name, "--label", f"{LABEL}=1",
                   "--network", "none", "--cpus", str(args.jobs), "--memory", "8g",
                   "--mount", f"type=bind,source={ROOT},target=/repo,readonly",
                   "--mount", f"type=bind,source={downloads},target=/downloads,readonly",
                   "--mount", f"type=bind,source={sdk},target=/inputs/iphonesim-sdk.tar.xz,readonly",
                   "--mount", f"type=volume,source={volume},target=/build",
                   "--env", f"IOS_SDK_SHA256={sdk_sha}",
                   "--env", f"PARALLEL_JOBS={args.jobs}",
                   "--entrypoint", "/bin/bash", image_id, "-c", script]
        print(f"Building {args.generation}; cache volume {volume}\nLog: {destination / 'build.log'}", flush=True)
        with (destination / "build.log").open("w", encoding="utf-8") as log:
            result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
        if result.returncode:
            print(f"Build failed; retained container {name}, volume {volume} and log {destination / 'build.log'}")
            return result.returncode
        subprocess.run(["docker", "cp", f"{name}:/build/artifacts/.", str(destination)], check=True)
        binary = destination / f"{args.generation}-ios-core-probe"
        manifest["binary_sha256"] = sha256(binary)
        (destination / "inputs.json").write_text(json.dumps(manifest, indent=2) + "\n")
        subprocess.run(["docker", "rm", name], check=True)
        print(f"Built {binary}\nSHA256 {manifest['binary_sha256']}\nRun on macOS with scripts/tests/ios-qtcore/run-native.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
