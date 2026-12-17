// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
#include "../common/smokecheck.h"
#include <QApplication>
#include <QElapsedTimer>
#include <QMediaPlayer>
#include <QTemporaryFile>
#include <QTimer>
#include <cstring>
#if QT_VERSION_MAJOR < 6
#include <QMediaContent>
#else
#include <QAudioOutput>
#endif

namespace {
class PlaybackChecks : public QObject
{
    QApplication &app;
    SmokeReporter report{"media-playback"};
#if QT_VERSION_MAJOR >= 6
    QAudioOutput output;
#endif
    QMediaPlayer player;
    QTemporaryFile wave{QDir::tempPath() + "/lr-playback-XXXXXX.wav"};
    QTemporaryFile invalid{QDir::tempPath() + "/lr-invalid-XXXXXX.wav"};
    QUrl goodUrl, badUrl;
    QTimer timer;
    QElapsedTimer elapsed;
    enum Phase { Load, Stable, Invalid, InvalidStable, Clear, Replace,
                 ReplaceStable, Recover, Destroy, Play, End } phase = Load;
    int errors = 0, expectedErrors = 0;
    qint64 maxPosition = 0;
#if defined(Q_OS_IOS) && QT_VERSION_MAJOR == 5
    QByteArray audioEdges;
    bool cleared = false;
#endif

