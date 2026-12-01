// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
#include <QtCore/QCoreApplication>
#include <QtCore/QFile>
#include <QtCore/QJsonArray>
#include <QtCore/QJsonDocument>
#include <QtCore/QJsonObject>
#include <QtCore/QTemporaryDir>
#include <QtCore/QThread>
#include <QtCore/QTimer>
#include <atomic>
#include <cstdio>

consteval int languageLevel() { if consteval { return 23; } else { return 0; } }
static_assert(languageLevel() == 23);
static_assert(__clang_major__ == 21, "This probe must be compiled by LLVM21");

class Probe : public QObject {
    Q_OBJECT
public:
    bool delivered = false;
    bool onMainThread = false;
signals:
    void message(int value);
public slots:
    void receive(int value) {
        delivered = value == 23;
        onMainThread = QThread::currentThread() == QCoreApplication::instance()->thread();
    }
};

int main(int argc, char **argv)
{
    QCoreApplication app(argc, argv);
    QJsonArray checks;
    bool all = true;
    auto check = [&](const char *name, bool passed) {
        std::printf("CHECK %s %s\n", name, passed ? "PASS" : "FAIL");
        checks.append(QJsonObject{{"name", name}, {"passed", passed}});
        all = all && passed;
    };
    check("runtime-version", QByteArray(qVersion()) == QByteArray(QT_VERSION_STR));
    check("llvm21-cxx23", languageLevel() == 23);
    const QString unicode = QString::fromUtf8("Привет iOS — QtCore");
    check("unicode-utf8", QString::fromUtf8(unicode.toUtf8()) == unicode);
    QJsonObject original{{"text", unicode}, {"value", 23}};
    check("json-roundtrip", QJsonDocument::fromJson(QJsonDocument(original).toJson()).object() == original);
    QTemporaryDir temporary;
    check("temporary-directory", temporary.isValid());
    QFile file(temporary.filePath("probe.txt"));
    const QByteArray payload = unicode.toUtf8();
    const bool opened = file.open(QIODevice::WriteOnly);
    const bool written = opened && file.write(payload) == payload.size();
    file.close();
    const bool readOpened = file.open(QIODevice::ReadOnly);
    check("file-write-read", written && readOpened && file.readAll() == payload);
    file.close();

    Probe probe;
    QObject::connect(&probe, &Probe::message, &probe, &Probe::receive, Qt::QueuedConnection);
    emit probe.message(23);
    bool timerFired = false;
    bool workerDelivered = false;
    bool workerOnMain = false;
    std::atomic<bool> workerThread{false};
    QThread thread;
    QObject *worker = new QObject;
    worker->moveToThread(&thread);
    QObject::connect(&thread, &QThread::finished, worker, &QObject::deleteLater);
    QObject::connect(&thread, &QThread::started, worker, [&] {
        workerThread.store(QThread::currentThread() != app.thread());
        QMetaObject::invokeMethod(&probe, [&] {
            workerDelivered = true;
            workerOnMain = QThread::currentThread() == app.thread();
        }, Qt::QueuedConnection);
    });
    thread.start();
    QTimer::singleShot(1, &app, [&] { timerFired = true; });
    QTimer finished;
    QObject::connect(&finished, &QTimer::timeout, &app, [&] {
        if (probe.delivered && timerFired && workerDelivered)
            app.quit();
    });
    finished.start(10);
    bool watchdog = false;
    QTimer::singleShot(5000, &app, [&] { watchdog = true; app.quit(); });
    const int eventExit = app.exec();
    thread.quit();
    const bool joined = thread.wait(5000);
    check("queued-signal-slot", probe.delivered && probe.onMainThread);
    check("timer", timerFired);
    check("qthread", workerThread.load() && joined);
    check("worker-to-main-queued-invoke", workerDelivered && workerOnMain);
    check("event-loop", eventExit == 0 && !watchdog);
    QJsonObject result{{"qt_version", qVersion()}, {"compiler", __clang_version__},
                       {"checks", checks}, {"passed", all}};
    std::printf("RESULT %s\n", QJsonDocument(result).toJson(QJsonDocument::Compact).constData());
    return all ? 0 : 1;
}

#include "core-probe.moc"
