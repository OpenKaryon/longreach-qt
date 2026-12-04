// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
//
// What this machine's OpenGL can actually do, asked once and shared by the
// gallery tabs.
//
// The gallery used to assume a working modern context and show a black
// rectangle when there was not one. On the XP box - VMware SVGA3D with Mesa
// 10.0, which tops out at OpenGL 2.1 - that produced three different silent
// failures at once: Qt3D drew some entities and not others, Q3DSurface drew
// nothing, and clicking the surface tab left the two that had been working
// broken as well. None of them said why.
//
// A tab that cannot work should say so, in the same spirit as a check that
// skips itself with a reason rather than failing.
#ifndef GLCAPS_H
#define GLCAPS_H

#include <QString>

class QWidget;

struct GlCaps
{
    bool contextCreated = false;
    bool openGLES = false;
    int major = 0;
    int minor = 0;
    int vertexTextureUnits = 0;   // 0 means no vertex texture fetch at all
    bool uintElementIndices = false; // ES2 needs GL_OES_element_index_uint
    bool gpuShader4 = false;      // GL_EXT_gpu_shader4, needed by the flat qualifier
    QString vendor;
    QString renderer;
    QString version;

    int versionValue() const { return major * 10 + minor; }

    // Keep the conservative desktop gate for the older Mesa pipeline. The
    // OpenGL ES technique is a different API: ES 3.0 is not desktop GL 3.0.
    bool qt3dFullySupported() const {
        return contextCreated && versionValue() >= (openGLES ? 30 : 32);
    }

    // The ES2 techniques cover the lit mesh catalogue. PBR remains gated
    // separately because QMetalRoughMaterial only has ES3/desktop GL3 techniques.
    bool qt3dSceneSupported() const {
        return contextCreated && (openGLES ? versionValue() >= 20 : versionValue() >= 32);
    }

    // Q3DSurface needs vertex texture fetch. The desktop scene also needs
    // the flat-shader extension; the ES scene explicitly uses smooth normals.
    // Keep the older Mesa desktop guard, where a failed surface shader can
    // leave the sibling graphs in a broken shared-context state.
    bool surfaceSupported() const {
        return contextCreated && vertexTextureUnits > 0
            && (gpuShader4 || (openGLES && versionValue() >= 30));
    }

    QString describe() const;
};

// Probed once on first call, on an offscreen surface, before any tab is built.
const GlCaps &glCaps();

// A framed, word-wrapped explanation to put where a 3D view would have gone.
QWidget *makeUnsupportedPlaceholder(const QString &title, const QString &why);

#endif // GLCAPS_H
