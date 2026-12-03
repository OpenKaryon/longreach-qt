// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
uniform lowp float qt_Opacity;
uniform highp float t;
varying highp vec2 qt_TexCoord0;
void main() {
    highp vec2 p = qt_TexCoord0 - vec2(0.5, 0.5);
    highp float d = length(p);
    gl_FragColor = vec4(qt_TexCoord0.x, 0.65 + 0.25 * sin(t + d * 18.0), qt_TexCoord0.y, qt_Opacity);
}
