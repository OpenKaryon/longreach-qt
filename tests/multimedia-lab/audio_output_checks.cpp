// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
// Opt-in silent PCM streaming through the same public APIs on every platform.
#include "../common/smokecheck.h"
#include <QApplication>
#include <QAudioFormat>
#include <QBuffer>
#include <QElapsedTimer>
#include <QEventLoop>
#include <QLabel>
#include <QTimer>
#if QT_VERSION_MAJOR < 6
#include <QAudioDeviceInfo>
#include <QAudioOutput>
#else
#include <QAudioDevice>
#include <QAudioSink>
#include <QMediaDevices>
#endif

namespace {
#if QT_VERSION_MAJOR < 6
typedef QAudioOutput Output;
#else
typedef QAudioSink Output;
#endif
void events(int ms) {
    QEventLoop loop; QTimer::singleShot(ms,&loop,SLOT(quit())); loop.exec();
}
struct Result {
    bool pull, push, pause, stop, reset, destroyed, openError;
    qint64 pullUs, pushUs, pausedBefore, pausedAfter, written;
    qint64 stopBefore, stopAtStop, stopAfter, resetBefore, resetAtReset, resetAfter;
    Result() : pull(false),push(false),pause(false),stop(false),reset(false),destroyed(false),openError(false),
        pullUs(0),pushUs(0),pausedBefore(0),pausedAfter(0),written(0),
        stopBefore(0),stopAtStop(0),stopAfter(0),resetBefore(0),resetAtReset(0),resetAfter(0) {}
};
}
int runAudioOutputChecks(QApplication &app)
{
    Q_UNUSED(app);
    SmokeReporter report("audio-output"); report.setTrace(true);
    QLabel window(QStringLiteral("Silent audio output check"));
    window.resize(480,160); window.show(); events(100);
#if QT_VERSION_MAJOR < 6
    const QAudioDeviceInfo device=QAudioDeviceInfo::defaultOutputDevice();
#else
    const QAudioDevice device=QMediaDevices::defaultAudioOutput();
#endif
    QAudioFormat wanted; wanted.setSampleRate(44100); wanted.setChannelCount(2);
#if QT_VERSION_MAJOR < 6
    wanted.setSampleSize(16); wanted.setSampleType(QAudioFormat::SignedInt);
    wanted.setByteOrder(QAudioFormat::LittleEndian); wanted.setCodec(QStringLiteral("audio/pcm"));
    const QAudioFormat format=device.nearestFormat(wanted);
    const int frameBytes=format.channelCount()*(format.sampleSize()/8);
    const bool wholeSamples=format.sampleSize()>0 && format.sampleSize()%8==0;
#else
    wanted.setSampleFormat(QAudioFormat::Int16);
    const QAudioFormat format=device.isFormatSupported(wanted)?wanted:device.preferredFormat();
    const int frameBytes=format.bytesPerFrame();
    const bool wholeSamples=true;
#endif
    const bool route=!device.isNull() && format.isValid() && device.isFormatSupported(format)
        && wholeSamples && frameBytes>0 && format.sampleRate()>0 && format.sampleRate()<=192000 && frameBytes<=32;
    report.check("audio-output/default-route",[&](QString &d) {
        d=QStringLiteral("rate=%1 channels=%2 frameBytes=%3").arg(format.sampleRate()).arg(format.channelCount()).arg(frameBytes);
        return route;
    });
    Result result;
    if(route) {
        // One second of real zero-amplitude PCM, including unsigned formats.
        QByteArray pcm(format.sampleRate()*frameBytes,0);
#if QT_VERSION_MAJOR < 6
        if(format.sampleType()==QAudioFormat::UnSignedInt) {
            const int bytes=format.sampleSize()/8;
            const int high=format.byteOrder()==QAudioFormat::BigEndian?0:bytes-1;
            for(int offset=0;offset<pcm.size();offset+=bytes) pcm[offset+high]=char(128);
        }
#else
        if(format.sampleFormat()==QAudioFormat::UInt8) pcm.fill(char(128));
#endif
        {
            QBuffer source; source.setData(pcm); source.open(QIODevice::ReadOnly);
            Output output(device,format); output.setBufferSize(pcm.size()/3);
            output.start(&source); QElapsedTimer clock; clock.start();
            while(clock.elapsed()<5000 && output.processedUSecs()<1000000
                  && output.error()!=QAudio::OpenError && output.error()!=QAudio::IOError) events(10);
            events(30); result.pullUs=output.processedUSecs();
            result.pull=source.pos()==pcm.size() && result.pullUs==1000000
                && (output.state()==QAudio::ActiveState || output.state()==QAudio::IdleState)
                && (output.error()==QAudio::NoError || output.error()==QAudio::UnderrunError);
            output.stop();
            const bool drainedStop=output.state()==QAudio::StoppedState && output.error()==QAudio::NoError && output.elapsedUSecs()==0;
            const bool rewound=source.seek(0);
            output.start(&source); clock.restart();
            while(clock.elapsed()<2000 && output.processedUSecs()==0
                  && output.error()!=QAudio::OpenError && output.error()!=QAudio::IOError) events(10);
            result.stopBefore=output.processedUSecs();
            const bool active=rewound && output.state()==QAudio::ActiveState
                && result.stopBefore>0 && result.stopBefore<1000000;
            output.stop(); result.stopAtStop=output.processedUSecs();
            const qint64 stoppedSource=source.pos(); events(100); result.stopAfter=output.processedUSecs();
            result.stop=drainedStop && active && output.state()==QAudio::StoppedState
                && output.error()==QAudio::NoError && output.elapsedUSecs()==0
                && result.stopAtStop==result.stopAfter && source.pos()==stoppedSource;
        }
        {
            Output output(device,format); output.setBufferSize(pcm.size()/3);
            QIODevice *writer=output.start(); QElapsedTimer clock; clock.start(); bool paused=false,writeOK=writer!=0;
            while(writeOK && clock.elapsed()<6000 && output.processedUSecs()<1000000
                  && output.error()!=QAudio::OpenError && output.error()!=QAudio::IOError) {
                if(result.written<pcm.size()) {
                    const qint64 n=writer->write(pcm.constData()+result.written,pcm.size()-result.written);
                    if(n<0) { writeOK=false; break; } result.written+=n;
                }
                if(!paused && output.processedUSecs()>=100000) {
                    output.suspend(); const bool state=output.state()==QAudio::SuspendedState && output.error()==QAudio::NoError;
                    events(20); result.pausedBefore=output.processedUSecs(); events(100); result.pausedAfter=output.processedUSecs();
                    result.pause=state && output.state()==QAudio::SuspendedState && result.pausedBefore==result.pausedAfter;
                    output.resume(); paused=true;
                }
                events(10);
            }
            events(30); result.pushUs=output.processedUSecs();
            result.push=writeOK && result.written==pcm.size() && result.pushUs==1000000
                && (output.error()==QAudio::NoError || output.error()==QAudio::UnderrunError);
            output.reset();
            const bool drainedReset=output.state()==QAudio::StoppedState && output.error()==QAudio::NoError;
            writer=output.start(); const bool accepted=writer && writer->write(pcm)>0;
            clock.restart();
            while(clock.elapsed()<2000 && output.processedUSecs()==0
                  && output.error()!=QAudio::OpenError && output.error()!=QAudio::IOError) events(10);
            result.resetBefore=output.processedUSecs();
            const bool active=accepted && output.state()==QAudio::ActiveState
                && result.resetBefore>0 && result.resetBefore<1000000;
            output.reset(); result.resetAtReset=output.processedUSecs();
            events(100); result.resetAfter=output.processedUSecs();
            result.reset=drainedReset && active && output.state()==QAudio::StoppedState
                && output.error()==QAudio::NoError && output.elapsedUSecs()==0
                && result.resetAtReset==0 && result.resetAfter==0;
        }
        {
            Output output(device,format); QIODevice *writer=output.start(); bool accepted=writer && writer->write(pcm)>0;
            QElapsedTimer clock; clock.start();
            while(clock.elapsed()<2000 && output.processedUSecs()==0
                  && output.error()!=QAudio::OpenError && output.error()!=QAudio::IOError) events(10);
            result.destroyed=accepted && output.processedUSecs()>0 && output.state()==QAudio::ActiveState;
        }
        // Normal in-flight destruction must return safely; this is one
        // functional case, not a race/stress or audible-output qualification.
        events(100);
        // A failed start must notify even when its state is already Stopped.
        QAudioFormat rejectedFormat=wanted; rejectedFormat.setSampleRate(1000000);
        if(device.isFormatSupported(rejectedFormat)) rejectedFormat.setChannelCount(64);
        const bool unsupported=rejectedFormat.isValid() && !device.isFormatSupported(rejectedFormat);
        Output rejected(device,rejectedFormat); rejected.setBufferSize(4096);
        QTimer notice; notice.setSingleShot(true); notice.setInterval(10000);
        const bool connected=bool(QObject::connect(&rejected,SIGNAL(stateChanged(QAudio::State)),&notice,SLOT(start())));
        QIODevice *unexpectedWriter=rejected.start(); QElapsedTimer errorClock; errorClock.start();
        while(errorClock.elapsed()<500 && !(rejected.state()==QAudio::StoppedState
              && rejected.error()==QAudio::OpenError && notice.isActive())) events(10);
        const bool stopped=rejected.state()==QAudio::StoppedState;
        const bool openError=rejected.error()==QAudio::OpenError;
        const bool notified=notice.isActive(); notice.stop();
        result.openError=unsupported && !unexpectedWriter && stopped && openError && connected && notified;
        report.observe(QStringLiteral("audio-output/open-error"),
            QStringLiteral("rate=%1 channels=%2 unsupported=%3 nullWriter=%4 stopped=%5 openError=%6 connected=%7 notified=%8")
            .arg(rejectedFormat.sampleRate()).arg(rejectedFormat.channelCount()).arg(unsupported)
            .arg(unexpectedWriter==0).arg(stopped).arg(openError).arg(connected).arg(notified));
    }
    // PASS detail strings are intentionally omitted by the common reporter;
    // observations retain the actual counters for independent native review.
    report.observe(QStringLiteral("audio-output/progress"),
        QStringLiteral("pullUs=%1 pushUs=%2 written=%3 pausedBefore=%4 pausedAfter=%5 stopBefore=%6 stopAtStop=%7 stopAfter=%8 resetBefore=%9 resetAtReset=%10 resetAfter=%11 stop=%12 reset=%13 destroyed=%14")
        .arg(result.pullUs).arg(result.pushUs).arg(result.written).arg(result.pausedBefore).arg(result.pausedAfter)
        .arg(result.stopBefore).arg(result.stopAtStop).arg(result.stopAfter)
        .arg(result.resetBefore).arg(result.resetAtReset).arg(result.resetAfter)
        .arg(result.stop).arg(result.reset).arg(result.destroyed));
    report.check("audio-output/pull-progress",[&](QString &d) { d=QStringLiteral("processedUs=%1").arg(result.pullUs); return result.pull; });
    report.check("audio-output/push-progress",[&](QString &d) { d=QStringLiteral("written=%1 processedUs=%2").arg(result.written).arg(result.pushUs); return result.push; });
    report.check("audio-output/suspend-resume",[&](QString &d) { d=QStringLiteral("pausedUs=%1 -> %2").arg(result.pausedBefore).arg(result.pausedAfter); return result.pause && result.push; });
    report.check("audio-output/stop",[&](QString &) { return result.stop; });
    report.check("audio-output/reset",[&](QString &) { return result.reset; });
    report.check("audio-output/inflight-destruction",[&](QString &) { return result.destroyed; });
    report.check("audio-output/open-error-state-change",[&](QString &) { return result.openError; });
    return report.summary();
}
