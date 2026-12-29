#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Install the shared examples on one iOS Simulator and collect selftest evidence."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import tempfile
import uuid

SUMMARY = re.compile(r"^---- (.+): (\d+) passed, (\d+) failed, (\d+) skipped ----$", re.M)
RESULT_ARTIFACT = "selftest-results.txt"
VERSION = re.compile(r"^OBSERVE: runtime/qt-version - compiled=(\S+) runtime=(\S+)$", re.M)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def run(command, timeout, environment=None):
    try:
        process = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 text=True, timeout=timeout, env=environment)
        return dict(command=command, exit_code=process.returncode, output=process.stdout)
    except subprocess.TimeoutExpired as error:
        data = error.stdout or b""
        if isinstance(data, bytes):
            data = data.decode(errors="replace")
        return dict(command=command, exit_code=None, timed_out=True, output=data)


def boot_succeeded(boot):
    # Xcode 15.2 can return zero even after a terminal migration failure.
    # Preserve the command's status and transcript for diagnosis.
    return (boot["exit_code"] == 0 and not boot.get("timed_out")
            and not re.search(r"^[ \t]*Data Migration Failed[ \t\r]*$", boot["output"], re.M))


def parse_selftest(result, expected):
    text = result["output"]
    summaries = SUMMARY.findall(text)
    versions = VERSION.findall(text)
    counts = {name: len(re.findall("^" + name + ": ", text, re.M))
              for name in ("PASS", "FAIL", "SKIP")}
    rows = re.findall(r"^(PASS|FAIL|SKIP): ([^\n]+)$", text, re.M)
    named = {line.split(" - ", 1)[0]: status for status, line in rows}
    verdict = dict(passed=False, counts=counts, named_checks=named,
                   unique_named_checks=len(named) == len(rows),
                   skips=[line for line in text.splitlines() if line.startswith("SKIP: ")])
    if len(summaries) != 1 or len(versions) != 1:
        verdict["reason"] = "Expected one complete summary and one runtime Qt identity"
        return verdict
    suite, passed, failed, skipped = summaries[0]
    compiled, runtime = versions[0]
    verdict.update(suite=suite, compiled_qt=compiled, runtime_qt=runtime,
                   summary=dict(passed=int(passed), failed=int(failed), skipped=int(skipped)))
    verdict["passed"] = (result["exit_code"] == 0 and not result.get("timed_out")
                         and compiled == expected and runtime == expected
                         and int(passed) > 0 and int(failed) == 0
                         and verdict["unique_named_checks"]
                         and [counts["PASS"], counts["FAIL"], counts["SKIP"]]
                         == [int(passed), int(failed), int(skipped)])
    return verdict


GALLERY = "quick-qml-gallery"
GALLERY_FRAMES = ["quick-gallery.png"] + [f"quick-gallery-{i:02}.png" for i in range(1, 14)]


def gallery_evidence(verdict, text, artifacts):
    # The API selftest can pass without ever opening the gallery window.
    checks = {"qml/gallery-" + name for name in (
        "section-count", "first-frame", "controls-fit", "popup-controls-fit",
        "table-delegates", "shader/08", "shader/09", "particle-pixels")}
    checks.update(f"qml/gallery-{kind}/{i:02}" for i in range(14)
                  for kind in ("layout", "pixels", "artifact"))
    missing = sorted(name for name in checks if verdict["named_checks"].get(name) != "PASS")
    images = {a["name"] for a in artifacts if a["bytes"] > 0}
    missing_frames = sorted(set(GALLERY_FRAMES) - images)

    def observation(key):
        values = re.findall(r"^OBSERVE: " + re.escape(key) + r" - (.*)$", text, re.M)
        return values[0] if len(values) == 1 else ""

    # Keep the application thresholds. Qt5 can draw correctly even when
    # ShaderEffect reports Error, so record status without reinterpreting it.
    renderer = observation("qml/gallery-renderer")
    shaders = {}
    for page in ("08", "09"):
        value = observation("qml/shader-output/" + page)
        match = re.match(r"status=(-?\d+) shader pixels=(\d+) green=(\d+) blue=(\d+)\b", value)
        if match:
            shaders[page] = dict(zip(("status", "pixels", "green", "blue"), map(int, match.groups())))
    particle = re.fullmatch(r"cyan particle pixels=(\d+)", observation("qml/particle-pixels"))
    cyan = int(particle[1]) if particle else None
    passed = (verdict["passed"] and verdict.get("suite") == "quick-qml-gallery-render"
              and verdict["summary"] == dict(passed=len(checks), failed=0, skipped=0)
              and not missing and len(verdict["named_checks"]) == len(checks)
              and not missing_frames and renderer == "backend=graphics"
              and len(shaders) == 2 and all(s["pixels"] > 50 for s in shaders.values())
              and shaders["08"]["green"] > 50 and shaders["08"]["blue"] > 50
              and cyan is not None and cyan > 3)
    return dict(passed=passed, missing_passes=missing, missing_frames=missing_frames,
                renderer=renderer, shaders=shaders, particle_state=observation("qml/particle-state"),
                cyan_particle_pixels=cyan)


