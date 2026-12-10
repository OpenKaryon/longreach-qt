# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Attach validated host build inputs after the shared target metadata is written."""
import argparse
import hashlib
import json
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def attach(report, dependencies, dependency_recipe, qt_host_root=None):
    fields = ('host_dependencies', 'host_dependencies_recipe_sha256',
              'host_provenance_recipe_sha256', 'qt_host_tools_sha256')
    if any(field in report for field in fields):
        raise ValueError('Host provenance was already attached to this report')
    result = dict(report)
    result['host_dependencies'] = dependencies
    result['host_dependencies_recipe_sha256'] = digest(dependency_recipe)
    result['host_provenance_recipe_sha256'] = digest(Path(__file__))
    if qt_host_root is not None:
        result['qt_host_tools_sha256'] = {
            name: digest(qt_host_root / relative)
            for name, relative in [('moc', 'libexec/moc'), ('qsb', 'bin/qsb')]}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    parser.add_argument('--dependencies', type=Path, required=True)
    parser.add_argument('--dependency-recipe', type=Path, required=True)
    parser.add_argument('--qt-host-root', type=Path)
    args = parser.parse_args()
    result = attach(json.loads(args.report.read_text()), json.loads(args.dependencies.read_text()),
                    args.dependency_recipe, args.qt_host_root)
    args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print('Attached host build inputs; target runtime metadata remains shared')


if __name__ == '__main__': main()
