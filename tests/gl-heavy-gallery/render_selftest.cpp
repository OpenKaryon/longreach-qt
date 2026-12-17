// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
#include "gl-heavy.h"
#include "glcaps.h"
#include "../common/smokecheck.h"

#include <QApplication>
#include <QElapsedTimer>
#include <QEventLoop>
#include <QImage>
#include <QMainWindow>
#include <QStringList>
#include <QTabWidget>
#include <QThread>
#include <QWindow>
#include <functional>

#include <QtDataVisualization/QAbstract3DGraph>
#include <Qt3DExtras/Qt3DWindow>
#include <Qt3DExtras/QForwardRenderer>
#include <Qt3DRender/QFrustumCulling>
#include <Qt3DRender/QRenderCapture>

#if QT_VERSION_MAJOR < 6
using namespace QtDataVisualization;
#endif

namespace {
bool waitFor(const std::function<bool()> &ready, int timeout = 10000)
{
    QElapsedTimer clock;
    clock.start();
    for (;;) {
        if (ready())
            return true;
        if (clock.elapsed() >= timeout)
            return false;
        QCoreApplication::processEvents(QEventLoop::AllEvents, 20);
        QThread::msleep(5);
    }
}

QWindow *galleryWindow(const QString &name)
{
    for (QWindow *window : QGuiApplication::allWindows()) {
        if (window->objectName() == name && window->isVisible())
            return window;
    }
    return nullptr;
}

int colouredPixels(const QImage &frame)
{
    const QImage image = frame.convertToFormat(QImage::Format_RGB32);
    int coloured = 0;
    for (int y = 0; y < image.height(); ++y) {
        const QRgb *row = reinterpret_cast<const QRgb *>(image.constScanLine(y));
        for (int x = 0; x < image.width(); ++x) {
            const int hi = qMax(qRed(row[x]), qMax(qGreen(row[x]), qBlue(row[x])));
            const int lo = qMin(qRed(row[x]), qMin(qGreen(row[x]), qBlue(row[x])));
            if (hi - lo > 40)
                ++coloured;
        }
    }
    return coloured;
}

bool checkImage(const QImage &frame, const QString &name, QString &detail)
{
    if (frame.isNull()) {
        detail = QStringLiteral("renderer returned an empty image");
        return false;
    }
    const int coloured = colouredPixels(frame);
    const QString path = smokeArtifactDirectory().filePath(name + QStringLiteral(".png"));
    const bool saved = frame.save(path, "PNG") && QImage(path, "PNG").size() == frame.size();
    detail = QStringLiteral("%1x%2 coloured=%3; %4")
            .arg(frame.width()).arg(frame.height()).arg(coloured).arg(path);
    // The grid, labels, floor and clear colour alone must not pass. All three
    // gallery scenes contain coloured geometry. Ordinary screenshots also
    // qualify its shape, layout and embedding, which this numeric check cannot.
    return saved && frame.width() >= 100 && frame.height() >= 100 && coloured >= 100;
}
}

