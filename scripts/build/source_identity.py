# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Report the exact checkout identity or explicit unknowns for source archives."""
import os
from pathlib import Path
import re
import subprocess


def source_identity(root):
    root = Path(root).resolve()
    unknown = dict(commit=None, branch=None, dirty=None)
    if not (root / '.git').exists():
        return unknown
    env = os.environ.copy()
    for key in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_COMMON_DIR'):
        env.pop(key, None)

    def git(*args):
        return subprocess.check_output(['git', '--no-optional-locks', '-C', str(root), *args],
                                       env=env, text=True, encoding='utf-8', errors='replace',
                                       stderr=subprocess.DEVNULL).strip()

    try:
        if Path(git('rev-parse', '--show-toplevel')).resolve() != root:
            return unknown
        commit = git('rev-parse', '--verify', 'HEAD')
        if not re.fullmatch('[a-f0-9]{40}', commit):
            return unknown
        branch = git('rev-parse', '--abbrev-ref', 'HEAD')
        dirty = bool(git('status', '--porcelain', '--untracked-files=normal'))
        if commit != git('rev-parse', '--verify', 'HEAD'):
            return unknown
        return dict(commit=commit, branch=branch, dirty=dirty)
    except (OSError, subprocess.CalledProcessError):
        return unknown


def revision(identity):
    return identity['commit'] if identity['dirty'] is False else 'unknown'
