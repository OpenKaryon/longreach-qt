#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Write provenance for an extracted tests/ artifact directory."""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import platform
import re
import runpy
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LICENSE_MATRIX = ROOT / "licenses" / "module-matrix.json"
LINK_INPUTS = ROOT / "licenses" / "link-inputs.json"


source_identity = runpy.run_path(str(ROOT / 'scripts/build/source_identity.py'))['source_identity']


def inspect_image(image):
    raw = subprocess.check_output(["docker", "image", "inspect", image], text=True)
    metadata, = json.loads(raw)
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", metadata["Id"]):
        raise ValueError(f"{image}: expected an immutable image ID")
    labels = metadata["Config"].get("Labels") or {}
    return {"image": image, "image_id": metadata["Id"],
            "revision": labels.get("org.opencontainers.image.revision"),
            "sdk_base": labels.get("org.openkaryon.longreach-qt.sdk-image-id"),
            "inputs_sha256": labels.get("org.openkaryon.longreach-qt.input-sha256")}


def image_openssl_version(image: str, header: str) -> str:
    contents = subprocess.check_output(
        ["docker", "run", "--rm", "--network=none", "--entrypoint", "cat", image, header],
        text=True,
    )
    match = re.search(r'^\s*#\s*define\s+OPENSSL_VERSION_STR\s+"([^"]+)"', contents, re.MULTILINE)
    if match is None:
        raise ValueError(f"OPENSSL_VERSION_STR missing from {header} in {image}")
    return match[1]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def executable_files(out_dir: Path) -> list[dict[str, object]]:
    files: list[dict[str, object]] = []
    for path in sorted(out_dir.iterdir(), key=lambda p: p.name.lower()):
        if not path.is_file():
            continue
        if path.name == "manifest.json":
            continue
        if path.suffix.lower() == ".txt":
            continue
        if path.suffix and path.suffix.lower() != ".exe":
            continue
        files.append({
            "name": path.name,
            "size": path.stat().st_size,
            "sha256": sha256_file(path),
        })
    return files


def smoke_block(runner: str) -> dict[str, str]:
    """Describe how to run what was extracted.

    Only smoke-runner writes a report file and only its output is what
    docs/expected-smoke-warnings.md classifies, so naming either of those beside
    a different runner would point a reader at a file that will not be there.
    """
    block = {"runner": runner}
    if runner == "smoke-runner":
        block["report"] = "smoke-report.txt"
        block["expected_warnings"] = "docs/expected-smoke-warnings.md"
    return block


def license_block(profile: str, qt_version: str, matrix_path: Path,
                  binaries: list[dict[str, object]], image: str) -> dict[str, object]:
    matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
    applications = matrix["applications"]
    qt_major = qt_version.split(".", 1)[0]
    if (profile == "qt4-fixed") != (qt_major == "4"):
        raise ValueError("Qt4 desktop exports require the fixed recipe profile")
    if profile == "lgpl-friendly" and not image.startswith(("qt5-linux-", "qt6-linux-")):
        raise ValueError("Module filtering is only supported by Qt5/Qt6 Linux recipes")
    inventory = json.loads(LINK_INPUTS.read_text(encoding="utf-8"))
    routes = [r["id"] for r in inventory["routes"] if any(
        image == target or image.startswith((target + "-", target + ":")) for target in r["targets"])]
    classified = {}
    for binary in binaries:
        name = Path(str(binary["name"])).stem
        if name in applications:
            item = dict(applications[name])
            if "profile_by_qt" in item:
                item["profile"] = item.pop("profile_by_qt")[qt_major]
                item["gpl_triggers"] = item.pop("gpl_triggers_by_qt")[qt_major]
            classified[name] = {
                "potential_module_profile": item["profile"],
                "potential_gpl_modules": item["gpl_triggers"],
            }
    return {
        "profile": profile,
        "profile_scope": "fixed-recipe" if profile == "qt4-fixed" else "module-selection",
        "matrix_schema": matrix["schema"],
        "matrix_sha256": sha256_file(matrix_path),
        "link_input_inventory_sha256": sha256_file(LINK_INPUTS),
        "recipe_routes_to_review": routes,
        "linked_objects_verified": False,
        "commercial_agreement_verified": False,
        "notice": "Module metadata only. Review link maps and source notices before distribution.",
        "applications": classified,
    }


def main(argv=None, *, artifact_path=None, files=None, images=None, source=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, help="artifact directory")
    parser.add_argument("--image", required=True, help="Docker image the tests were extracted from")
    parser.add_argument("--qt-version", required=True)
    openssl = parser.add_mutually_exclusive_group(required=True)
    openssl.add_argument("--openssl-version")
    openssl.add_argument("--openssl-header", help="OpenSSL version header in the Docker image")
    parser.add_argument("--tls-backend", choices=("schannel", "securetransport"))
    parser.add_argument("--manifest-name", default="manifest.json")
    # --kind names the kit that built the artifact. --runner keeps the report
    # file and expected-warnings document pointing at smoke-runner's.
    parser.add_argument("--kind", default="qt5-build-kit-tests")
    parser.add_argument("--runner", default="smoke-runner")
    parser.add_argument("--license-profile", choices=("lgpl-friendly", "gpl-enabled", "commercial-qt", "qt4-fixed"),
                        default="gpl-enabled")
    parser.add_argument("--license-matrix", type=Path, default=DEFAULT_LICENSE_MATRIX)
    ns = parser.parse_args(argv)
    images = images or {ns.image: inspect_image(ns.image)}
    sdk = images[ns.image]
    openssl_version = ns.openssl_version
    if ns.openssl_header:
        try:
            openssl_version = image_openssl_version(sdk["image_id"], ns.openssl_header)
        except (OSError, subprocess.CalledProcessError, ValueError) as exc:
            parser.error(str(exc))

    if ns.tls_backend and openssl_version != "none":
        parser.error("System TLS backends must specify --openssl-version none")
    out_dir = Path(ns.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    git = source_identity(ROOT)
    if source is not None and git != source:
        raise ValueError("Recipe checkout changed during export")
    binaries = executable_files(out_dir)
    if files:
        for record in files:
            parts = Path(record["path"]).parts
            if len(parts) == 4 and parts[1:3] == ("Contents", "MacOS"):
                binaries.append({"name": parts[-1], "size": record["size"], "sha256": record["sha256"]})
    manifest = {
        "schema": 1,
        "kind": ns.kind,
        "build_attempt": os.environ.get("LONGREACH_BUILD_ATTEMPT"),
        "generated_at": _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat(),
        "image": ns.image,
        "qt_version": ns.qt_version,
        "openssl_version": openssl_version,
        "tls_backend": ns.tls_backend or ("openssl" if openssl_version != "none" else None),
        "git": git,
        "image_id": sdk["image_id"],
        "images": list(images.values()),
        "host": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
        },
        "artifact": {
            "path": os.fspath(artifact_path or out_dir),
            "files": files,
            "binaries": binaries,
        },
        "smoke": smoke_block(ns.runner),
        "licensing": license_block(ns.license_profile, ns.qt_version,
                                   ns.license_matrix, binaries, ns.image),
    }

    target = out_dir / ns.manifest_name
    target.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"manifest written to {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
