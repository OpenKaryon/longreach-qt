#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Explicit retention for known Android APK histories and Qt4 legacy trees."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil


def linked(path):
    info = path.lstat()
    return path.is_symlink() or bool(getattr(info, 'st_file_attributes', 0) & 0x400)


def contained_tree(path, root):
    if linked(path) or not path.resolve().is_relative_to(root) or path.resolve() == root:
        raise ValueError('History target is linked or outside its selected root: ' + str(path))
    if path.is_dir():
        for child in path.iterdir():
            contained_tree(child, root)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def candidates(root, kind):
    result = []
    protected = set()
    if kind == 'legacy':
        parents = [root] + [root / ('qt4-android-' + abi) for abi in ('x86', 'x86_64', 'arm64-v8a')]
        for parent in parents:
            if not parent.exists():
                continue
            if parent != root:
                contained_tree_parent = parent.resolve()
                if linked(parent) or not contained_tree_parent.is_relative_to(root):
                    raise ValueError('Linked cache parent')
            for name in ('core', 'quick', 'qt4-donut', 'qt4-donut-quick'):
                state = parent / name / '.longreach-prepared-source.json'
                if state.is_file():
                    reference = json.loads(state.read_text()).get('legacy_archive')
                    if reference:
                        protected.add(Path(reference).resolve())
            for item in parent.iterdir():
                match = re.fullmatch(r'(core|quick|qt4-donut|qt4-donut-quick)\.legacy-[0-9a-f]{32}', item.name)
                if match and item.is_dir() and (item / 'configure').is_file():
                    result.append((str(parent) + '/' + match[1], item))
    else:
        for base in (root, root / 'apk', root / 'apk' / 'extended', root / 'apk' / 'android-extras'):
            if not base.exists():
                continue
            if base != root and (linked(base) or not base.resolve().is_relative_to(root)):
                raise ValueError('Linked APK parent')
            current = {digest(p) for p in base.glob('*.apk') if p.is_file() and not linked(p)}
            for history in (base / 'apk-history', base / 'previous'):
                if not history.exists():
                    continue
                if linked(history):
                    raise ValueError('Linked APK history')
                for item in history.iterdir():
                    if linked(item):
                        raise ValueError('Linked APK history entry')
                    if re.fullmatch(r'[0-9a-f]{64}', item.name) and item.is_dir():
                        files = list(item.iterdir())
                        if not files or any(not f.is_file() or linked(f) or f.suffix != '.apk' or digest(f) != item.name for f in files):
                            raise ValueError('Unverified APK history: ' + str(item))
                        if item.name in current:
                            protected.add(item.resolve())
                        # One content hash can contain more than one profile.
                        group = str(history) + '/' + ','.join(sorted(f.name for f in files))
                        result.append((group, item))
                    elif item.is_file():
                        old = re.fullmatch(r'(.+)-(?:[0-9a-f]{32}|[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})\.apk', item.name)
                        if old:
                            result.append((str(history) + '/' + old[1], item))
    return result, protected


def cleanup(root, kind, keep=2, apply=False):
    if keep < 0:
        raise ValueError('keep must be nonnegative')
    root = root.resolve(strict=True)
    selected, protected = candidates(root, kind)
    groups = {}
    for key, path in selected:
        contained_tree(path, root)
        groups.setdefault(key, []).append(path)
    removed = []
    retained = []
    for paths in groups.values():
        paths.sort(key=lambda p: (p.stat().st_mtime_ns, p.name), reverse=True)
        for index, path in enumerate(paths):
            if index < keep or path.resolve() in protected:
                retained.append(path.relative_to(root).as_posix())
                continue
            contained_tree(path, root)
            if apply:
                if path.is_dir():
                    shutil.rmtree(path)
                else:
                    path.unlink()
            removed.append(path.relative_to(root).as_posix())
    return dict(kind=kind,apply=apply,keep=keep,removed_or_planned=removed,retained=retained)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--kind',choices=('apk','legacy'),required=True)
    p.add_argument('--keep',type=int,default=2)
    p.add_argument('--apply',action='store_true')
    p.add_argument('--lease-held',action='store_true',help='Internal: artifact lease or locked BuildKit cache mount held')
    a = p.parse_args()
    if not a.lease_held:
        p.error('Use the cleanup-history.ps1 wrapper, which holds the required lease')
    print(json.dumps(cleanup(a.root,a.kind,a.keep,a.apply),indent=2))


if __name__ == '__main__':
    main()
