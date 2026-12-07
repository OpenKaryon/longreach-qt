# SPDX-License-Identifier: GPL-3.0-or-later
"""Collect one input-controlled compass direction without full qualification."""
import importlib.util
from pathlib import Path
_spec=importlib.util.spec_from_file_location('api21_compass_diagnostic',Path(__file__).with_name('android-api21-diagnostic.py'))
_shared=importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_shared)
base,_identity=_shared.base,_shared._identity

def collect(root,name,abi,artifact_lease_held=False):
    return _shared.collect(root,name,abi,'compass',artifact_lease_held)

def main(argv=None):
    _shared.main('compass',argv)

if __name__=='__main__': main()
