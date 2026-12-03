// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float pulse;
};
layout(binding = 1) uniform sampler2D src;
void main() {
    highp vec2 uv = qt_TexCoord0;
    highp float wave = sin((uv.x + uv.y + pulse) * 18.0) * 0.015;
    lowp vec4 c = texture(src, uv + vec2(wave, -wave));
    fragColor = vec4(c.rgb * vec3(0.75, 0.95, 1.15), c.a * qt_Opacity);
}
