// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon

import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Item {
    id: root
    readonly property bool shaderReady: shader.status !== ShaderEffect.Error
    readonly property int shaderStatus: shader.status
    // Reserve room for the 16 px label at (18, 28), including descenders.
    readonly property bool demoFits: canvas.width >= 160 && canvas.height >= 32
    readonly property string shaderError: shader.log

    ResponsiveRow {
        // Stacking two group boxes on a short landscape screen can leave
        // less than one control's height inside each box.
        compactColumns: width >= 420 && height < 240 ? 2 : 1
        anchors.fill: parent
        anchors.margins: 12
        spacing: 12

        GroupBox {
            title: "Canvas"
            Layout.preferredWidth: 200
            Layout.fillWidth: true
            Layout.fillHeight: true

            Canvas {
                id: canvas
                anchors.fill: parent
                property real phase: 0
                onPaint: {
                    var ctx = getContext("2d")
                    ctx.reset()
                    ctx.fillStyle = "#f8fafc"
                    ctx.fillRect(0, 0, width, height)
                    ctx.lineWidth = 3
                    ctx.strokeStyle = "#0f766e"
                    ctx.beginPath()
                    for (var x = 0; x < width; x += 8) {
                        var y = height / 2 + Math.sin((x + phase) / 26) * height * 0.28
                        if (x === 0)
                            ctx.moveTo(x, y)
                        else
                            ctx.lineTo(x, y)
                    }
                    ctx.stroke()
                    ctx.fillStyle = "#1f2937"
                    ctx.font = "16px sans-serif"
                    ctx.fillText("Canvas 2D paint", 18, 28)
                }
                NumberAnimation on phase {
                    from: 0
                    to: 240
                    duration: 2200
                    loops: Animation.Infinite
                    onRunningChanged: canvas.requestPaint()
                }
                onPhaseChanged: requestPaint()
            }
        }

        GroupBox {
            title: "ShaderEffect and transforms"
            Layout.preferredWidth: 200
            Layout.fillWidth: true
            Layout.fillHeight: true

            Rectangle {
                anchors.fill: parent
                color: "#111827"

                ShaderEffect {
                    id: shader
                    objectName: "gallery-shader"
                    anchors.centerIn: parent
                    width: Math.min(parent.width, parent.height) * 0.72
                    height: width
                    property real t: 0
                    fragmentShader: "qrc:/shaders/canvas.frag" + appShaderSuffix
                    NumberAnimation on t {
                        from: 0
                        to: 6.28318
                        duration: 2400
                        loops: Animation.Infinite
                    }

                    RotationAnimation on rotation {
                        from: 0
                        to: 360
                        duration: 9000
                        loops: Animation.Infinite
                    }
                }

                Label {
                    anchors.left: parent.left
                    anchors.bottom: parent.bottom
                    anchors.margins: 12
                    color: "white"
                    text: "ShaderEffect"
                }
            }
        }
    }
}
