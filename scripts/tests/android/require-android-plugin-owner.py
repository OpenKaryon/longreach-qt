# SPDX-License-Identifier: GPL-3.0-or-later
"""Require the bounded real-plugin owner/TLS protocol; exit evidence is separate."""
import argparse
from pathlib import Path
import re

CHECKS = ('packaged-library', 'metadata', 'instance-interface', 'worker-joined',
          'tls-destructor-before-unload', 'unload-after-join')
PROTOCOL = (
    'PLUGIN_TLS_OWNER: path_source=android-application-nativeLibraryDir context_valid=1 info_valid=1 absolute_directory=1 probe_present=1',
    'PLUGIN_TLS_OWNER: protocol=1 joined=1 return=43 tls_before_unload=1 object_before_unload=0 loaded_before_unload=1',
    'PLUGIN_TLS_OWNER: unload_after_join=1 loaded_after_unload=0 object_after_unload=1 tls_after_unload=1 live_TLS_unload_executed=0 callback_after_unmapping_invoked=0',
)


def validate(text):
    outcomes = re.findall(r'^(PASS|FAIL|SKIP): (.+?)\s*$', text, re.M)
    if outcomes != [('PASS', 'plugin-owner/' + name) for name in CHECKS]:
        raise ValueError('Plugin owner requires six ordered checks without FAIL/SKIP')
    if re.findall(r'^PLUGIN_TLS_OWNER: [^\r\n]*', text, re.M) != list(PROTOCOL):
        raise ValueError('Plugin owner/TLS observations differ from the bounded protocol')
    if re.findall(r'^(---- [^\r\n]* ----)[ \t]*$', text, re.M) != ['---- plugin-tls-owner: 6 passed, 0 failed, 0 skipped ----']:
        raise ValueError('Plugin owner summary differs from six explicit results')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stdout', type=Path)
    args = parser.parse_args(argv)
    try:
        validate(args.stdout.read_text(encoding='utf-8-sig'))
    except (OSError, ValueError) as error:
        parser.exit(1, str(error) + '\n')
    print('Plugin/TLS owner protocol: PASS; no live-TLS unload, OS unmapping or full-suite qualification')


if __name__ == '__main__':
    main()
