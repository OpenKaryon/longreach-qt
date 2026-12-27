#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""CI harness for smoke decisions with synthetic callbacks and marker lines."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]

HARNESS = r'''
#include <cassert>
#include <cmath>
#include <set>
#include <string>
#include "tests/quick-qml-gallery/native-texture-result.h"
#include "tests/qt-selftest/wayland-markers.h"

struct AVPlayerItem { float gain = -1; };
struct AVFMediaPlayerSession {
    int level = 35;
    bool muted = false;
    bool isMuted() const { return muted; }
    int volume() const { return level; }
};
static void writeGain(AVPlayerItem *item, float value) { item->gain = value; }
// ITEM_GAIN

struct Lines : std::set<std::string> {
    bool contains(const char *name) const { return count(name) != 0; }
};

using qreal = double;
static qreal qRadiansToDegrees(double value) { return value * 180 / std::acos(-1.0); }
static bool qFuzzyCompare(double a, double b) { return std::abs(a - b) < 1e-8; }
struct Test {
    struct Event { int status = 0; } m_accelerometerEvent, m_magneticEvent;
    struct Reading {
        double heading = 0, calibration = 0;
        double azimuth() const { return heading; }
        double calibrationLevel() const { return calibration; }
        void setAzimuth(double value) { heading = value; }
        void setCalibrationLevel(double value) { calibration = value; }
    } m_reader;
    Test *sensor() { return this; }
    bool skipDuplicates() const { return skip; }
    bool skip = true;
    bool m_hasReading = false;
    int notifications = 0;
    void newReadingAvailable() { ++notifications; }
    void sample(double Hy, double My) {
        // COMPASS
    }
};

int main() {
    AVPlayerItem current, replacement;
    AVFMediaPlayerSession session;
    applyLegacyGain(nullptr, &session, writeGain);
    applyLegacyGain(&current, &session, writeGain);
    assert(current.gain == 0.35f);
    session.muted = true;
    applyLegacyGain(&current, &session, writeGain);
    session.level = 60;
    applyLegacyGain(&replacement, &session, writeGain);
    assert(current.gain == 0 && replacement.gain == 0);
    session.muted = false;
    applyLegacyGain(&replacement, &session, writeGain);
    assert(current.gain == 0 && replacement.gain == 0.60f);
    // A non-null handle from an inactive API cannot establish support.
    assert(nativeTextureResult(false, false, true, true) == 77);
    assert(nativeTextureResult(false, false, true, false) == 77);
    assert(nativeTextureResult(false, true, false, false) == 77);
    assert(nativeTextureResult(true, false, true, false) == 4);
    assert(nativeTextureResult(true, false, false, false) == 4);
    assert(nativeTextureResult(true, true, true, true) == 4);
    assert(nativeTextureResult(true, false, true, true) == 0);
    Lines lines;
    lines.insert("CLIENT");
    lines.insert("TOPLEVEL_V6");
    lines.insert("POPUP_V6");
    assert(hasShellEvents(lines, true));
    assert(!hasShellEvents(lines, false));
    lines.insert("TOPLEVEL");
    assert(!hasShellEvents(lines, false));
    lines.insert("POPUP");
    assert(hasShellEvents(lines, false));
    Test compass;
    compass.sample(1, 1);
    compass.sample(1, 1);
    compass.sample(1, 0);
    assert(compass.notifications == 2 && qFuzzyCompare(compass.m_reader.azimuth(), 90));
    compass.sample(-1, 0);
    assert(qFuzzyCompare(compass.m_reader.azimuth(), 270));
    compass.skip = false;
    compass.sample(-1, 0);
    assert(compass.notifications == 4);
    Test north;
    north.sample(0, 1);
    assert(north.notifications == 1);
}
'''


def source(patch):
    lines = [line[1:] for line in patch.read_text(encoding='utf-8').splitlines() if line.startswith('+')]
    start = next(i for i, line in enumerate(lines) if line.startswith('    qreal azimuth ='))
    end = lines.index('    newReadingAvailable();', start)
    audio = ROOT / 'patches/qt5/ios-legacy-modules/09-avfoundation-item-audio.patch'
    additions = [line[1:] for line in audio.read_text(encoding='utf-8').splitlines() if line.startswith('+')]
    gain = next(i for i, line in enumerate(additions) if line.startswith('static void applyLegacyGain('))
    finish = additions.index('}', gain)
    return (HARNESS.replace('// COMPASS', '\n'.join(lines[start:end+1]))
            .replace('// ITEM_GAIN', '\n'.join(additions[gain:finish+1])))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        for version, number in ((5, 29), (6, 18)):
            patch = ROOT / f'patches/qt{version}/android/{number}-android-sensor-queue-lifetime.patch'
            cpp = Path(tmp) / f'qt{version}.cpp'
            cpp.write_text(source(patch), encoding='utf-8')
            exe = cpp.with_suffix('')
            subprocess.run(['g++', '-std=c++11', '-Wall', '-Wextra', '-Werror', '-I', str(ROOT),
                            str(cpp), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True)


if __name__ == '__main__':
    main()
