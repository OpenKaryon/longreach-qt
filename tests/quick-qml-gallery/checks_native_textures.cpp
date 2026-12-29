// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
//
// Platform texture interfaces need an initialized scene graph and a real
// backend. Desktop probes run in a fresh child process and select the API
// before QApplication exists. Packaged mobile apps reuse the initialized application and its API.
// Both render an image-backed texture and inspect its native handle on the
// render thread after Qt committed the upload.

#include "../common/smokecheck.h"

#if QT_VERSION_MAJOR >= 6

#include "native-texture-result.h"
#include <QCoreApplication>
#include <QEventLoop>
#include <QImage>
#include <QProcess>
#include <QProcessEnvironment>
#include <QQuickItem>
#include <QQuickWindow>
#include <QSGRendererInterface>
#include <QSGSimpleTextureNode>
#include <QSGTexture>
#include <QTimer>
#include <QtQuick/qsgtexture_platform.h>

#include <atomic>
#include <cstdio>
#include <cstdlib>

#ifdef Q_OS_WIN
#include <windows.h>
#include <d3d12.h>
#endif

static int probeNativeTexture(const QByteArray &backend, SmokeReporter *reporter);

namespace {

#if defined(Q_OS_WIN) && defined(__ID3D12Device2_INTERFACE_DEFINED__)
// Run only in the parent after the child has tried Qt without a preloaded
// D3D12 module. Match QRhi's minimum feature level and device interface.
static bool nativeD3D12Available()
{
    const HMODULE module = LoadLibraryExW(L"d3d12.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!module)
        return false;
    const auto createDevice = reinterpret_cast<decltype(&D3D12CreateDevice)>(
            GetProcAddress(module, "D3D12CreateDevice"));
    ID3D12Device2 *device = nullptr;
    const bool available = createDevice && SUCCEEDED(createDevice(nullptr, D3D_FEATURE_LEVEL_11_0,
            __uuidof(ID3D12Device2), reinterpret_cast<void **>(&device)));
    if (device)
        device->Release();
    FreeLibrary(module);
    return available;
}
#endif

static QSGRendererInterface::GraphicsApi graphicsApiFor(const QByteArray &backend)
{
    if (backend == "opengl") return QSGRendererInterface::OpenGL;
    if (backend == "vulkan") return QSGRendererInterface::Vulkan;
    if (backend == "metal") return QSGRendererInterface::Metal;
    if (backend == "d3d11") return QSGRendererInterface::Direct3D11;
    if (backend == "d3d12") return QSGRendererInterface::Direct3D12;
    return QSGRendererInterface::Unknown;
}

static QString graphicsApiName(int api)
{
    switch (api) {
    case -1: return QStringLiteral("uninitialized");
    case QSGRendererInterface::Software: return QStringLiteral("software");
    case QSGRendererInterface::OpenVG: return QStringLiteral("openvg");
    case QSGRendererInterface::OpenGL: return QStringLiteral("opengl");
    case QSGRendererInterface::Vulkan: return QStringLiteral("vulkan");
    case QSGRendererInterface::Metal: return QStringLiteral("metal");
    case QSGRendererInterface::Direct3D11: return QStringLiteral("d3d11");
    case QSGRendererInterface::Direct3D12: return QStringLiteral("d3d12");
    case QSGRendererInterface::Null: return QStringLiteral("null");
    default: return QStringLiteral("unknown");
    }
}

class SmokeNativeTextureItem : public QQuickItem
{
public:
    explicit SmokeNativeTextureItem(const QByteArray &backend)
        : m_backend(backend)
    {
        setFlag(ItemHasContents);
        setWidth(32);
        setHeight(32);
    }

    int paintedApi() const { return m_paintedApi.load(); }
    bool complete() const { return m_complete.load(); }
    bool succeeded() const { return m_succeeded.load(); }

protected:
    QSGNode *updatePaintNode(QSGNode *oldNode, UpdatePaintNodeData *) override
    {
        // A compiled native interface may expose the *active* backend's
        // handle even for a different API. Never interpret a GL name as a
        // Metal texture (or vice versa). Reusing a scene graph can skip the
        // per-window initialization signal, so record the actual draw API.
        const auto actual = window()->rendererInterface()->graphicsApi();
        m_paintedApi = int(actual);
        if (actual != graphicsApiFor(m_backend)) {
            m_succeeded = false;
            m_complete = true;
            return oldNode;
        }
        QSGSimpleTextureNode *node = static_cast<QSGSimpleTextureNode *>(oldNode);
        if (!node) {
            QImage image(32, 32, QImage::Format_RGBA8888);
            image.fill(Qt::magenta);
            QSGTexture *texture = window()->createTextureFromImage(
                image, QQuickWindow::TextureHasAlphaChannel);
            if (!texture) {
                m_complete = true;
                return nullptr;
            }
            node = new QSGSimpleTextureNode;
            node->setOwnsTexture(true);
            node->setTexture(texture);
            node->setRect(boundingRect());
            m_texture = texture;
            return node;
        }

        bool ok = false;
        if (m_backend == "opengl") {
#if QT_CONFIG(opengl)
            const auto *native =
                m_texture->nativeInterface<QNativeInterface::QSGOpenGLTexture>();
            ok = native && native->nativeTexture() != 0;
#endif
        } else if (m_backend == "vulkan") {
#if QT_CONFIG(vulkan)
            const auto *native =
                m_texture->nativeInterface<QNativeInterface::QSGVulkanTexture>();
            ok = native && native->nativeImage() != VK_NULL_HANDLE
                 && native->nativeImageLayout() != VK_IMAGE_LAYOUT_UNDEFINED;
#endif
        } else if (m_backend == "metal") {
#if QT_CONFIG(metal)
            const auto *native =
                m_texture->nativeInterface<QNativeInterface::QSGMetalTexture>();
            ok = native && native->nativeTexture();
#endif
        } else if (m_backend == "d3d11") {
#ifdef Q_OS_WIN
            const auto *native =
                m_texture->nativeInterface<QNativeInterface::QSGD3D11Texture>();
            ok = native && native->nativeTexture();
#endif
        } else if (m_backend == "d3d12") {
#ifdef Q_OS_WIN
            const auto *native =
                m_texture->nativeInterface<QNativeInterface::QSGD3D12Texture>();
            ok = native && native->nativeTexture();
            if (native)
                Q_UNUSED(native->nativeResourceState());
#endif
        }
        m_succeeded = ok;
        m_complete = true;
        return node;
    }

private:
    QByteArray m_backend;
    QSGTexture *m_texture = nullptr;
    std::atomic<int> m_paintedApi { -1 };
    std::atomic_bool m_complete { false };
    std::atomic_bool m_succeeded { false };
};

static void addBackendCheck(SmokeReporter &r, const QByteArray &backend,
                            bool compiledIn)
{
    r.check(QStringLiteral("scenegraph/native-texture-%1")
                .arg(QString::fromLatin1(backend)),
            [&r, backend, compiledIn](QString &d) {
        if (!compiledIn) {
            r.skip(d, QStringLiteral("backend not compiled for this target"));
            return false;
        }
#if defined(LONGREACH_ANDROID_APK) || defined(Q_OS_IOS)
        // An installed mobile application cannot spawn itself. Exercise the
        // same renderer probe in this initialized application.
        const int result = probeNativeTexture(backend, &r);
        if (result == 77) {
            r.skip(d, QStringLiteral("selected graphics API is unavailable at runtime"));
            return false;
        }
        return result == 0;
#else
        QProcess child;
        QProcessEnvironment environment = QProcessEnvironment::systemEnvironment();
#if defined(Q_OS_UNIX) && !defined(Q_OS_DARWIN) && !defined(Q_OS_ANDROID)
        // The parent may run offscreen; the render probe needs a real X11
        // window. Elsewhere the child keeps the native platform: forcing xcb on
        // Windows or macOS makes Qt stop on a "platform plugin" error dialog.
        environment.insert(QStringLiteral("QT_QPA_PLATFORM"), QStringLiteral("xcb"));
#endif
        child.setProcessEnvironment(environment);
        child.start(QCoreApplication::applicationFilePath(),
                    QStringList() << QStringLiteral("--native-texture-probe")
                                  << QString::fromLatin1(backend));
        if (!child.waitForStarted(3000) || !child.waitForFinished(10000)) {
            d = QStringLiteral("probe did not finish: %1").arg(child.errorString());
            return false;
        }
        if (child.exitStatus() == QProcess::NormalExit && child.exitCode() == 77) {
            const QString reason = QString::fromLocal8Bit(child.readAllStandardError()).trimmed();
#if defined(Q_OS_WIN) && defined(__ID3D12Device2_INTERFACE_DEFINED__)
            if (backend == "d3d12" && nativeD3D12Available()) {
                d = QStringLiteral("Direct3D 12 works natively but Qt could not start it. ") + reason;
                return false;
            }
#endif
            r.skip(d, QStringLiteral("selected graphics API is unavailable at runtime")
                          + (reason.isEmpty() ? QString()
                                              : QStringLiteral(": ") + reason.section(QLatin1Char('\n'), -1)));
            return false;
        }
        d = QString::fromLocal8Bit(child.readAllStandardError()).trimmed();
        return child.exitStatus() == QProcess::NormalExit && child.exitCode() == 0;
#endif
    });
}

} // namespace

bool configureNativeTextureProbe(const QByteArray &backend)
{
    const QSGRendererInterface::GraphicsApi api = graphicsApiFor(backend);
    if (api == QSGRendererInterface::Unknown)
        return false;
    QQuickWindow::setGraphicsApi(api);
    return true;
}

static int probeNativeTexture(const QByteArray &backend, SmokeReporter *reporter)
{
#if defined(LONGREACH_ANDROID_APK) || defined(Q_OS_IOS)
    QEventLoop eventLoop;
#endif
    std::atomic<int> observedApi { -1 };
    std::atomic_bool active { false };
    std::atomic_bool graphError { false };
    QQuickWindow window;
    window.resize(48, 48);
    const auto requested = graphicsApiFor(backend);
    QObject::connect(&window, &QQuickWindow::sceneGraphInitialized, &window, [&, requested] {
        // On mobile the active renderer is shared by every probe.
        const auto actual = window.rendererInterface()->graphicsApi();
        observedApi = int(actual);
        if (actual == requested)
            active = true;
    }, Qt::DirectConnection);
    // Without a handler Qt Quick stops on qFatal when the graphics API cannot
    // be initialized (no D3D12 on Windows 7, no D3D11 device in a VM without
    // 3D). That is an unavailable API, reported as a skip.
    QObject::connect(&window, &QQuickWindow::sceneGraphError, &window,
                     [&](QQuickWindow::SceneGraphError, const QString &message) {
        std::fprintf(stderr, "%s\n", qPrintable(message));
        std::fflush(stderr);
        graphError = true;
#if defined(LONGREACH_ANDROID_APK) || defined(Q_OS_IOS)
        QMetaObject::invokeMethod(&eventLoop, [&eventLoop] { eventLoop.quit(); },
                                  Qt::QueuedConnection);
#else
        std::_Exit(nativeTextureResult(active, true, false, false));
#endif
    }, Qt::DirectConnection);
    SmokeNativeTextureItem item(backend);
    item.setParentItem(window.contentItem());

    QTimer updates;
    QObject::connect(&updates, &QTimer::timeout, [&]() {
        item.update();
        if (item.complete()) {
#if defined(LONGREACH_ANDROID_APK) || defined(Q_OS_IOS)
            eventLoop.quit();
#else
            QCoreApplication::quit();
#endif
        }
    });
    updates.start(25);
#if defined(LONGREACH_ANDROID_APK) || defined(Q_OS_IOS)
    QTimer::singleShot(7000, &eventLoop, &QEventLoop::quit);
#else
    QTimer::singleShot(7000, qApp, &QCoreApplication::quit);
#endif
    window.show();
#if defined(LONGREACH_ANDROID_APK) || defined(Q_OS_IOS)
    const int eventResult = eventLoop.exec();
#else
    const int eventResult = qApp->exec();
#endif
    const int painted = item.paintedApi();
    if (painted != -1) {
        observedApi = painted;
        if (painted == int(requested))
            active = true;
    }
    const bool complete = item.complete();
    const bool succeeded = item.succeeded();
    const bool error = graphError || eventResult != 0;
    const int result = nativeTextureResult(active, error, complete, succeeded);
    if (reporter) {
        // Report on the application thread, never from sceneGraphInitialized.
        reporter->observe(QStringLiteral("scenegraph/texture-probe/") + QString::fromLatin1(backend),
            QStringLiteral("observed=%1 complete=%2 handle=%3 error=%4 result=%5")
                .arg(graphicsApiName(observedApi.load())).arg(complete).arg(succeeded).arg(error).arg(result));
    }
    return result;
}

int runNativeTextureProbe(const QByteArray &backend)
{
    return probeNativeTexture(backend, nullptr);
}

void checkNativeTextures(SmokeReporter &r)
{
#if QT_CONFIG(opengl)
    const bool openGl = true;
#else
    const bool openGl = false;
#endif
#if QT_CONFIG(vulkan)
    const bool vulkan = true;
#else
    const bool vulkan = false;
#endif
#if QT_CONFIG(metal)
    const bool metal = true;
#else
    const bool metal = false;
#endif
#ifdef Q_OS_WIN
    const bool windows = true;
#else
    const bool windows = false;
#endif
    addBackendCheck(r, "opengl", openGl);
    addBackendCheck(r, "vulkan", vulkan);
    addBackendCheck(r, "metal", metal);
    addBackendCheck(r, "d3d11", windows);
    addBackendCheck(r, "d3d12", windows);
}

#else

void checkNativeTextures(SmokeReporter &r)
{
    r.check("scenegraph/native-textures", [&r](QString &d) {
        r.skip(d, QStringLiteral("native QSG texture interfaces are Qt 6 only"));
        return false;
    });
}

#endif
