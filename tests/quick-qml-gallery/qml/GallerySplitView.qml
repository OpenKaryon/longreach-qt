// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
import QtQuick 2.15
import QtQuick.Controls 2.15

SplitView {
    id: control
    // Both intrinsic dimensions stay small when orientation changes. Qt 5's
    // default handle can retain the old cross-axis span as its new thickness.
    handle: Rectangle {
        implicitWidth: 6
        implicitHeight: 6
        color: control.palette.mid
    }
}
