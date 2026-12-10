// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
#ifndef SMOKE_LOCAL_SOCKET_PATH_H
#define SMOKE_LOCAL_SOCKET_PATH_H

#include <QDir>
#include <QFile>
#include <QString>

// Simulator container paths can exceed sockaddr_un before a name is appended.
// A runner may supply a short, owned per-launch directory for real local IPC.
// Without that fixture, keep the platform's ordinary local-server naming.
inline QString smokeLocalSocketName(const QString &name)
{
    const QByteArray directory = qgetenv("LONGREACH_LOCAL_SOCKET_DIR");
    return directory.isEmpty() ? name : QDir(QFile::decodeName(directory)).absoluteFilePath(name);
}

#endif
