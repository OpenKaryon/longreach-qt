#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Exercise the Android patch's release code with real Qt5 signal delivery.

The fake cache controls the idle transition and the sample counts releases.
No worker timing or Android audio device is required.
"""
import argparse
from pathlib import Path
import shlex
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('output', type=Path)
args = parser.parse_args()
root = Path(__file__).resolve().parents[3]
patch = root / 'patches/qt5/android/34-android-sound-effect-lifetime.patch'
added = '\n'.join(line[1:] for line in patch.read_text().splitlines() if line.startswith('+'))
start = added.index('    QSampleCache *cache = sampleCache();')
release = added[start:added.index('\n}', start)]

fixture = r'''
#include <QtCore/QCoreApplication>
#include <QtCore/QMetaMethod>
#include <QtCore/QSharedPointer>
#include <QtCore/QThread>
#include <thread>

struct QSample {
    int releases = 0;
    void release() {
        Q_ASSERT(QThread::currentThread() == qApp->thread());
        ++releases;
    }
};

class QSampleCache : public QObject {
    Q_OBJECT
public:
    bool loading = false;
    bool finishOnSubscribe = false;
    bool isLoading() const { return loading; }
    void connectNotify(const QMetaMethod &signal) override {
        // Model the worker finishing just as the first listener is installed.
        if (finishOnSubscribe && signal == QMetaMethod::fromSignal(&QSampleCache::isLoadingChanged))
            loading = false;
    }
signals:
    void isLoadingChanged();
};

struct Source : QObject {
    QSampleCache cache;
    QSampleCache *sampleCache() { return &cache; }
    void retire(QSample *sample) {
@RELEASE@
    }
};

int main(int argc, char **argv)
{
    QCoreApplication app(argc, argv);
    Source source;
    auto &cache = source.cache;
    QSample idle, pending, transition, crossThread;
    source.retire(&idle);
    if (idle.releases != 1)
        return 1;

    cache.loading = true;
    source.retire(&pending);
    emit cache.isLoadingChanged();
    if (pending.releases)
        return 2;
    cache.loading = false;
    // Both deliveries are queued before the first one disconnects the slot.
    std::thread([&] {
        emit cache.isLoadingChanged();
        emit cache.isLoadingChanged();
    }).join();
    QCoreApplication::sendPostedEvents();
    if (pending.releases != 1)
        return 3;

    cache.loading = cache.finishOnSubscribe = true;
    source.retire(&transition);
    if (transition.releases != 1)
        return 4;
    cache.finishOnSubscribe = false;
    std::thread([&] { source.retire(&crossThread); }).join();
    if (crossThread.releases)
        return 5;
    QCoreApplication::sendPostedEvents();
    emit cache.isLoadingChanged();
    if (crossThread.releases != 1 || transition.releases != 1 ||
        pending.releases != 1 || idle.releases != 1)
        return 6;
    return 0;
}
#include "release.moc"
'''
output = args.output.resolve()
output.mkdir(parents=True, exist_ok=False)
flags = shlex.split(subprocess.check_output(['pkg-config', '--cflags', '--libs', 'Qt5Core'], text=True))
moc = Path(subprocess.check_output(['pkg-config', '--variable=host_bins', 'Qt5Core'], text=True).strip()) / 'moc'
(output / 'release.cpp').write_text(fixture.replace('@RELEASE@', release))
subprocess.run([moc, 'release.cpp', '-o', 'release.moc'], cwd=output, check=True)
subprocess.run(['c++', '-std=c++17', '-fPIC', '-pthread', 'release.cpp', '-o', 'release', *flags],
               cwd=output, check=True)
subprocess.run([output / 'release'], check=True, timeout=15)
print('Qt5 sample release: idle, loading, queued duplicates, subscription transition, cross-thread OK')