def local_socket_environment(environment):
    # Foundation may ignore TMPDIR in a Simulator app. Pass an explicit Unix
    # socket directory to the shared examples without changing their temp root.
    directory = Path(tempfile.mkdtemp(prefix="lrqt-ipc-", dir="/tmp")).resolve()
    child = environment.copy()
    child["SIMCTL_CHILD_LONGREACH_LOCAL_SOCKET_DIR"] = str(directory)
    info = directory.stat()
    return child, dict(path=str(directory), uid=info.st_uid, mode=oct(info.st_mode & 0o777))


@contextlib.contextmanager
def local_socket_scope(environment):
    child, info = local_socket_environment(environment)
    directory = Path(info["path"])
    identity = directory.stat()
    info["cleanup"] = "pending"
    try:
        yield child, info
    finally:
        if info.get("retain_reason"):
            # A visual launch, or an unconfirmed termination, may still use it.
            info["cleanup"] = "retained"
        else:
            # Delete only the exact absolute directory this scope created.
            # Check its identity again before recursively removing socket files.
            current = directory.stat()
            if (not directory.is_absolute() or directory.is_symlink()
                    or directory.resolve() != directory
                    or not directory.name.startswith("lrqt-ipc-")
                    or (current.st_dev, current.st_ino) != (identity.st_dev, identity.st_ino)):
                raise ValueError("Owned IPC directory changed before cleanup")
            shutil.rmtree(directory)
            info["cleanup"] = "removed"


def installed_identity(device, item, executable):
    lookup = run(["xcrun", "simctl", "get_app_container", device, item["bundle_id"], "app"], 30)
    identity = dict(lookup=lookup, verified=False)
    if lookup["exit_code"] != 0:
        return identity
    app = Path(lookup["output"].strip())
    if not app.is_absolute() or app.suffix != ".app":
        identity["error"] = "Expected an absolute app container path"
        return identity
    try:
        info = plistlib.loads((app / "Info.plist").read_bytes())
        if (not isinstance(info, dict) or info.get("CFBundleIdentifier") != item["bundle_id"]
                or info.get("CFBundleExecutable") != executable):
            identity["error"] = "Installed bundle identity mismatch"
            return identity
        identity["sha256"] = sha256(app / executable)
        identity["verified"] = identity["sha256"] == item["executable_sha256"]
    except (OSError, ValueError, plistlib.InvalidFileException) as error:
        identity["error"] = str(error)
    return identity


