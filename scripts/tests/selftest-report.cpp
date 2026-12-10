// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
#include "smokecheck.h"
#include <QDebug>

int main(int argc, char **argv)
{
    QCoreApplication app(argc, argv);
    qputenv("LONGREACH_SELFTEST_REPORT", "1");
    qputenv("LONGREACH_ARTIFACT_RUN", "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb");
    SmokeReporter report("isolated-report-fixture");
    const QDir directory = smokeArtifactDirectory();
    if (!report.setLogFile(directory.filePath(QLatin1String("first-diagnostic.txt")))) return 2;
    report.observe(QLatin1String("report/before-rotation"), QLatin1String("first diagnostic"));
    report.check(QLatin1String("report/first"), [](QString &) { return true; });
    if (!report.setLogFile(directory.filePath(QLatin1String("second-diagnostic.txt")))) return 3;
    qWarning("backend warning stays outside the isolated report");
    report.observe(QLatin1String("report/after-rotation"), QLatin1String("second diagnostic"));
    report.check(QLatin1String("report/second"), [](QString &) { return true; });
    return report.summary();
}
