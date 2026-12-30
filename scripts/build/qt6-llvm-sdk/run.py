#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Build one upstream LLVM Qt SDK at a time, retaining resumable build volumes."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import re
from pathlib import Path
import runpy
import subprocess
import sys
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[3]
fresh = runpy.run_path(str(ROOT / 'scripts/build/fresh_run.py'))
source_identity = runpy.run_path(str(ROOT / 'scripts/build/source_identity.py'))['source_identity']
TOOLCHAIN_INPUTS_LABEL = "org.longreach.qt6-llvm-sdk.toolchain-inputs"
QT_INPUTS_LABEL = "org.longreach.qt6-llvm-sdk.qt-inputs"
PROFILES = {"linux-arm64": {"image": "qt6-linux-arm64", "dockerfile": "docker/qt6/linux/arm64/Dockerfile",
                             "input_images": {"QT_TARGET_INPUTS_IMAGE": "qt6-linux-arm64-cross-deps"},
                             "prefix": "/opt/qt6-linux-arm64-llvm"}}
PROFILES["windows-amd64"] = {"image": "qt6-win-amd64",
    "dockerfile": "docker/qt6/windows/amd64/Dockerfile",
    "input_stage": "h5-inputs",
    "input_images": {"QT_TARGET_INPUTS_IMAGE": "qt6-llvm-cross-host"}, "prefix": "/opt/qt6-windows-amd64-llvm"}
PROFILES["macos-amd64"] = {"image": "qt6-macos-amd64",
    "dockerfile": "docker/qt6/macos/amd64/Dockerfile",
    "input_images": {"QT_TARGET_INPUTS_IMAGE": "qt6-llvm-cross-host",
                     "OSX_SDK_IMAGE": "qt6-macos-amd64-osxcross"}, "prefix": "/opt/qt6-macos-amd64-llvm"}
PROFILES["windows-arm64"] = {"image": "qt6-win-arm64",
    "dockerfile": "docker/qt6/windows/arm64/Dockerfile-llvm", "prefix": "/opt/qt6-windows-arm64-llvm"}
PROFILES["macos-arm64"] = {"image": "qt6-macos-arm64",
    "dockerfile": "docker/qt6/macos/arm64/Dockerfile-llvm", "prefix": "/opt/qt6-macos-arm64-llvm"}


def docker(*args: str) -> str:
    return subprocess.check_output(["docker", *args], text=True).strip()


def idle(wait: bool) -> None:
    notified = False
    while docker("ps", "--quiet"):
        if not wait:
            raise RuntimeError("Another container is running; refusing concurrent SDK work")
        if not notified:
            print("Waiting for Docker to become idle", flush=True)
            notified = True
        time.sleep(2)


def environment(image: str) -> dict[str, str]:
    values = json.loads(docker("image", "inspect", "--format", "{{json .Config.Env}}", image))
    return dict(item.split("=", 1) for item in values)


