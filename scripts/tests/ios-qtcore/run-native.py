#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Run the Core control on an explicitly selected, installed iOS Simulator."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

CHECKS = {
    "runtime-version", "llvm21-cxx23", "unicode-utf8", "json-roundtrip",
    "temporary-directory", "file-write-read", "queued-signal-slot", "timer",
    "qthread", "worker-to-main-queued-invoke", "event-loop",
}


def run(command, timeout):
    try:
        process = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 text=True, timeout=timeout)
        return dict(command=command, exit_code=process.returncode, output=process.stdout)
    except subprocess.TimeoutExpired as error:
        data = error.stdout or b""
        if isinstance(data, bytes):
            data = data.decode(errors="replace")
        return dict(command=command, exit_code=None, timed_out=True, output=data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", required=True, help="Installed Simulator UUID")
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--sha256", required=True, help="Digest from the build inputs.json")
    parser.add_argument("--expected-version", choices=["5.15.19", "6.8.5"], required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    binary = args.binary.resolve()
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    if digest != args.sha256.lower():
        parser.error("Binary SHA256 mismatch")
    if args.output.exists():
        parser.error("Output already exists; choose a fresh evidence file")
    binary.chmod(binary.stat().st_mode | 0o100)
    report = dict(binary_sha256=digest, expected_version=args.expected_version,
                  boot=run(["xcrun", "simctl", "bootstatus", args.device, "-b"], 300),
                  passed=False)
    if report["boot"]["exit_code"] == 0:
        probe = run(["xcrun", "simctl", "spawn", args.device, str(binary)], 45)
        report["probe"] = probe
        results = [line[7:] for line in probe["output"].splitlines() if line.startswith("RESULT ")]
        if len(results) == 1:
            try:
                result = json.loads(results[0])
                report["result"] = result
                checks = result.get("checks", [])
                report["passed"] = (
                    probe["exit_code"] == 0 and result.get("passed") is True
                    and result.get("qt_version") == args.expected_version
                    and result.get("compiler", "").startswith("21.")
                    and len(checks) == len(CHECKS)
                    and {item["name"] for item in checks} == CHECKS
                    and all(item["passed"] is True for item in checks))
            except (ValueError, KeyError, TypeError):
                report["passed"] = False
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
