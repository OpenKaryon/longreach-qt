// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon

import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import Qt.labs.qmlmodels 1.0

Item {
    id: root
    property int selectedRow: -1
    property int selectedColumn: -1

    TableModel {
        id: tableModel
        TableModelColumn { display: "enabled" }
        TableModelColumn { display: "name" }
        TableModelColumn { display: "state" }
        TableModelColumn { display: "value" }
        rows: [
            { enabled: true,  name: "Alpha",   state: "Ready",    value: "15" },
            { enabled: false, name: "Beta",    state: "Waiting",  value: "28" },
            { enabled: true,  name: "Gamma",   state: "Running",  value: "31" },
            { enabled: true,  name: "Delta",   state: "Ready",    value: "44" },
            { enabled: false, name: "Epsilon", state: "Disabled", value: "57" },
            { enabled: true,  name: "Zeta",    state: "Running",  value: "63" },
            { enabled: true,  name: "Eta",     state: "Waiting",  value: "79" },
            { enabled: false, name: "Theta",   state: "Ready",    value: "82" },
            { enabled: true,  name: "Iota",    state: "Running",  value: "96" },
            { enabled: true,  name: "Kappa",   state: "Ready",    value: "108" },
            { enabled: false, name: "Lambda",  state: "Disabled", value: "121" },
            { enabled: true,  name: "Mu",      state: "Waiting",  value: "134" }
        ]
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 10

        ResponsiveRow {
            compactColumns: width >= 240 ? 2 : 1
            Layout.fillWidth: true
            Button {
                text: "Append row"
                onClicked: tableModel.appendRow({
                    enabled: tableModel.rowCount % 2 === 0,
                    name: "Row " + (tableModel.rowCount + 1),
                    state: tableModel.rowCount % 3 === 0 ? "Running" : "Ready",
                    value: String(tableModel.rowCount * 17)
                })
            }
            Button {
                text: "Remove last"
                enabled: tableModel.rowCount > 0
                onClicked: tableModel.removeRow(tableModel.rowCount - 1)
            }
            Label {
                text: root.selectedRow >= 0 ? "selected: " + root.selectedRow + "," + root.selectedColumn : "selected: none"
                Layout.fillWidth: true
                elide: Label.ElideRight
            }
        }

        GallerySplitView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            orientation: root.width < 600 ? Qt.Vertical : Qt.Horizontal

            Frame {
                // Keep the header and two real rows visible in short portraits.
                SplitView.minimumHeight: root.width < 600 ? 121 : 0
                SplitView.fillWidth: true
                SplitView.fillHeight: true
                padding: 0

                Item {
                    anchors.fill: parent

                    HorizontalHeaderView {
                        id: horizontalHeader
                        anchors.left: verticalHeader.right
                        anchors.top: parent.top
                        anchors.right: parent.right
                        height: 32
                        syncView: tableView
                        clip: true
                    }

                    VerticalHeaderView {
                        id: verticalHeader
                        anchors.left: parent.left
                        anchors.top: horizontalHeader.bottom
                        anchors.bottom: parent.bottom
                        width: 48
                        syncView: tableView
                        clip: true
                    }

                    TableView {
                        id: tableView
                        anchors.left: verticalHeader.right
                        anchors.top: horizontalHeader.bottom
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom
                        clip: true
                        model: tableModel
                        columnSpacing: 1
                        rowSpacing: 1
                        boundsBehavior: Flickable.StopAtBounds

                        delegate: DelegateChooser {
                            DelegateChoice {
                                column: 0
                                Rectangle {
                                    implicitWidth: 82
                                    implicitHeight: 44
                                    color: row === root.selectedRow && column === root.selectedColumn ? "#bbf7d0"
                                           : row % 2 ? "#f8fafc" : "#ffffff"
                                    border.color: "#d1d5db"
                                    CheckBox {
                                        objectName: "gallery-table-check-" + row
                                        anchors.centerIn: parent
                                        checked: model.display
                                        onToggled: {
                                            tableModel.setData(tableModel.index(row, column), "display", checked)
                                            root.selectedRow = row
                                            root.selectedColumn = column
                                        }
                                    }
                                }
                            }
                            DelegateChoice {
                                column: 3
                                Rectangle {
                                    implicitWidth: 132
                                    implicitHeight: 44
                                    color: row === root.selectedRow && column === root.selectedColumn ? "#bbf7d0"
                                           : row % 2 ? "#f8fafc" : "#ffffff"
                                    border.color: "#d1d5db"
                                    ProgressBar {
                                        objectName: "gallery-table-progress"
                                        anchors.centerIn: parent
                                        width: parent.width - 16
                                        from: 0
                                        to: 150
                                        value: Number(model.display)
                                    }
                                    MouseArea {
                                        anchors.fill: parent
                                        onClicked: {
                                            root.selectedRow = row
                                            root.selectedColumn = column
                                        }
                                    }
                                }
                            }
                            DelegateChoice {
                                Rectangle {
                                    implicitWidth: 132
                                    implicitHeight: 44
                                    color: row === root.selectedRow && column === root.selectedColumn ? "#bbf7d0"
                                           : row % 2 ? "#f8fafc" : "#ffffff"
                                    border.color: "#d1d5db"
                                    Label {
                                        objectName: "gallery-table-text"
                                        anchors.fill: parent
                                        anchors.margins: 7
                                        text: model.display
                                        elide: Label.ElideRight
                                        verticalAlignment: Label.AlignVCenter
                                    }
                                    MouseArea {
                                        anchors.fill: parent
                                        onClicked: {
                                            root.selectedRow = row
                                            root.selectedColumn = column
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            Frame {
                SplitView.preferredWidth: 250
                SplitView.minimumWidth: root.width < 600 ? 0 : 210
                SplitView.preferredHeight: root.width < 600 ? Math.min(160, Math.max(120, root.height / 3)) : 160
                SplitView.maximumHeight: root.width < 600 ? 160 : 100000
                SplitView.fillHeight: true

                ColumnLayout {
                    anchors.fill: parent
                    Label { text: "DelegateChooser"; font.bold: true }
                    Label {
                        text: "Column 0 uses CheckBox, column 3 uses ProgressBar, other columns use text delegates."
                        wrapMode: Label.WordWrap
                        Layout.fillWidth: true
                    }
                    Label { text: "Rows: " + tableModel.rowCount }
                    ScrollView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        ListView {
                            model: tableModel.rows
                            delegate: ItemDelegate {
                                width: ListView.view.width
                                text: modelData.name + " - " + modelData.state
                            }
                        }
                    }
                }
            }
        }
    }
}
