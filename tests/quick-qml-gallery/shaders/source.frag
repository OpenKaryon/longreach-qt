// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
uniform lowp float qt_Opacity;
uniform sampler2D src;
uniform highp float pulse;
varying highp vec2 qt_TexCoord0;
void main() {
    highp vec2 uv = qt_TexCoord0;
    highp float wave = sin((uv.x + uv.y + pulse) * 18.0) * 0.015;
    lowp vec4 c = texture2D(src, uv + vec2(wave, -wave));
    gl_FragColor = vec4(c.rgb * vec3(0.75, 0.95, 1.15), c.a * qt_Opacity);
}