    void check(const char *name, bool ok)
    {
        report.check(QString("playback/") + name, [=](QString &detail) {
            detail = QString("phase=%1 status=%2 error=%3 duration=%4 position=%5 events=%6")
                .arg(int(phase)).arg(int(player.mediaStatus())).arg(int(player.error()))
                .arg(player.duration()).arg(player.position()).arg(errors);
            return ok;
        });
    }
    void source(const QUrl &url)
    {
#if QT_VERSION_MAJOR < 6
        player.setMedia(QMediaContent(url));
#else
        player.setSource(url);
#endif
    }
    bool terminal() const
    {
        return player.mediaStatus() == QMediaPlayer::LoadedMedia
            || player.mediaStatus() == QMediaPlayer::BufferedMedia
            || player.mediaStatus() == QMediaPlayer::InvalidMedia;
    }
    bool valid() const
    {
        // Qt5 retains its last error until play(); count new error signals here.
        return (player.mediaStatus() == QMediaPlayer::LoadedMedia
                || player.mediaStatus() == QMediaPlayer::BufferedMedia)
            && player.duration() >= 950 && player.duration() <= 1050
            && errors == expectedErrors;
    }
    void next(Phase value) { phase = value; elapsed.restart(); }
    void finish()
    {
        timer.stop();
        player.stop();
        app.exit(report.summary());
    }
    void tick()
    {
        if (elapsed.elapsed() > 8000) {
            check("completion-before-timeout", false);
            finish();
            return;
        }
        switch (phase) {
        case Load:
            if (terminal()) { check("valid-wav-loaded", valid()); next(Stable); }
            break;
        case Stable:
            if (elapsed.elapsed() > 500) {
                check("loaded-state-stable", valid());
                source(badUrl); next(Invalid);
            }
            break;
        case Invalid:
            if (terminal()) {
                check("invalid-rejected", player.mediaStatus() == QMediaPlayer::InvalidMedia
                      && player.error() != QMediaPlayer::NoError && errors > expectedErrors);
                next(InvalidStable);
            }
            break;
        case InvalidStable:
            if (elapsed.elapsed() > 500) {
                check("invalid-state-stable", player.mediaStatus() == QMediaPlayer::InvalidMedia);
                source(goodUrl); source(QUrl()); next(Clear);
            }
            break;
        case Clear:
            if (elapsed.elapsed() > 500) {
                check("clear-cancels-load", player.mediaStatus() == QMediaPlayer::NoMedia);
                source(goodUrl); source(badUrl); next(Replace);
            }
            break;
        case Replace:
            if (terminal()) {
                check("replacement-invalid", player.mediaStatus() == QMediaPlayer::InvalidMedia);
                next(ReplaceStable);
            }
            break;
        case ReplaceStable:
            if (elapsed.elapsed() > 500) {
                check("obsolete-load-discarded", player.mediaStatus() == QMediaPlayer::InvalidMedia);
                expectedErrors = errors;
#if defined(Q_OS_IOS) && QT_VERSION_MAJOR == 5
                audioEdges.clear();
                player.setVolume(35);
                player.setMuted(true);
#endif
                source(goodUrl); next(Recover);
            }
            break;
        case Recover:
            if (terminal()) {
#if defined(Q_OS_IOS) && QT_VERSION_MAJOR == 5
                check("reload-after-error", valid() && player.isAudioAvailable()
                      && player.isMuted() && player.volume() == 35);
                player.setVolume(60);
                source(QUrl());
                cleared = !player.isAudioAvailable() && !player.isVideoAvailable()
                    && player.mediaStatus() == QMediaPlayer::NoMedia && player.duration() == 0;
#else
                check("reload-after-error", valid());
                source(QUrl());
#endif
                for (int i = 0; i < 20; ++i) {
                    QMediaPlayer *pending = new QMediaPlayer;
#if QT_VERSION_MAJOR < 6
                    pending->setMedia(QMediaContent(goodUrl));
#else
                    pending->setSource(goodUrl);
#endif
                    delete pending;
                }
                next(Destroy);
            }
            break;
        case Destroy:
            if (elapsed.elapsed() > 1500) {
                check("destroy-pending-loads-survived", true);
                expectedErrors = errors;
                source(goodUrl); next(Play);
            }
            break;
        case Play:
            if (terminal()) {
#if defined(Q_OS_IOS) && QT_VERSION_MAJOR == 5
                player.setMuted(false);
                check("play-ready", valid() && cleared && player.isAudioAvailable()
                      && audioEdges == "101" && !player.isMuted() && player.volume() == 60);
                player.setVolume(100);
#else
                check("play-ready", valid());
#endif
                player.play(); next(End);
            }
            break;
        case End:
            maxPosition = qMax(maxPosition, player.position());
            if (player.mediaStatus() == QMediaPlayer::EndOfMedia) {
                check("wav-playback-eos", player.error() == QMediaPlayer::NoError
                      && errors == expectedErrors && maxPosition >= 500);
                finish();
            }
            break;
        }
    }
public:
    explicit PlaybackChecks(QApplication &application) : app(application)
    {
#if QT_VERSION_MAJOR >= 6
        player.setAudioOutput(&output);
        QObject::connect(&player, &QMediaPlayer::errorOccurred, this,
                         [this](QMediaPlayer::Error error, const QString &) {
                             if (error != QMediaPlayer::NoError) ++errors;
                         });
#else
        QObject::connect(&player, static_cast<void (QMediaPlayer::*)(QMediaPlayer::Error)>(&QMediaPlayer::error),
                         this, [this](QMediaPlayer::Error error) {
                             if (error != QMediaPlayer::NoError) ++errors;
                         });
#endif
#if defined(Q_OS_IOS) && QT_VERSION_MAJOR == 5
        QObject::connect(&player, &QMediaPlayer::audioAvailableChanged, this,
                         [this](bool available) { audioEdges.append(available ? '1' : '0'); });
#endif
        QObject::connect(&timer, &QTimer::timeout, this, [this] { tick(); });
    }
    void start()
    {
        // Real PCM WAV: one second, 8 kHz, mono, signed 16-bit silence.
        QByteArray data(16044, '\0');
        auto u16 = [&](int offset, unsigned n) { data[offset] = char(n); data[offset + 1] = char(n >> 8); };
        auto u32 = [&](int offset, unsigned n) { u16(offset, n); u16(offset + 2, n >> 16); };
        std::memcpy(data.data(), "RIFF", 4); u32(4, data.size() - 8);
        std::memcpy(data.data() + 8, "WAVEfmt ", 8); u32(16, 16); u16(20, 1); u16(22, 1);
        u32(24, 8000); u32(28, 16000); u16(32, 2); u16(34, 16);
        std::memcpy(data.data() + 36, "data", 4); u32(40, 16000);
        const bool ok = wave.open() && wave.write(data) == data.size() && wave.flush()
            && invalid.open() && invalid.write("invalid", 7) == 7 && invalid.flush();
        wave.close(); invalid.close();
        check("fixtures", ok);
        if (!ok) { finish(); return; }
        goodUrl = QUrl::fromLocalFile(wave.fileName()); badUrl = QUrl::fromLocalFile(invalid.fileName());
        elapsed.start(); timer.start(20); source(goodUrl);
    }
};
}

int runPlaybackChecks(QApplication &app)
{
    PlaybackChecks checks(app);
    QTimer::singleShot(0, &checks, [&checks] { checks.start(); });
    return app.exec();
}
