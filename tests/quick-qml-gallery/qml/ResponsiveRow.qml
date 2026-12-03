// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
import QtQuick 2.15
import QtQuick.Layouts 1.15

// Reflow the same controls in narrow windows on every platform.
GridLayout {
    property int wideColumns: children.length
    property int compactColumns: 1
    property real spacing: 12
    columns: width < 600 ? compactColumns : Math.max(1, wideColumns)
    columnSpacing: spacing
    rowSpacing: spacing
    Layout.minimumWidth: 0
    Layout.fillWidth: true
}