int runGlGallerySelfTest(QMainWindow &window, QTabWidget &tabs, bool dataVisEnabled)
{
    SmokeReporter report("gl-gallery");
    report.setTrace(true);
    int inspectMs = 0;
    const QString prefix = QStringLiteral("--gallery-inspect-ms=");
    for (const QString &argument : QCoreApplication::arguments()) {
        if (!argument.startsWith(prefix))
            continue;
        bool ok = false;
        inspectMs = argument.mid(prefix.size()).toInt(&ok);
        if (!ok || inspectMs < 0 || inspectMs > 60000) {
            qWarning("gallery-inspect-ms must be between 0 and 60000");
            return 2;
        }
    }
    // Optional bounded pauses expose the same live windows for ordinary screen
    // inspection. Renderer capture alone cannot qualify their native embedding.
    const auto inspectScene = [inspectMs](const QString &scene) {
        if (!inspectMs)
            return;
        qInfo("OBSERVE: gallery-inspect - scene=%s hold_ms=%d", qPrintable(scene), inspectMs);
        QElapsedTimer elapsed;
        elapsed.start();
        waitFor([&] { return elapsed.elapsed() >= inspectMs; }, inspectMs + 1000);
    };
    QTabWidget *graphs = nullptr;
    const QStringList names = {QStringLiteral("bars"), QStringLiteral("scatter"),
                               QStringLiteral("bars")};
    for (int index = 0; index < names.size(); ++index) {
        const QString name = names.at(index);
        const QString artifact = index == 2 ? QStringLiteral("gl-bars-return")
                                            : QStringLiteral("gl-") + name;
        report.check(artifact, [&](QString &detail) {
            if (!dataVisEnabled) {
                report.skip(detail, QStringLiteral("DataVisualization disabled by the gallery's driver gate"));
                return false;
            }
            tabs.setCurrentIndex(1);
            if (!waitFor([&] {
                    graphs = tabs.currentWidget()->findChild<QTabWidget *>();
                    return graphs != nullptr;
                })) {
                detail = QStringLiteral("DataVisualization gallery did not open");
                return false;
            }
            graphs->setCurrentIndex(index == 1 ? 1 : 0);
            QAbstract3DGraph *graph = nullptr;
            if (!waitFor([&] {
                    graph = qobject_cast<QAbstract3DGraph *>(galleryWindow(name));
                    return graph && graph->hasContext() && graph->isExposed();
                })) {
                detail = name + QStringLiteral(" window did not become exposed with a context");
                return false;
            }
            QImage frame;
            waitFor([&] {
                frame = graph->renderToImage(0, QSize(320, 300));
                return colouredPixels(frame) >= 100;
            }, 5000);
            const bool passed = checkImage(frame, artifact, detail);
            if (passed)
                inspectScene(artifact);
            return passed;
        });
    }
    report.check("gl-qt3d", [&](QString &detail) {
        if (!glCaps().qt3dSceneSupported()) {
            report.skip(detail, QStringLiteral("scene material techniques unavailable on this driver"));
            return false;
        }
        tabs.setCurrentIndex(2);
        Qt3DExtras::Qt3DWindow *view = nullptr;
        if (!waitFor([&] {
                view = qobject_cast<Qt3DExtras::Qt3DWindow *>(
                        galleryWindow(QStringLiteral("qt3d-showcase")));
                return view && view->isExposed();
            })) {
            detail = QStringLiteral("Qt3D window did not become exposed");
            return false;
        }
        auto *culling = view->defaultFrameGraph()->findChild<Qt3DRender::QFrustumCulling *>();
        if (!culling) {
            detail = QStringLiteral("default forward framegraph has no culling node");
            return false;
        }
        // Add a capture leaf to the existing forward framegraph; it preserves
        // the scene's technique filter, camera, clear, viewport and culling.
        auto *capture = new Qt3DRender::QRenderCapture(culling);
        QImage image;
        QElapsedTimer deadline;
        deadline.start();
        do {
            auto *reply = capture->requestCapture();
            const int remaining = qMax(0, 20000 - int(deadline.elapsed()));
            if (!reply || !waitFor([&] { return reply->isComplete(); }, remaining)) {
                if (reply) reply->deleteLater();
                detail = QStringLiteral("Qt3D render capture did not complete");
                return false;
            }
            image = reply->image();
            reply->deleteLater();
            // Geometry jobs and shader compilation may finish after the first
            // clear-only frame. Require actual coloured geometry by a deadline.
        } while (colouredPixels(image) < 100 && deadline.elapsed() < 20000);
        const bool passed = checkImage(image, QStringLiteral("gl-qt3d"), detail);
        if (passed)
            inspectScene(QStringLiteral("gl-qt3d"));
        return passed;
    });
    window.close();
    QCoreApplication::processEvents();
    return report.summary();
}