def lifecycle_verdict(data, run_id, pid):
    """Match the interactive TableView sequence without inferring pixels or physical input."""
    if not data.endswith(b"\n") or len(data.splitlines()) >= 512:
        raise ValueError("Missing, incomplete or capped lifecycle trace")
    milestones = {}
    landscapes = set()
    for i, line in enumerate(data.splitlines()):
        event = json.loads(line)
        if (not isinstance(event, dict) or event.get("run") != run_id or event.get("pid") != pid
                or event.get("index") != i or any(type(event.get(k)) is not int for k in
                ("pid", "index", "section", "state", "orientation", "width", "height"))
                or ("checked" in event and type(event["checked"]) is not bool)):
            raise ValueError(f"Lifecycle identity, sequence or field mismatch at event {i}")
        active = event["state"] == 4  # Qt::ApplicationActive
        width, height = event["width"], event["height"]
        orientation = event["orientation"]
        portrait = orientation == 1 and 0 < width < height
        check = event.get("checked")
        if "controls" not in milestones:
            if active and portrait and event["section"] == 0:
                milestones["controls"] = i
            continue
        if event["section"] != 6:
            if "table" in milestones:
                raise ValueError(f"TableView selection lost at event {i}")
            continue
        if "table" not in milestones:
            if active and portrait and check is True:
                milestones["table"] = i
        elif "edit" not in milestones:
            if active and portrait and check is False:
                milestones["edit"] = i
        elif check is True and "resume" not in milestones:
            raise ValueError(f"Checkbox reset before resume at event {i}")
        elif event["state"] == 0:  # Both iOS plugins map background to ApplicationSuspended.
            if "portrait" not in milestones or "resume" in milestones:
                raise ValueError("Unexpected suspension")
            milestones["suspend"] = i
        elif active and check is False:
            if "suspend" in milestones and portrait:
                milestones.setdefault("resume", i)
            elif orientation in (2, 8) and 0 < height < width:
                landscapes.add(orientation)
                milestones.setdefault(f"landscape_{orientation}", i)
            elif portrait and len(landscapes) == 2:
                milestones.setdefault("portrait", i)
        elif active and portrait and check is True and "resume" in milestones:
            milestones["edited_again"] = i
    return dict(passed="edited_again" in milestones, milestones=milestones, events=i + 1)


