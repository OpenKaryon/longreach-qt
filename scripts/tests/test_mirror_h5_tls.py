# SPDX-License-Identifier: GPL-3.0-or-later
"""A local TLS stage selection must never hide an external FROM."""
import importlib.util
from pathlib import Path
import unittest

SPEC = importlib.util.spec_from_file_location("mirror_h5", Path(__file__).resolve().parents[1] / "fetch/mirror.py")
MIRROR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MIRROR)


class H5TlsStages(unittest.TestCase):
    def test_both_stages_are_required(self):
        for stages in (set(), {"tls-schannel"}, {"tls-openssl"}):
            self.assertFalse(MIRROR.is_h5_tls_stage("tls-${H5_TLS}", stages))
        self.assertTrue(MIRROR.is_h5_tls_stage("tls-${H5_TLS}", {"tls-schannel", "tls-openssl"}))

    def test_other_sources_are_not_exempt(self):
        for source in ("tls-${OTHER}", "ubuntu:latest", "${BASE_REGISTRY}/tls-${H5_TLS}", "tls-openssl"):
            self.assertFalse(MIRROR.is_h5_tls_stage(source, {"tls-schannel", "tls-openssl"}))
