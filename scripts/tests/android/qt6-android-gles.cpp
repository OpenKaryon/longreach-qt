// SPDX-License-Identifier: GPL-3.0-or-later
// Host fixture for the insertions in the Qt 6.8 GLES backend.
#include <cassert>
#include <cstring>
#include <vector>

using GLuint = unsigned;
using uint = unsigned;
#define qstrcmp std::strcmp
#ifdef Q_OS_ANDROID
constexpr bool android = true;
#else
constexpr bool android = false;
#endif

struct Caps {
    bool gles;
    int ctxMajor, ctxMinor;
    bool fixedIndexPrimitiveRestart;
};

static bool restart(Caps caps, const char *renderer, const char *version)
{
#include "restart.inc"
    return caps.fixedIndexPrimitiveRestart;
}

struct Attribute {
    int index;
    int location() const { return index; }
};

struct Layout {
    std::vector<Attribute> slots;
    auto cbeginAttributes() const { return slots.cbegin(); }
    auto cendAttributes() const { return slots.cend(); }
};

struct QGles2GraphicsPipeline {
    Layout m_vertexInputLayout;
};
#define QRHI_RES(type, p) static_cast<type *>(p)

struct CommandBufferExecTrackedState {
    static constexpr int TRACKED_ATTRIB_COUNT = 16;
    bool enabledAttribArrays[TRACKED_ATTRIB_COUNT] = {};
    struct { QGles2GraphicsPipeline *ps = nullptr; } lastBindVertexBuffer;
};

struct GL {
    unsigned active;
    void glDisableVertexAttribArray(GLuint i) {
        assert(i < 16 && (active & (1u << i)));
        active &= ~(1u << i);
    }
};

static void transition(unsigned before, unsigned wanted)
{
    CommandBufferExecTrackedState state;
    QGles2GraphicsPipeline previous, next;
    state.lastBindVertexBuffer.ps = &previous;
    for (int i = 0; i < 16; ++i) {
        state.enabledAttribArrays[i] = before & (1u << i);
        if (wanted & (1u << i))
            next.m_vertexInputLayout.slots.push_back({i});
    }
    // Layouts may also use locations outside Qt's tracked range.
    next.m_vertexInputLayout.slots.push_back({16});
    struct { struct { struct { QGles2GraphicsPipeline *ps; } bindGraphicsPipeline; } args; } cmd{};
    cmd.args.bindGraphicsPipeline.ps = &next;
    GL gl{before};
    GL *f = &gl;
#include "switch.inc"
    assert(gl.active == (android ? before & wanted : before));
    for (int i = 0; i < 16; ++i)
        assert(state.enabledAttribArrays[i] == bool(gl.active & (1u << i)));
    // A -> B -> A with the same vertex buffer needs a fresh bind if B retired slots.
    assert(state.lastBindVertexBuffer.ps == ((android && (before & ~wanted)) ? nullptr : &previous));
#include "finish.inc"
    assert(gl.active == (android ? 0u : before));
}

// Model the two storage branches immediately after glBindTexture.
static int textureStorage(GLuint target, bool loadStore)
{
    constexpr GLuint GL_TEXTURE_EXTERNAL_OES = 0x8D65;
#include "external.inc"
    if (!loadStore)
        return 1; // glTexImage2D
    else
        return 2; // immutable storage
    return 0; // the producer owns the image
}

int main()
{
    for (bool loadStore : {false, true}) {
        const int ordinary = loadStore ? 2 : 1;
        assert(textureStorage(0x0DE1, loadStore) == ordinary); // GL_TEXTURE_2D
        assert(textureStorage(0x8D65, loadStore) == (android ? 0 : ordinary));
    }
    const char *r = "Android Emulator OpenGL ES Translator (Google SwiftShader)";
    const char *v = "OpenGL ES 3.0 (OpenGL ES 3.0 SwiftShader 4.0.0.1)";
    const Caps base{true, 3, 0, true};
    assert(restart(base, r, v) == !android);
    assert(restart(base, "Google SwiftShader", v));
    assert(restart(base, r, "OpenGL ES 3.0 (OpenGL ES 3.0 SwiftShader 4.0.0.10)"));
    assert(restart(base, nullptr, v) && restart(base, r, nullptr));
    assert(restart({true, 3, 1, true}, r, v));
    assert(restart({false, 3, 0, true}, r, v));
    assert(!restart({true, 2, 0, false}, r, v));
    for (unsigned mask = 0; mask <= 0xffff; ++mask) {
        transition(mask, mask);
        transition(mask, mask ^ 0xffff);
        transition(mask, (mask * 2053 + 31) & 0xffff);
    }
}
