// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon

import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import QtQuick.Particles 2.15
import QtQuick.Window 2.15

Item {
    id: root
    readonly property bool shaderReady: textureShader.status !== ShaderEffect.Error
    readonly property int shaderStatus: textureShader.status
    readonly property string shaderError: textureShader.log
    readonly property bool demoFits: actions.width > 0 && actions.height > 0
                                     && actions.y >= 0 && actions.x >= 0
                                     && actions.x + actions.width <= particleField.width
                                     && actions.y + actions.height <= particleField.height
    property bool running: true
    // ImageParticle queues its texture load on the first render pass and
    // selects a colored painter on a later pass. Keep the system running
    // while those passes complete, before seeding the initial particle cloud.
    property int startupFrames: 0
    readonly property bool painterStarted: startupFrames >= 3
    Connections {
        target: root.Window.window
        enabled: root.visible && root.running && !root.painterStarted
        function onAfterAnimating() {
            ++root.startupFrames
            if (!root.painterStarted)
                root.Window.window.update()
        }
    }

    readonly property bool hasParticles: !system.empty
    readonly property string particleState: "running=" + system.running
        + " paused=" + system.paused + " empty=" + system.empty
        + " enabled=" + emitter.enabled + " visible=" + root.visible
        + " startupFrames=" + startupFrames
        + " field=" + particleField.width + "x" + particleField.height
        + " emitter=" + emitter.width + "x" + emitter.height
        + " at=" + emitter.x + "," + emitter.y

    ResponsiveRow {
        // Stacking two group boxes on a short landscape screen can leave
        // less than one control's height inside each box.
        compactColumns: width >= 420 && height < 240 ? 2 : 1
        anchors.fill: parent
        anchors.margins: 12
        spacing: 12

        GroupBox {
            title: "Particle system"
            Layout.fillWidth: true
            Layout.fillHeight: true

            Rectangle {
                id: particleField
                objectName: "gallery-particle-field"
                anchors.fill: parent
                color: "#0f172a"
                clip: true

                ParticleSystem {
                    id: system
                    // Hidden pages must not consume the initial particle cloud.
                    // Pause also preserves particles when the user stops the scene.
                    paused: !root.visible || !root.running
                }

                Emitter {
                    id: emitter
                    system: system
                    // Defer the initial stream until the page has usable geometry.
                    enabled: root.painterStarted && root.visible && particleField.width > 0 && particleField.height > 0
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: 18
                    width: parent.width * 0.7
                    height: 10
                    // Show an established stream from the first visible frame,
                    // including the normal Fade entry effect.
                    startTime: 1000
                    emitRate: 140
                    lifeSpan: 2600
                    lifeSpanVariation: 900
                    size: 10
                    sizeVariation: 8
                    velocity: AngleDirection {
                        angle: 270
                        angleVariation: 35
                        magnitude: 115
                        magnitudeVariation: 45
                    }
                    acceleration: PointDirection {
                        y: 22
                        xVariation: 18
                    }
                }

                Wander {
                    system: system
                    xVariance: 70
                    pace: 80
                }

                ImageParticle {
                    id: particlePainter
                    source: "qrc:///particleresources/glowdot.png"
                    system: system
                    color: "#7dd3fc"
                    colorVariation: 0.45
                    alpha: 0.8
                    entryEffect: ImageParticle.Fade
                }

                Label {
                    anchors.left: parent.left
                    anchors.top: parent.top
                    anchors.margins: 12
                    color: "white"
                    text: "QtQuick.Particles"
                }

                Row {
                    id: actions
                    readonly property real buttonLimit: Math.max(0,
                        (particleField.width - 2 * anchors.margins - spacing) / 2)
                    anchors.left: parent.left
                    anchors.bottom: parent.bottom
                    anchors.margins: 12
                    spacing: 8

                    Button {
                        width: Math.min(implicitWidth, actions.buttonLimit)
                        text: root.running ? "Pause" : "Run"
                        onClicked: root.running = !root.running
                    }
                    Button {
                        enabled: root.painterStarted
                        width: Math.min(implicitWidth, actions.buttonLimit)
                        text: "Burst"
                        onClicked: emitter.burst(180)
                    }
                }
            }
        }

        GroupBox {
            title: "ShaderEffectSource"
            Layout.fillWidth: true
            Layout.fillHeight: true

            Rectangle {
                id: scene
                anchors.fill: parent
                color: "#f8fafc"

                Rectangle {
                    id: sourceItem
                    width: Math.min(parent.width, parent.height) * 0.42
                    height: width
                    anchors.centerIn: parent
                    radius: 12
                    color: "#fde68a"
                    border.color: "#92400e"

                    Text {
                        anchors.centerIn: parent
                        text: "source"
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        font.pixelSize: 22
                        minimumPixelSize: 8
                        fontSizeMode: Text.HorizontalFit
                    }

                    RotationAnimation on rotation {
                        from: 0
                        to: 360
                        duration: 3600
                        loops: Animation.Infinite
                    }
                }

                ShaderEffectSource {
                    id: sourceTexture
                    sourceItem: sourceItem
                    hideSource: false
                    live: true
                    recursive: false
                }

                ShaderEffect {
                    id: textureShader
                    objectName: "gallery-shader"
                    width: sourceItem.width
                    height: sourceItem.height
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    anchors.margins: 26
                    property variant src: sourceTexture
                    property real pulse: 0
                    fragmentShader: "qrc:/shaders/source.frag" + appShaderSuffix
                    NumberAnimation on pulse {
                        from: 0
                        to: 6.28318
                        duration: 1800
                        loops: Animation.Infinite
                    }
                }

                Label {
                    anchors.left: parent.left
                    anchors.top: parent.top
                    anchors.margins: 12
                    text: "Live texture source"
                }
            }
        }
    }
}
