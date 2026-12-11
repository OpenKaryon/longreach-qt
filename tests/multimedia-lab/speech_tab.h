// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon

#ifndef SMOKE_SPEECH_TAB_H
#define SMOKE_SPEECH_TAB_H

#include <QWidget>

class SmokeReporter;

QWidget *makeSpeechTab();
void addSpeechChecks(SmokeReporter &reporter);
#if defined(Q_OS_ANDROID) && QT_VERSION_MAJOR >= 5
int runAndroidSpeechChecks();
#if QT_VERSION_MAJOR == 5
int runAndroidSpeechOwnerChecks();
#endif
#endif

#endif
