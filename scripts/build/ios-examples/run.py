#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Build iOS Simulator SDKs and package the shared tests/ examples, offline."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import runpy
import subprocess
import uuid

ROOT = Path(__file__).resolve().parents[3]
fresh = runpy.run_path(str(ROOT / 'scripts/build/fresh_run.py'))


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


core = module("ios_core", ROOT / "scripts/build/ios-qtcore/run.py")
ensure = module("ensure_image", ROOT / "scripts/build/ensure-image.py")
LABEL = "org.openkaryon.longreach-qt.ios-examples"
LLVM_SOURCE = ("llvm-project-21.1.8.src.tar.xz",
               "4633a23617fa31a3ea51242586ea7fb1da7140e426bd62fc164261fe036aa142")


def files_below(*directories):
    return sorted(path for directory in directories for path in directory.rglob("*")
                  if path.is_file() and "__pycache__" not in path.parts)


def input_files(paths):
    return {path.relative_to(ROOT).as_posix(): core.sha256(path) for path in paths}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def docker_stage(name, image, mounts, environment, arguments, log, memory_gb):
    command = ["docker", "run", "--name", name, "--label", LABEL + "=1",
               "--network", "none", "--cpus", environment["PARALLEL_JOBS"], "--memory", f"{memory_gb}g",
               "--entrypoint", "/bin/bash"]
    for mount in mounts:
        command += ["--mount", mount]
    for key, value in environment.items():
        command += ["--env", key + "=" + value]
    command += [image, *arguments]
    print("Running", name, "log:", log, flush=True)
    with log.open("w", encoding="utf-8") as stream:
        process = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT)
    if process.returncode:
        raise SystemExit(f"Build failed; retained container {name} and log {log}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generation", choices=core.SOURCES)
    parser.add_argument("--stage", choices=["sdk", "examples", "all"], default="all")
    parser.add_argument("--profile", choices=["widgets", "qml", "full"], default="full")
    parser.add_argument("--apps", help="Comma-separated names from tests/expected-apps.txt; default all eight")
    parser.add_argument("--downloads", type=Path, default=ROOT / "downloads")
    parser.add_argument("--sdk-archive", type=Path)
    parser.add_argument("--sdk-sha256")
    parser.add_argument("--image")
    parser.add_argument("--memory-gb", type=int, default=8)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--license-profile", choices=["gpl-enabled"], default="gpl-enabled")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--cache-salt", default="", help="Fresh SDK/app cache namespace; preserve between stages")
    parser.add_argument("--legacy-backports", action="store_true", help="Compile the legacy patch series against the modern SDK for regression")
    args = parser.parse_args()
    args.cache_salt = fresh['stage_salt'](args.cache_salt)
    if not 8 <= args.memory_gb <= 128:
        parser.error("--memory-gb must be between 8 and 128")
    if not 1 <= args.jobs <= 32:
        parser.error("--jobs must be between 1 and 32")
    if args.sdk_archive and not args.sdk_sha256:
        parser.error("Custom --sdk-archive requires --sdk-sha256")
    sdk_sha = args.sdk_sha256 or core.DEFAULT_SDK_SHA
    if not re.fullmatch(r"[a-fA-F0-9]{64}", sdk_sha):
        parser.error("SDK SHA256 must contain 64 hexadecimal digits")
    sdk_sha = sdk_sha.lower()
    downloads = args.downloads.resolve()
    sdk = (args.sdk_archive or downloads / core.DEFAULT_SDK).resolve()
    expected = [line for line in (ROOT / "tests/expected-apps.txt").read_text().splitlines()
                if line and not line.startswith("#") and line != "smoke-runner"]
    apps = args.apps.split(",") if args.apps else expected
    if not apps or len(set(apps)) != len(apps) or any(app not in expected for app in apps):
        parser.error("--apps must name distinct shared examples from tests/expected-apps.txt")
    with ensure.build_lock():
        for label in (LABEL, core.LABEL):
            if core.output("docker", "ps", "--filter", "label=" + label, "--format", "{{.Names}}"):
                raise SystemExit("Another iOS build is active; leave it undisturbed")
        source_name, source_sha = core.SOURCES[args.generation]
        core.check_file(downloads / source_name, source_sha)
        core.check_file(downloads / LLVM_SOURCE[0], LLVM_SOURCE[1])
        core.check_file(sdk, sdk_sha)
        for path in (ROOT, downloads, sdk):
            if "," in str(path):
                parser.error("Docker bind paths must not contain commas")
        image = core.output("docker", "image", "inspect", "--format", "{{.Id}}",
                            args.image or ("qt6-ios-i386-llvm21:toolchain" if args.generation == "qt6" else "qt5-macos-amd64-llvm21:latest"))
        sdk_paths = files_below(ROOT / "scripts/build/ios-qtcore", ROOT / f"patches/{args.generation}/all")
        sdk_paths += [ROOT / "scripts/build/ios-examples" / name for name in
                      ("run.py", "sdk.sh", "sdk-manifest.py", "write-qt5-toolchain.sh", "build-availability.sh")]
        sdk_paths.append(ROOT / "scripts/build/ios-imageformats.py")
        if args.generation == "qt5":
            sdk_paths.append(ROOT / "patches/qt5/linux-arm64-llvm/02-mapbox-clang21.patch")
        if args.generation == "qt6":
            sdk_paths += files_below(ROOT / "patches/qt6/ios")
        if args.legacy_backports:
            for series in ("ios-legacy-core", "ios-legacy-gui", "ios-legacy-modules"):
                sdk_paths += files_below(ROOT / "patches" / args.generation / series)
        if args.generation == "qt5":
            sdk_paths.append(ROOT / "patches/qt5/macos-llvm/01-qtscript-use-ceil-helper.patch")
        identity = runpy.run_path(str(ROOT / 'scripts/build/source_identity.py'))['source_identity']
        source = identity(ROOT)
        sdk_inputs = dict(source=source, generation=args.generation, profile=args.profile, source_sha256=source_sha,
                          sdk_sha256=sdk_sha, sdk_version="17.2", image_id=image, llvm_source_sha256=LLVM_SOURCE[1],
                          cache_salt=args.cache_salt, legacy_backports=args.legacy_backports,
                          imageformats={"tiff": "bundled", "webp": "bundled"},
                          files=input_files(sdk_paths))
        sdk_key = digest(sdk_inputs)
        sdk_volume = f"longreach-ios-sdk-{args.generation}-{sdk_key[:24]}"
        state = ROOT / "build/ios-sdk" / args.generation / sdk_key[:24]
        state.mkdir(parents=True, exist_ok=True)
        sdk_inputs.update(fingerprint=sdk_key, volume=sdk_volume)
        sdk_manifest = state / "sdk-inputs.json"
        requested_manifest = state / "requested-inputs.json"
        requested_manifest.write_text(json.dumps(sdk_inputs, indent=2) + "\n")
        mounts = [f"type=bind,source={ROOT},target=/repo,readonly",
                  f"type=bind,source={requested_manifest},target=/inputs/build-inputs.json,readonly"]
        environment = dict(PARALLEL_JOBS=str(args.jobs), IOS_SDK_SHA256=sdk_sha)
        environment["IOS_APPLY_LEGACY_BACKPORTS"] = "1" if args.legacy_backports else "0"
        if args.stage in ("sdk", "all"):
            name = "longreach-ios-sdk-" + uuid.uuid4().hex[:12]
            docker_stage(name, image, mounts + [
                f"type=volume,source={sdk_volume},target=/build",
                f"type=bind,source={downloads},target=/downloads,readonly",
                f"type=bind,source={sdk},target=/inputs/iphonesim-sdk.tar.xz,readonly"], environment,
                ["/repo/scripts/build/ios-examples/sdk.sh", args.generation, args.profile],
                state / (name + ".log"), args.memory_gb)
            if identity(ROOT) != source or input_files(sdk_paths) != sdk_inputs["files"]:
                raise SystemExit("SDK recipes changed during the build; retained container " + name)
            sdk_manifest.write_text(json.dumps(sdk_inputs, indent=2) + "\n")
            subprocess.run(["docker", "cp", str(sdk_manifest), name + ":/build/sdk-inputs.json"], check=True)
            subprocess.run(["docker", "rm", name], check=True)
            print("SDK ready:", sdk_manifest, flush=True)
        if args.stage == "sdk":
            return 0
        if not sdk_manifest.is_file() or json.loads(sdk_manifest.read_text()) != sdk_inputs:
            raise SystemExit("No matching ready SDK; run --stage sdk first")
        example_paths = files_below(ROOT / "tests") + [
            ROOT / "scripts/build/ios-examples/examples.sh", ROOT / "scripts/build/ios-examples/export-apps.py",
            ROOT / "scripts/run/ios-simulator.py"]
        example_inputs = dict(sdk_fingerprint=sdk_key, apps=apps, files=input_files(example_paths))
        example_key = digest(example_inputs)
        destination = (args.output or ROOT / "artifacts/ios-simulator" /
                       args.generation / example_key[:24]).resolve()
        destination.mkdir(parents=True, exist_ok=True)
        name = "longreach-ios-apps-" + uuid.uuid4().hex[:12]
        app_volume = f"longreach-ios-apps-{args.generation}-{example_key[:24]}"
        environment.update(IOS_SDK_FINGERPRINT=sdk_key, IOS_EXPORT_ID=name)
        docker_stage(name, image, mounts + [
            f"type=volume,source={sdk_volume},target=/build,readonly",
            f"type=volume,source={app_volume},target=/apps"], environment,
            ["/repo/scripts/build/ios-examples/examples.sh", args.generation, ";".join(apps)],
            destination / (name + ".log"), args.memory_gb)
        if identity(ROOT) != source or input_files(example_paths) != example_inputs["files"]:
            raise SystemExit("Example sources changed during the build; retained container " + name)
        subprocess.run(["docker", "cp", name + ":/apps/examples-" + name + ".tar",
                        str(destination / "examples.tar")], check=True)
        example_inputs["archive_sha256"] = core.sha256(destination / "examples.tar")
        (destination / "inputs.json").write_text(json.dumps(example_inputs, indent=2) + "\n")
        subprocess.run(["docker", "rm", name], check=True)
        print("Shared .app examples:", destination / "examples.tar")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
