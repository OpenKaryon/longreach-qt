# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Workstation paths shared by the Git hooks and the tracked-tree scan."""

import re

# Match drive roots at a token boundary so a Docker bind like $PWD:/src
# remains valid. Repeated separators cover backslashes escaped in JSON.
# Keep system paths and VM guest commands on the system drive usable.
HOST_PATHS = (
    ('host path', re.compile(r'(?i)\b[A-Z]:[\\/](?:Users|Projects|Virtual Machines|YandexDisk)\b')),
    ('host path', re.compile(r'(?i)(?<![\w$])[DE]:[\\/]+')),
    ('host path', re.compile(r'(?i)\b[A-Z]:[\\/]{2,}(?:Users|Projects|Virtual Machines)\b')),
    ('host path', re.compile(r'(?i)(?<![\w./])/(?:mnt/)?[DE]/')),
    ('host path', re.compile(r'(?i)/(?:mnt/)?[A-Z]/(?:Users|Projects|Virtual Machines)/')),
    ('host path', re.compile(r'(?i)/Users/[A-Za-z][\w.-]*/(?:Desktop|Documents|Downloads)\b')),
)


def has_host_path(text):
    if ':' not in text and '/' not in text:
        return False
    return any(pattern.search(text) for _, pattern in HOST_PATHS)
