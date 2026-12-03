// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float t;
};
void main() {
    highp vec2 p = qt_TexCoord0 - vec2(0.5, 0.5);
    highp float d = length(p);
    fragColor = vec4(qt_TexCoord0.x, 0.65 + 0.25 * sin(t + d * 18.0), qt_TexCoord0.y, qt_Opacity);
}
