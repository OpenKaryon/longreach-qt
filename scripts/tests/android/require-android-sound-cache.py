# SPDX-License-Identifier: GPL-3.0-or-later
"""Require the WAV diagnostic's pre-exit phases, separately from process exit."""
import argparse
import re
from pathlib import Path

QT6_PHASES = (
    'SOUND_CACHE: protocol=1',
    'SOUND_CACHE: wav=pcm-s16le-8000-mono',
    'SOUND_CACHE: ready=1',
    'SOUND_CACHE: playing=1',
    'SOUND_CACHE: destroyed=1',
    'SOUND_CACHE: return=0',
)


QT5_PHASES = (
    'SOUND_CACHE: protocol=2',
    'SOUND_CACHE: wav=pcm-s16le-8000-mono',
    'SOUND_CACHE: cancelled-null=1',
    'SOUND_CACHE: ready=1',
    'SOUND_CACHE: playing=1',
    'SOUND_CACHE: destroyed=1',
    'SOUND_CACHE: return=0',
)


def validate_shutdown(lines, pid):
    # Android brief logcat can contain diagnostics from unrelated processes.
    ignored = re.compile(rf'^[VDIWEF]/libOpenSLES\s*\(\s*{int(pid)}\):\s*Object::Destroy\(.*?\) for engine ignored\b')
    if any(ignored.match(line) for line in lines):
        raise ValueError('OpenSL ES refused to destroy the application audio engine')


def validate(text, qt_major=5):
    expected = {5: QT5_PHASES, 6: QT6_PHASES}[qt_major]
    lines = [line.strip() for line in text.splitlines()]
    if any(line.startswith('FAIL:') for line in lines):
        raise ValueError('Sound-cache diagnostic reported a failure')
    if tuple(line for line in lines if line.startswith('SOUND_CACHE:')) != expected:
        raise ValueError('Missing, duplicate, unordered or incorrect sound-cache pre-exit phases')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stdout', type=Path)
    parser.add_argument('--qt-major', choices=(5, 6), type=int, default=5)
    args = parser.parse_args()
    try:
        validate(args.stdout.read_text(encoding='utf-8-sig'), args.qt_major)
    except (OSError, ValueError) as error:
        parser.exit(1, str(error) + '\n')
    print('Sound-cache pre-exit protocol: PASS; process exit needs separate proof')


if __name__ == '__main__':
    main()
