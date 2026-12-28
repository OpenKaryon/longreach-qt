// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
//
// Visual QML gallery: an ApplicationWindow exercising Qt Quick, Controls 2,
// Shapes, animations, popups, navigation and model/view patterns - the QML-side
// counterpart to the C++ widgets/graphics galleries.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

ApplicationWindow {
    id: root
    objectName: "gallery-window"
    readonly property bool compact: width < 640
    property alias currentSection: sectionList.currentIndex
    readonly property int sectionCount: sectionList.count
    visible: true
    width: 940
    height: 640
    title: "Qt Quick Gallery - " + Qt.application.version

    header: ToolBar {
        RowLayout {
            anchors.fill: parent
            anchors.margins: 6
            Label {
                text: "Qt Quick / Controls 2 / Shapes smoke test"
                elide: Label.ElideRight
                Layout.fillWidth: true
            }
        }
    }

    GallerySplitView {
        anchors.fill: parent
        orientation: root.compact ? Qt.Vertical : Qt.Horizontal

        Frame {
            objectName: "gallery-navigation"
            SplitView.preferredWidth: root.compact ? root.width : 190
            SplitView.minimumWidth: root.compact ? 0 : 160
            SplitView.maximumWidth: root.compact ? 100000 : 260
            SplitView.preferredHeight: root.compact ? 48 : 0
            SplitView.minimumHeight: root.compact ? 48 : 0
            SplitView.maximumHeight: root.compact ? 48 : 100000
            // Only the viewport may fill the split axis, including during rotation.
            padding: 0

            ComboBox {
                anchors.fill: parent
                visible: root.compact
                model: sectionList.model
                currentIndex: sectionList.currentIndex
                onActivated: sectionList.currentIndex = currentIndex
            }

            ListView {
                id: sectionList
                visible: !root.compact
                anchors.fill: parent
                clip: true
                currentIndex: 0
                model: [
                    "Controls",
                    "Controls 2",
                    "Popups",
                    "Platform",
                    "Windows",
                    "Accordion",
                    "TableView",
                    "Input/Text",
                    "Canvas",
                    "Particles",
                    "Effects",
                    "Shapes",
                    "Animation",
                    "ListView"
                ]
                delegate: ItemDelegate {
                    width: ListView.view.width
                    text: modelData
                    highlighted: ListView.isCurrentItem
                    onClicked: sectionList.currentIndex = index
                }
            }
        }

        // Keep the layout inside a plain viewport. SplitView sizes the
        // viewport, while StackLayout retains its own implicit-size tracking.
        Item {
            objectName: "gallery-viewport"
            SplitView.fillWidth: true
            SplitView.fillHeight: true
            StackLayout {
                anchors.fill: parent
                id: pages
                objectName: "gallery-pages"
                clip: true
                currentIndex: sectionList.currentIndex

                ControlsTab {}
                Controls2CatalogTab {}
                NavigationPopupTab {}
                PlatformDialogTab {}
                WindowLabTab {}
                AccordionViewsTab {}
                TableViewTab {}
                InputTextTab {}
                CanvasShaderTab {}
                ParticlesTab {}
                GraphicalEffectsTab {}
                ShapesTab {}
                AnimationTab {}
                ListTab {}
            }
        }
    }
}