def native_runtime(target: str, suite: Path, toolchain: bool) -> dict:
    system = target.split("-", 1)[0]
    path = ROOT / f"scripts/tests/qt6-llvm-sdk/{system}-host-run.py"
    spec = importlib.util.spec_from_file_location(f"sdk_{system}_host", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.run(target, suite, toolchain)


def input_key(base: str, files: list[Path]) -> str:
    digest = hashlib.sha256(base.encode("utf-8"))
    salt = fresh['stage_salt']()
    if salt:
        digest.update(b'fresh:' + salt.encode('ascii'))
    for path in sorted(files):
        digest.update(path.relative_to(ROOT).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def qt_patches(target: str) -> list[Path]:
    family = target.split("-", 1)[0]
    groups = ("all", family) if family in {"macos", "windows"} else ("all",)
    return [patch for group in groups for patch in (ROOT / "patches/qt6" / group).glob("*.patch")]


def build_input_key(target: str, phase: str, base_id: str) -> str:
    sdk = ROOT / "scripts/build/qt6-llvm-sdk"
    if phase == "qt":
        labels = json.loads(docker("image", "inspect", "--format", "{{json .Config.Labels}}", base_id)) or {}
        toolchain_key = labels.get(TOOLCHAIN_INPUTS_LABEL)
        # Older images could carry an environment variable name instead of a hash.
        # Only the immutable image ID then identifies this particular toolchain.
        if not isinstance(toolchain_key, str) or not re.fullmatch(r"[a-f0-9]{64}", toolchain_key):
            toolchain_key = base_id
        return input_key(toolchain_key, [sdk / "build-qt.sh", sdk.parent / "license-configure-args.sh", *qt_patches(target)])

    probes = ROOT / "scripts/build/qt6-llvm-probes"
    files = [sdk / "prepare.sh", probes / "build-runtime.sh", probes / "inputs.json"]
    if target.startswith("windows-"):
        files += [sdk / "windows-toolchain.cmake.in", probes / "build-windows-sysroot.sh"]
        if target == "windows-amd64":
            files += [p for p in (sdk.parent / "qt5-windows-xp/h5").rglob("*")
                      if p.is_file() and "__pycache__" not in p.parts]
            files.append(ROOT / "downloads/openssl-3.5.7.tar.gz")
    elif target.startswith("macos-"):
        files.append(sdk / "macos-toolchain.cmake.in")
    else:
        files.append(sdk / f"{target}.cmake")
    return input_key(f"{target}:{base_id}", files)


def retained_build(state: dict, command: list[str], suite: Path, destination: str) -> str:
    if state["State"]["Status"] not in {"created", "exited"}:
        raise RuntimeError("The retained build container is not stopped")
    if state["Config"]["Cmd"] != command:
        raise RuntimeError("The retained container has an unexpected command")

    mounts = {mount["Destination"]: mount for mount in state["Mounts"]}
    for target, expected, writable in (("/src", ROOT, False), ("/out", suite, True)):
        mount = mounts.get(target, {})
        source = mount.get("Source")
        if (mount.get("Type") != "bind" or mount.get("RW") != writable or not source
                or Path(source).resolve() != expected.resolve()):
            raise RuntimeError(f"The retained container's {target} bind does not match {expected}")

    work = mounts.get(destination, {})
    if work.get("Type") != "volume" or not work.get("RW") or not work.get("Name"):
        raise RuntimeError(f"The retained container has no writable build volume at {destination}")
    return work["Name"]


def create_build(name: str, arguments: list[str], command: list[str], suite: Path, destination: str) -> str:
    previous = docker("container", "ls", "--all", "--filter", f"name=^/{name}$",
                      "--format", "{{.ID}}")
    if previous:
        state = json.loads(docker("inspect", previous))[0]
        retained_build(state, command, suite, destination)
        docker("rename", previous, f"{name}-previous-{uuid4().hex}")
    try:
        return docker(*arguments)
    except subprocess.CalledProcessError:
        if previous:
            docker("rename", previous, name)
        raise


def stage(target: str, phase: str, suite: Path, wait: bool, resume: bool) -> dict:
    idle(wait)
    profile = PROFILES[target]
    name = f"longreach-qt6-{target}-llvm21-{phase}"
    tag = profile["image"] + ":llvm21"
    log = ROOT / f"build/qt6-{target}-llvm21-{phase}.log"
    if log.exists() and not resume:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
        log.rename(log.with_name(log.stem+f"-previous-{stamp}.log"))
    started = time.monotonic()
    result = dict(target=target, phase=phase, cpus=4, memory="8g", network="none", log=log.name)
    if phase == "inputs":
        result["network"] = "default" if target == "windows-amd64" else "none"
        arguments = ["docker", "build", *fresh["build_flags"](),
                     "--network=default" if target == "windows-amd64" else "--network=none",
                     "--pull=false", "--progress=plain", "--target", profile.get("input_stage", "inputs"),
                     "-f", profile["dockerfile"], "-t", tag + "-inputs"]
        for argument, image in profile.get("input_images", {}).items():
            docker("image", "inspect", image)
            arguments.extend(["--build-arg", f"{argument}={image}"])
        arguments.append(".")
        with log.open("wb") as stream:
            subprocess.run(arguments, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=True)
        result.update(status="PASS", image=tag+"-inputs", image_id=docker("image", "inspect", "--format", "{{.Id}}", tag+"-inputs"),
                      resource_scope=("Image assembly and compact CRT compilation" if target == "windows-amd64"
                                      else "Image assembly and host dependency inventory; no compiler process"))
    elif phase == "checks":
        image_id = docker("image", "inspect", "--format", "{{.Id}}", tag)
        arguments = ["docker", "run", "--rm", "--pull", "never", "--name", name,
                     "--cpus", "4", "--memory", "8g", "--network", "none", "--entrypoint", "/bin/bash",
                     "--mount", f"type=bind,source={ROOT},target=/src,readonly",
                     "--mount", f"type=bind,source={suite},target=/out", image_id,
                     "/src/scripts/tests/qt6-llvm-sdk/" +
                     {"windows":"build-windows-checks.sh", "macos":"build-macos-checks.sh"}.get(
                         target.split("-", 1)[0], "build-checks.sh"), target]
        print(f"{target}: checking SDK; {log.name}", flush=True)
        with log.open("wb") as stream:
            subprocess.run(arguments, stdout=stream, stderr=subprocess.STDOUT, check=True)
        result.update(status="PASS", image=tag, image_id=image_id)
        if target.startswith(("windows-", "macos-")):
            result.update(native_runtime(target, suite, False))
            if result["runtime_status"] == "PENDING":
                result["status"] = "BUILT_RUNTIME_PENDING"
        else:
            result["runtime"] = "QEMU with CentOS 7 sysroot"
    else:
        base = tag + ("-inputs" if phase == "toolchain" else "-toolchain")
        base_id = docker("image", "inspect", "--format", "{{.Id}}", base)
        output = tag + "-toolchain" if phase == "toolchain" else tag
        helper = "prepare.sh" if phase == "toolchain" else "build-qt.sh"
        destination = "/work" if phase == "toolchain" else "/build"
        command = [f"/src/scripts/build/qt6-llvm-sdk/{helper}", target]
        if target == "windows-amd64" and phase == "toolchain":
            command.append("--h5")
        identity = source_identity(ROOT)
        revision = identity["commit"] if identity["dirty"] is False else "unknown"
        revision_label = "org.opencontainers.image.revision"
        stage_key = build_input_key(target, phase, base_id)
        label = TOOLCHAIN_INPUTS_LABEL if phase == "toolchain" else QT_INPUTS_LABEL
        volume = f"{name}-build-{stage_key}"
        if resume:
            state = json.loads(docker("inspect", name))[0]
            if state["Image"] != base_id:
                raise RuntimeError("Cannot resume a container from a different base image")
            retained = retained_build(state, command, suite, destination)
            labels = state["Config"].get("Labels") or {}
            if labels.get(revision_label) != revision:
                raise RuntimeError(f"{phase} revision changed, restart without --resume")
            if labels.get(label) != stage_key or retained != volume:
                raise RuntimeError(f"{phase} build inputs or volume changed; run this stage again without --resume")
            container_id = state["Id"]
        else:
            arguments = ["create", "--pull", "never", "--name", name, "--cpus", "4", "--memory", "8g",
                         "--network", "none", "--entrypoint", "/bin/bash", "--env", "PARALLEL_JOBS=4",
                         "--env", "LLVM_ROOT=/opt/llvm-21",
                         "--env", "OPENSSL_ARCHIVE_PATH=/src/downloads/openssl-3.5.7.tar.gz",
                         "--mount", f"type=bind,source={ROOT},target=/src,readonly",
                         "--mount", f"type=bind,source={suite},target=/out",
                         "--mount", f"type=volume,source={volume},target={destination}", base_id, *command]
            arguments[1:1] = ["--label", f"{label}={stage_key}", "--label", f"{revision_label}={revision}"]
            container_id = create_build(name, arguments, command, suite, destination)
        print(f"{target} {phase}: running; {log.name}", flush=True)
        mode = "ab" if resume else "wb"
        with log.open(mode) as stream:
            subprocess.run(["docker", "start", "-a", container_id], stdout=stream, stderr=subprocess.STDOUT, check=True)
        state = json.loads(docker("inspect", container_id))[0]
        if state["State"]["ExitCode"] != 0 or state["State"]["OOMKilled"]:
            raise RuntimeError(f"{target} {phase} failed; see {log}")
        if phase == "toolchain" and target.startswith(("windows-", "macos-")):
            result.update(native_runtime(target, suite, True))
        env = environment(base_id)
        env.update(LLVM_ROOT="/opt/llvm-21", QT_HOST_PATH="/opt/qt6-host-llvm21",
                   PATH="/opt/longreach-llvm/bin:/opt/llvm-21/bin:/opt/qt6-host-llvm21/bin:"+env["PATH"],
                   CC="/opt/longreach-llvm/bin/target-cc", CXX="/opt/longreach-llvm/bin/target-cxx",
                   AR="/opt/llvm-21/bin/llvm-ar", RANLIB="/opt/llvm-21/bin/llvm-ranlib", NM="/opt/llvm-21/bin/llvm-nm")
        if phase == "qt":
            env["QT_INSTALL_DIR"] = profile["prefix"]
        changes = []
        for env_key, value in env.items():
            changes += ["--change", f"ENV {env_key}={value}"]
        changes += ["--change", "ENTRYPOINT []", "--change", 'CMD ["/opt/llvm-21/bin/clang", "--version"]']
        if build_input_key(target, phase, base_id) != stage_key:
            raise RuntimeError(f"{phase} inputs changed while building; refusing to publish this image")
        if source_identity(ROOT) != identity:
            raise RuntimeError(f"{phase} checkout identity changed during build")
        changes += ["--change", f"LABEL {label}={stage_key}", "--change", f"LABEL {revision_label}={revision}"]
        image_id = docker("commit", *changes, container_id, output)
        result.update(status="PASS", image=output, image_id=image_id, base_image=base, base_image_id=base_id,
                      volume=volume, inputs_sha256=stage_key, state={key:state["State"][key] for key in ["StartedAt","FinishedAt","ExitCode","OOMKilled"]})
    result["seconds"] = round(time.monotonic()-started, 3)
    print(f"{target} {phase}: {result['status']}", flush=True)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=PROFILES, required=True)
    parser.add_argument("--stage", choices=["inputs","toolchain","qt","checks","all"], default="all")
    parser.add_argument("--wait", action="store_true")
    parser.add_argument("--resume", action="store_true", help="Restart the retained stopped build container")
    args = parser.parse_args()
    if args.resume and args.stage not in ["toolchain","qt"]:
        parser.error("--resume requires one toolchain or qt stage")
    suite = ROOT / f"artifacts/tests-qt6-{args.target}-llvm21"
    suite.mkdir(parents=True, exist_ok=True)
    (ROOT/"build").mkdir(exist_ok=True)
    spec = importlib.util.spec_from_file_location("sdk_build_lock", ROOT/"scripts/build/ensure-image.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    sources = [p for folder in ["scripts/build/qt6-llvm-sdk","scripts/build/qt6-llvm-probes","scripts/tests/qt6-llvm-sdk"]
               for p in (ROOT/folder).iterdir() if p.is_file()]
    sources += [ROOT/PROFILES[args.target]["dockerfile"], ROOT/"tests/common/moderncpp_checks.h",
                ROOT/"tests/common/moderncpp-required.txt", ROOT/"scripts/tests/require-modern-cpp.py"]
    os_family = args.target.split("-", 1)[0]
    sources.extend((ROOT/"patches/qt6/all").glob("*.patch"))
    sources.extend((ROOT/f"patches/qt6/{os_family}").glob("*.patch"))
    source = source_identity(ROOT)
    record = dict(target=args.target, source_base=source['commit'],
                  source_dirty=source['dirty'], llvm="21.1.8", qt="6.8.5", stages=[],
                  source_sha256={str(p.relative_to(ROOT)).replace("\\","/"):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources})
    try:
        with module.build_lock():
            for phase in (["inputs","toolchain","qt","checks"] if args.stage=="all" else [args.stage]):
                record["stages"].append(stage(args.target, phase, suite, args.wait, args.resume))
                record["updated_utc"] = datetime.now(timezone.utc).isoformat()
                (suite/f"build-{phase}.json").write_text(json.dumps(record,indent=2)+"\n",encoding="utf-8")
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        record["error"] = str(error)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
        (suite/f"error-{stamp}.json").write_text(json.dumps(record,indent=2)+"\n",encoding="utf-8")
        print(f"error: {error}",file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