def collect_lifecycle(output, probe, launch, run_id):
    receipt = dict(passed=False, run_id=run_id)
    match = re.fullmatch(re.escape(probe["bundle_id"]) + r": ([1-9][0-9]*)", launch["output"].strip())
    container = probe.get("data_container", {})
    if not match or container.get("exit_code") != 0 or not Path(container["output"].strip()).is_absolute():
        return dict(receipt, error="Missing visual PID or application container")
    receipt["pid"] = int(match[1])
    path = Path(container["output"].strip()) / "Documents" / "longreach" / run_id / "gallery-lifecycle.jsonl"
    try:
        input("Portrait: TableView, uncheck Alpha. Rotate both ways, return to portrait. "
              "Background, resume, check Alpha, then press Enter here: ")
        with path.open("rb") as stream:
            data = stream.read(128 * 1024 + 1)
        if len(data) > 128 * 1024:
            raise ValueError("Oversized lifecycle trace")
        with (output / path.name).open("xb") as stream:
            stream.write(data)
        receipt["sha256"] = hashlib.sha256(data).hexdigest()
        receipt.update(lifecycle_verdict(data, run_id, receipt["pid"]))
    except (OSError, EOFError, ValueError) as error:
        receipt["error"] = str(error) or "Interactive confirmation missing"
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--device", required=True, help="Installed iOS Simulator UUID")
    parser.add_argument("--output", type=Path, required=True, help="Fresh evidence directory")
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--env", action="append", default=[], metavar="KEY=VALUE",
                        help="Environment for the example, passed through SIMCTL_CHILD_")
    parser.add_argument("--open-after", help="Manifest app name to leave open for visual checks")
    parser.add_argument("--qml-gallery", action="store_true",
                        help="Run only the Qt5/6 rendering check, with all fourteen gallery frames")
    parser.add_argument("--trace-lifecycle", action="store_true",
                        help="Wait for a manual rotation and resume check in the reopened gallery")
    args = parser.parse_args()
    if args.trace_lifecycle and not (args.qml_gallery and args.open_after == GALLERY):
        parser.error("--trace-lifecycle requires --qml-gallery --open-after quick-qml-gallery")
    if args.timeout <= 0 or args.timeout > 1800:
        parser.error("--timeout must be between 1 and 1800 seconds")
    if args.output.exists():
        parser.error("Output already exists; preserve earlier evidence")
    manifest_path = args.manifest.resolve()
    manifest = json.loads(manifest_path.read_text())
    apps = manifest["apps"]
    if not apps or len({item["name"] for item in apps}) != len(apps):
        parser.error("Manifest must name at least one distinct example")
    if args.qml_gallery:
        apps = [item for item in apps if item["name"] == GALLERY]
        if not apps or apps[0].get("result_artifact") != RESULT_ARTIFACT or not (
                apps[0].get("qt_version", "").startswith(("5.", "6."))
                and apps[0].get("platform") == "iPhoneSimulator"
                and apps[0].get("architecture") == "x86_64"):
            parser.error("--qml-gallery requires the exported Qt5/6 x86_64 Simulator gallery with a report")
        # Retain identity and all existing requirements from the original manifest.
        apps = [dict(apps[0], arguments=["--gallery-selftest"],
                     required_artifacts=apps[0].get("required_artifacts", []) + GALLERY_FRAMES)]
    if args.open_after and args.open_after not in {item["name"] for item in apps}:
        parser.error("--open-after must name a manifest example")
    prepared = []
    for item in apps:
        if "result_artifact" in item and item["result_artifact"] != RESULT_ARTIFACT:
            parser.error("Unsupported selftest result artifact")
        app = (manifest_path.parent / item["bundle"]).resolve()
        if manifest_path.parent not in app.parents or app.suffix != ".app":
            parser.error("Bundles must be under the manifest directory")
        with (app / "Info.plist").open("rb") as stream:
            info = plistlib.load(stream)
        executable = info["CFBundleExecutable"]
        if Path(executable).name != executable or not executable:
            parser.error("Invalid bundle executable")
        if info["CFBundleIdentifier"] != item["bundle_id"]:
            parser.error("Bundle identifier mismatch")
        if not re.fullmatch(re.escape("org.openkaryon.longreach-qt.") + r"[A-Za-z0-9.-]+", item["bundle_id"]):
            parser.error("Only the Longreach example bundle namespace is supported")
        if sha256(app / executable) != item["executable_sha256"]:
            parser.error("Bundle executable SHA256 mismatch")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", item["name"]):
            parser.error("Invalid example name")
        prepared.append((item, app, executable))
    environment = os.environ.copy()
    environment.pop("SIMCTL_CHILD_LONGREACH_GALLERY_LIFECYCLE", None)
    for setting in args.env:
        key, separator, value = setting.partition("=")
        if not separator or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            parser.error("--env must be KEY=VALUE")
        if key in ("LONGREACH_ARTIFACT_RUN", "LONGREACH_LOCAL_SOCKET_DIR",
                    "LONGREACH_SELFTEST_REPORT", "LONGREACH_GALLERY_LIFECYCLE"):
            parser.error(key + " is generated by the runner")
        environment["SIMCTL_CHILD_" + key] = value
    args.output.mkdir(parents=True)
    report = dict(device=args.device, manifest_sha256=sha256(manifest_path),
                  environment=args.env, probes=[], passed=False,
                  boot=run(["xcrun", "simctl", "bootstatus", args.device, "-b"], 300))
    if args.qml_gallery:
        report["mode"] = "qml-gallery"
    report["boot"]["passed"] = boot_succeeded(report["boot"])
    if report["boot"]["passed"]:
        for item, app, executable in prepared:
            run_id = uuid.uuid4().hex
            with local_socket_scope(environment) as (child_environment, socket_directory):
                child_environment["SIMCTL_CHILD_LONGREACH_ARTIFACT_RUN"] = run_id
                if item.get("result_artifact"):
                    child_environment["SIMCTL_CHILD_LONGREACH_SELFTEST_REPORT"] = "1"
                entry = dict(name=item["name"], bundle_id=item["bundle_id"],
                             artifact_run_id=run_id, local_socket_directory=socket_directory,
                             result_channel="console",
                             executable_sha256=item["executable_sha256"],
                             install=run(["xcrun", "simctl", "install", args.device, str(app)], 90),
                             passed=False)
                if entry["install"]["exit_code"] == 0:
                    entry["installed"] = installed_identity(args.device, item, executable)
                if entry.get("installed", {}).get("verified"):
                    socket_directory["retain_reason"] = "Application launch outcome is unknown"
                    launch = run(["xcrun", "simctl", "launch", "--console", "--terminate-running-process",
                                  args.device, item["bundle_id"], *item.get("arguments", ["--selftest"])],
                                 args.timeout, child_environment)
                    launch["exit_code_scope"] = "simctl"
                    entry["launch"] = launch
                    if not launch.get("timed_out"):
                        socket_directory.pop("retain_reason", None)
                    entry["verdict"] = parse_selftest(launch, item["qt_version"])
                    entry["passed"] = entry["verdict"]["passed"]
                    if launch.get("timed_out"):
                        entry["terminate"] = run(["xcrun", "simctl", "terminate", args.device,
                                                  item["bundle_id"]], 30)
                        if entry["terminate"]["exit_code"] == 0:
                            socket_directory.pop("retain_reason", None)
                        else:
                            socket_directory["retain_reason"] = "Application termination is unconfirmed"
                    container = run(["xcrun", "simctl", "get_app_container", args.device,
                                     item["bundle_id"], "data"], 30)
                    entry["data_container"] = container
                    entry["artifacts"] = []
                    if container["exit_code"] == 0:
                        source = Path(container["output"].strip()) / "Documents" / "longreach" / run_id
                        destination = args.output / item["name"] / "artifacts"
                        destination.mkdir(parents=True)
                        if source.is_dir():
                            for path in sorted(source.iterdir()):
                                if path.is_file() and not path.is_symlink():
                                    shutil.copyfile(path, destination / path.name)
                                    entry["artifacts"].append(dict(name=path.name, bytes=path.stat().st_size,
                                                                   sha256=sha256(path)))
                    names = {artifact["name"] for artifact in entry["artifacts"]}
                    required = set(item.get("required_artifacts", []))
                    result_artifact = item.get("result_artifact")
                    if result_artifact:
                        required.add(result_artifact)
                        entry["result_channel"] = "report-artifact"
                        entry["console_verdict"] = entry["verdict"]
                        entry["verdict"] = dict(passed=False, reason="Missing required isolated selftest report")
                        if result_artifact in names:
                            path = destination / result_artifact
                            output = path.read_text(encoding="utf-8")
                            entry["result_report"] = dict(name=result_artifact, sha256=sha256(path), output=output)
                            entry["verdict"] = parse_selftest(dict(launch, output=output), item["qt_version"])
                        entry["passed"] = entry["verdict"]["passed"]
                    missing = sorted(required - names)
                    entry["missing_artifacts"] = missing
                    entry["passed"] = entry["passed"] and not missing
                    if args.qml_gallery and "result_report" in entry:
                        entry["gallery"] = gallery_evidence(
                            entry["verdict"], entry["result_report"]["output"], entry["artifacts"])
                        entry["passed"] = entry["passed"] and entry["gallery"]["passed"]
            report["probes"].append(entry)
            write_json(args.output / (item["name"] + ".json"), entry)
            print(item["name"], "PASS" if entry["passed"] else "FAIL", flush=True)
    report["passed"] = len(report["probes"]) == len(prepared) and all(
        entry["passed"] for entry in report["probes"])
    if args.open_after:
        item, _, executable = next(row for row in prepared if row[0]["name"] == args.open_after)
        probe = next((p for p in report["probes"] if p["name"] == args.open_after), None)
        visual = dict(verified=False, error="No verified install in this run")
        if probe and probe.get("installed", {}).get("verified"):
            # Another install can replace the app while the rest of the suite runs.
            visual = installed_identity(args.device, item, executable)
        report["visual_install"] = visual
        if visual["verified"]:
            visual_run = uuid.uuid4().hex
            environment["SIMCTL_CHILD_LONGREACH_ARTIFACT_RUN"] = visual_run
            if args.trace_lifecycle:
                environment["SIMCTL_CHILD_LONGREACH_GALLERY_LIFECYCLE"] = "1"
            with local_socket_scope(environment) as (visual_environment, socket_directory):
                report["opened_for_visual_local_socket_directory"] = socket_directory
                socket_directory["retain_reason"] = "Visual application may still be running"
                report["opened_for_visual_check"] = run(
                    ["xcrun", "simctl", "launch", "--terminate-running-process", args.device,
                     item["bundle_id"]], 30, visual_environment)
            report["opened_for_visual_check"]["exit_code_scope"] = "simctl"
            if report["opened_for_visual_check"]["exit_code"] != 0:
                report["passed"] = False
            elif args.trace_lifecycle:
                report["lifecycle"] = collect_lifecycle(
                    args.output, probe, report["opened_for_visual_check"], visual_run)
                report["passed"] = report["passed"] and report["lifecycle"]["passed"]
        else:
            report["passed"] = False
    write_json(args.output / "results.json", report)
    print("Native example results:", report["passed"], flush=True)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
