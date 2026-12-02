// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
#ifndef SMOKE_ARTIFACTS_H
#define SMOKE_ARTIFACTS_H
#include <QtGlobal>
#include <QByteArray>
#include <QCoreApplication>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#if defined(Q_OS_IOS) && QT_VERSION >= QT_VERSION_CHECK(5, 0, 0)
#include <QStandardPaths>
#endif

inline QDir smokeArtifactDirectory(const char *argv0 = 0)
{
#if defined(Q_OS_IOS) && QT_VERSION >= QT_VERSION_CHECK(5, 0, 0)
    // Installed .app bundles are read-only; Documents is inside this app's sandbox.
    QDir documents(QStandardPaths::writableLocation(QStandardPaths::DocumentsLocation));
    documents.mkpath(QStringLiteral("longreach"));
    QDir base(documents.filePath(QStringLiteral("longreach")));
#elif defined(Q_OS_IOS)
    // Qt4 QPA does not implement QDesktopServices::DocumentsLocation.
    // UIKit supplies the application home; keep artifacts in its Documents.
    QDir documents(QDir::home().filePath(QLatin1String("Documents")));
    documents.mkpath(QLatin1String("longreach"));
    QDir base(documents.filePath(QLatin1String("longreach")));
#elif defined(LONGREACH_DONUT_JNI) || defined(LONGREACH_ANDROID_APK)
    QDir base = argv0 ? QDir(QFileInfo(QFile::decodeName(argv0)).absolutePath())
                     : QDir::current(); // The Activity selects app-private storage.
#else
    QDir base = argv0 ? QDir(QFileInfo(QFile::decodeName(argv0)).absolutePath())
                     : QDir(QCoreApplication::applicationDirPath());
#endif
    // Opt-in isolation is shared by all platforms. A fresh run keeps earlier evidence intact.
    const QByteArray runId = qgetenv("LONGREACH_ARTIFACT_RUN");
    bool valid = runId.size() == 32;
    for (int i = 0; valid && i < runId.size(); ++i) {
        const char c = runId.at(i);
        valid = (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f');
    }
    if (valid) {
        const QString name = QString::fromLatin1(runId.constData(), runId.size());
        base.mkpath(name);
        return QDir(base.filePath(name));
    }
    return base;
}
#endif
