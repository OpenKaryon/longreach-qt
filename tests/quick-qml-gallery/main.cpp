// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
//
// quick-qml - visual Qt Quick / Controls 2 / Shapes showcase + headless self-test.
//
//   quick-qml-gallery              show the gallery window (Controls, Shapes,
//                                 animations, a model-backed ListView)
//   quick-qml-gallery --selftest   run headless QQmlEngine/QJSEngine checks,
//                                 print PASS/FAIL, exit non-zero on failure
//                                 (no window shown)
//   quick-qml-gallery --gallery-selftest  verify the real Qt 5/6 QML window
#include "../common/smokecheck.h"
#include "../common/crashinfo.h"

#include <QApplication>
#include <QUrl>
#if defined(QT_WIN95_SUPPORT)
#include <cstdio>
#endif

#if QT_VERSION_MAJOR >= 6
#include <QQuickStyle>
#include <cstring>
#endif

#if SMOKE_QT5
#include <QElapsedTimer>
#include <QImage>
#include <QQuickWindow>
#include <QSGRendererInterface>
#include <QQuickItem>
#if defined(Q_OS_IOS)
#include "../common/artifacts.h"
#include <QJsonDocument>
#include <QJsonObject>
#include <QScreen>
#endif
#include <QTimer>
#include <QOperatingSystemVersion>
#include <QQmlApplicationEngine>
#include <QQmlContext>
#else
// Qt 4's QtDeclarative is QtQuick 1: a QGraphicsView scene driven by
// QDeclarative* classes. The engine, the view and the QML dialect all differ,
// so the Qt 4 window is built separately rather than guarded line by line, and
// it loads its own QML 1 file from qml_qt4/.
#include <QDeclarativeView>
#include <QDeclarativeEngine>
#include <QDeclarativeExtensionPlugin>
#include <QGLWidget>
#include <QtPlugin>
#include "qt4_static_imports.h"

Q_IMPORT_PLUGIN(qsvg)

#endif

int runSelfTest();
#if QT_VERSION_MAJOR >= 6
bool configureNativeTextureProbe(const QByteArray &backend);
int runNativeTextureProbe(const QByteArray &backend);
#ifdef SMOKE_HAVE_QUICK3D
int runQuick3DExtensionProbe();
#endif
#endif

#if SMOKE_QT5
// Qt Quick delegates and Control content items follow the visual tree; their
// QObject ownership can stay in a delegate model or another creation context.
static QQuickItem *findVisualItem(QQuickItem *root, const QString &name)
{
    if (root->objectName() == name) return root;
    for (QQuickItem *child : root->childItems())
        if (QQuickItem *found = findVisualItem(child, name)) return found;
    return nullptr;
}

#if defined(Q_OS_IOS)
// Only the optional interactive run writes these transitions. Do not retain
// delegate pointers: TableView may recycle them when the viewport changes.
class GalleryLifecycle final : public QObject
{
public:
    explicit GalleryLifecycle(QQuickWindow *window)
        : QObject(window), view(window), runId(QString::fromLatin1(qgetenv("LONGREACH_ARTIFACT_RUN")))
    {
        const QDir dir = smokeArtifactDirectory();
        if (runId.size() != 32 || dir.dirName() != runId)
            return;
        file.setFileName(dir.filePath(QStringLiteral("gallery-lifecycle.jsonl")));
        if (!file.open(QIODevice::WriteOnly | QIODevice::NewOnly))
            return;
#if QT_VERSION_MAJOR < 6
        if (view->screen())
            view->screen()->setOrientationUpdateMask(Qt::PortraitOrientation | Qt::LandscapeOrientation
                | Qt::InvertedPortraitOrientation | Qt::InvertedLandscapeOrientation);
#endif
        connect(qGuiApp, &QGuiApplication::applicationStateChanged, this, &GalleryLifecycle::sample);
        connect(&timer, &QTimer::timeout, this, &GalleryLifecycle::sample);
        timer.start(150);
        sample();
    }

private:
    void sample()
    {
        if (!file.isOpen())
            return;
        const int page = view->property("currentSection").toInt();
        QJsonObject state{
            {QStringLiteral("state"), int(QGuiApplication::applicationState())},
            {QStringLiteral("section"), page},
            {QStringLiteral("orientation"), view->screen() ? int(view->screen()->orientation()) : 0},
            {QStringLiteral("width"), view->width()}, {QStringLiteral("height"), view->height()}
        };
        if (page == 6) {
            auto *box = findVisualItem(view->contentItem(), QStringLiteral("gallery-table-check-0"));
            if (box && box->isVisible() && box->isEnabled()
                    && box->width() > 0 && box->height() > 0
                    && QRectF(view->contentItem()->boundingRect()).contains(
                        box->mapToScene(box->boundingRect().center())))
                state.insert(QStringLiteral("checked"), box->property("checked").toBool());
        }
        if (state == previous)
            return;
        previous = state;
        state.insert(QStringLiteral("run"), runId);
        state.insert(QStringLiteral("pid"), int(QCoreApplication::applicationPid()));
        state.insert(QStringLiteral("index"), count++);
        const QByteArray line = QJsonDocument(state).toJson(QJsonDocument::Compact) + '\n';
        if (file.write(line) != line.size() || !file.flush() || count >= 512) {
            timer.stop();
            file.close();
        }
    }

    QQuickWindow *view;
    const QString runId;
    QTimer timer;
    QFile file;
    QJsonObject previous;
    int count = 0;
};
#endif

static void collectVisualItems(QQuickItem *root, const QString &name, QList<QQuickItem *> &items)
{
    if (root->objectName() == name) items.append(root);
    for (QQuickItem *child : root->childItems()) collectVisualItems(child, name, items);
}

static int runGallerySelftest(QApplication &app, QQmlApplicationEngine &engine)
{
    SmokeReporter reporter("quick-qml-gallery-render");
    auto *window = qobject_cast<QQuickWindow *>(engine.rootObjects().first());
    if (!window) {
        reporter.check("qml/gallery-window", [](QString &detail) {
            detail = QStringLiteral("QML root is not a window");
            return false;
        });
        return reporter.summary();
    }

    int frames = 0;
    int page = -1;
    int framesBeforePage = 0;
    int firstParticleFrame = -1;
    bool softwareRenderer = false;
    const int sectionCount = window->property("sectionCount").toInt();
    reporter.check("qml/gallery-section-count", [&](QString &detail) {
        detail = QStringLiteral("sections=%1").arg(sectionCount);
        return sectionCount == 14;
    });
    QElapsedTimer elapsed;
    elapsed.start();
    QTimer timer;
    QObject::connect(window, &QQuickWindow::frameSwapped, &timer, [&] { ++frames; });
    QObject::connect(&timer, &QTimer::timeout, &timer, [&] {
        if (frames <= framesBeforePage && elapsed.elapsed() < 20000) {
            window->update();
            return;
        }
        if (page < 0) {
            reporter.check("qml/gallery-first-frame", [&](QString &detail) {
                detail = QStringLiteral("frames=%1 visible=%2 size=%3x%4 compact=%5")
                    .arg(frames).arg(window->isVisible()).arg(window->width()).arg(window->height())
                    .arg(window->property("compact").toBool());
                return frames > 0 && window->isVisible() && window->width() > 0 && window->height() > 0;
            });
            softwareRenderer = window->rendererInterface()->graphicsApi() == QSGRendererInterface::Software;
            reporter.observe("qml/gallery-renderer", softwareRenderer
                ? QStringLiteral("backend=software") : QStringLiteral("backend=graphics"));
            page = 0;
        }
        const QString suffix = QStringLiteral("/%1").arg(page, 2, 10, QLatin1Char('0'));
        auto *pages = findVisualItem(window->contentItem(), QStringLiteral("gallery-pages"));
        auto *navigation = findVisualItem(window->contentItem(), QStringLiteral("gallery-navigation"));
        // The first swap can precede the emitter's first animation tick.
        // Capture a frame rendered after emission, within the same page deadline.
        if (page == 9 && !softwareRenderer && pages && pages->childItems().size() == sectionCount
                && sectionCount == 14 && elapsed.elapsed() < 20000) {
            const bool populated = pages->childItems().at(page)->property("hasParticles").toBool();
            if (!populated || firstParticleFrame < 0)
                firstParticleFrame = populated ? frames : -1;
            if (!populated || frames <= firstParticleFrame) {
                window->update();
                return;
            }
        }
        reporter.check(QStringLiteral("qml/gallery-layout") + suffix, [&](QString &detail) {
            if (!pages || !navigation || pages->childItems().size() != 14) {
                detail = QStringLiteral("gallery navigation or fourteen real pages missing");
                return false;
            }
            QQuickItem *current = pages->childItems().at(page);
            const QRectF viewport(QPointF(), QSizeF(window->width(), window->height()));
            const QRectF pageBounds(pages->mapToScene(QPointF()), QSizeF(pages->width(), pages->height()));
            const QRectF navBounds(navigation->mapToScene(QPointF()), QSizeF(navigation->width(), navigation->height()));
            detail = QStringLiteral("page=%1x%2 navigation=%3x%4 frames=%5")
                .arg(current->width()).arg(current->height()).arg(navigation->width()).arg(navigation->height())
                .arg(frames - framesBeforePage);
            reporter.observe(QStringLiteral("qml/gallery-geometry") + suffix,
                detail + QStringLiteral(" stack=%1x%2 at=%3,%4 window=%5x%6")
                    .arg(pages->width()).arg(pages->height()).arg(pageBounds.x()).arg(pageBounds.y())
                    .arg(window->width()).arg(window->height()));
            // The page can fit while its canvas or particle controls are clipped.
            // Check the controls even when the software renderer skips shaders.
            if ((page == 8 || page == 9) && !current->property("demoFits").toBool()) {
                detail += QStringLiteral(" demo content clipped");
                return false;
            }
            return window->property("currentSection").toInt() == page && current->isVisible()
                && current->width() > 0 && current->height() > 0
                && viewport.contains(pageBounds) && viewport.contains(navBounds)
                && !pageBounds.intersects(navBounds) && frames > framesBeforePage;
        });
        if (page == 0 || page == 2) {
            const QStringList names = page == 0
                ? QStringList{QStringLiteral("gallery-primary-button"), QStringLiteral("gallery-text-field"), QStringLiteral("gallery-spin-box")}
                : QStringList{QStringLiteral("gallery-open-drawer"), QStringLiteral("gallery-open-popup"), QStringLiteral("gallery-open-dialog"), QStringLiteral("gallery-open-menu")};
            reporter.check(page == 0 ? "qml/gallery-controls-fit" : "qml/gallery-popup-controls-fit", [&](QString &detail) {
                for (const QString &name : names) {
                    auto *control = findVisualItem(window->contentItem(), name);
                    if (!control || !control->isVisible()) {
                        detail = QStringLiteral("control missing: %1").arg(name);
                        return false;
                    }
                    const QPointF position = control->mapToScene(QPointF());
                    if (position.x() < 0 || position.x() + control->width() > window->width()) {
                        detail = QStringLiteral("clipped control: %1 x=%2 width=%3")
                            .arg(name).arg(position.x()).arg(control->width());
                        return false;
                    }
                }
                return true;
            });
        }
        if (page == 6) {
            reporter.check("qml/gallery-table-delegates", [&](QString &detail) {
                bool alpha = false;
                QList<QQuickItem *> labels;
                collectVisualItems(window->contentItem(), QStringLiteral("gallery-table-text"), labels);
                for (auto *label : labels)
                    alpha = alpha || (label->isVisible() && label->property("text").toString() == QStringLiteral("Alpha"));
                auto *first = findVisualItem(window->contentItem(), QStringLiteral("gallery-table-check-0"));
                auto *second = findVisualItem(window->contentItem(), QStringLiteral("gallery-table-check-1"));
                detail = QStringLiteral("text delegates=%1 Alpha=%2 first-checkbox=%3 second-checkbox=%4")
                    .arg(labels.size()).arg(alpha).arg(first != nullptr).arg(second != nullptr);
                reporter.observe(QStringLiteral("qml/table-delegates"), detail);
                return alpha && first && second && first->isVisible() && second->isVisible()
                    && first->property("checked").toBool() && !second->property("checked").toBool();
            });
        }
        const QImage image = frames > framesBeforePage ? window->grabWindow() : QImage();
        // Observe actual shader output as well as diagnostics. Qt5's batch
        // compiler can bypass QQuickCustomMaterialShader::compile(), leaving
        // its status Error and log empty despite a linked, drawing program.
        // Qt6 can report Compiled before any fragment reaches the window.
        if ((page == 8 || page == 9) && pages && pages->childItems().size() == 14) {
            QQuickItem *current = pages->childItems().at(page);
            reporter.check(QStringLiteral("qml/gallery-shader") + suffix, [&](QString &detail) {
                if (softwareRenderer) {
                    reporter.skip(detail, QStringLiteral("Qt Quick software renderer does not support ShaderEffect"));
                    return true;
                }
                auto *shader = findVisualItem(current, QStringLiteral("gallery-shader"));
                if (!shader || !shader->isVisible() || image.isNull()) {
                    detail = QStringLiteral("visible shader or captured pixels missing");
                    return false;
                }
                const QRectF logical = shader->mapRectToScene(shader->boundingRect());
                const qreal scaleX = qreal(image.width()) / window->width();
                const qreal scaleY = qreal(image.height()) / window->height();
                const QRect bounds(qRound(logical.x() * scaleX), qRound(logical.y() * scaleY),
                    qRound(logical.width() * scaleX), qRound(logical.height() * scaleY));
                if (bounds.isEmpty() || !image.rect().contains(bounds)) return false;
                int colored = 0;
                int green = 0;
                int blue = 0;
                for (int y = bounds.top(); y <= bounds.bottom(); ++y)
                    for (int x = bounds.left(); x <= bounds.right(); ++x) {
                        const QRgb pixel = image.pixel(x, y);
                        if (qGreen(pixel) > qRed(pixel) + 40 && qGreen(pixel) > qBlue(pixel) + 20) ++green;
                        if (qBlue(pixel) > qRed(pixel) + 40 && qBlue(pixel) > qGreen(pixel) + 20) ++blue;
                        if (page == 8 ? (qMax(qRed(pixel), qMax(qGreen(pixel), qBlue(pixel)))
                                - qMin(qRed(pixel), qMin(qGreen(pixel), qBlue(pixel))) > 70
                                && qMax(qRed(pixel), qMax(qGreen(pixel), qBlue(pixel))) > 140)
                            : (qRed(pixel) > 140 && qGreen(pixel) > 120 && qBlue(pixel) < 190))
                            ++colored;
                    }
                const QString log = current->property("shaderError").toString();
                detail = QStringLiteral("status=%1 shader pixels=%2 green=%3 blue=%4 log=%5")
                    .arg(current->property("shaderStatus").toInt()).arg(colored).arg(green).arg(blue).arg(log);
                reporter.observe(QStringLiteral("qml/shader-output") + suffix, detail);
#if QT_VERSION_MAJOR >= 6
                const bool diagnosticsOk = current->property("shaderReady").toBool();
#else
                const bool diagnosticsOk = log.isEmpty();
#endif
                // Require the real fragment output. In particular, Qt5's
                // magenta error fallback cannot satisfy the gradient bands
                // or the yellow source-texture check, even with an empty log.
                return diagnosticsOk && colored > 50 && (page == 9 || (green > 50 && blue > 50));
            });
        }
        if (page == 9) {
            reporter.check("qml/gallery-particle-pixels", [&](QString &detail) {
                if (softwareRenderer) {
                    reporter.skip(detail, QStringLiteral("Qt Quick software renderer does not support particles"));
                    return true;
                }
                auto *field = findVisualItem(window->contentItem(), QStringLiteral("gallery-particle-field"));
                if (!field || image.isNull() || field->width() <= 0 || field->height() <= 0) {
                    detail = QStringLiteral("particle field or captured pixels are missing");
                    return false;
                }
                const QPointF origin = field->mapToScene(QPointF());
                const qreal scaleX = qreal(image.width()) / window->width();
                const qreal scaleY = qreal(image.height()) / window->height();
                const QRect bounds(qRound(origin.x() * scaleX), qRound(origin.y() * scaleY),
                    qRound(field->width() * scaleX), qRound(field->height() * scaleY));
                reporter.observe(QStringLiteral("qml/particle-state"),
                    pages->childItems().at(page)->property("particleState").toString());
                int cyan = 0;
                for (int y = qMax(0, bounds.top()); y < qMin(image.height(), bounds.bottom()); ++y)
                    for (int x = qMax(0, bounds.left()); x < qMin(image.width(), bounds.right()); ++x) {
                        const QRgb pixel = image.pixel(x, y);
                        if (qBlue(pixel) > 120 && qGreen(pixel) > qRed(pixel) + 20) ++cyan;
                    }
                detail = QStringLiteral("cyan particle pixels=%1").arg(cyan);
                reporter.observe(QStringLiteral("qml/particle-pixels"), detail);
                return cyan > 3;
            });
        }
        reporter.check(QStringLiteral("qml/gallery-pixels") + suffix, [&](QString &detail) {
            if (image.isNull()) {
                detail = QStringLiteral("window capture is empty");
                return false;
            }
            if (!pages) return false;
            const QPointF origin = pages->mapToScene(QPointF());
            const qreal scaleX = qreal(image.width()) / window->width();
            const qreal scaleY = qreal(image.height()) / window->height();
            const QRect bounds(qRound(origin.x() * scaleX), qRound(origin.y() * scaleY),
                               qRound(pages->width() * scaleX), qRound(pages->height() * scaleY));
            // QImage::copy(null QRect) copies the whole image. Reject an
            // empty page explicitly so toolbar pixels cannot hide that defect.
            if (bounds.width() <= 0 || bounds.height() <= 0 || !image.rect().contains(bounds)) {
                detail = QStringLiteral("page capture bounds are empty or outside the image");
                return false;
            }
            const QImage content = image.copy(bounds);
            if (content.isNull()) return false;
            const QRgb first = content.pixel(0, 0);
            for (int y = 0; y < content.height(); y += qMax(1, content.height() / 32))
                for (int x = 0; x < content.width(); x += qMax(1, content.width() / 32))
                    if (content.pixel(x, y) != first) return true;
            detail = QStringLiteral("gallery page capture is a uniform fill");
            return false;
        });
        reporter.check(QStringLiteral("qml/gallery-artifact") + suffix, [&](QString &detail) {
            const QString file = page == 0 ? QStringLiteral("quick-gallery.png")
                : QStringLiteral("quick-gallery-%1.png").arg(page, 2, 10, QLatin1Char('0'));
            detail = smokeArtifactDirectory().filePath(file);
            return !image.isNull() && image.save(detail) && QImage(detail, "PNG").size() == image.size();
        });
        if (++page >= sectionCount || sectionCount != 14) {
            timer.stop();
            app.exit(reporter.summary());
            return;
        }
        framesBeforePage = frames;
        elapsed.restart();
        window->setProperty("currentSection", page);
        window->update();
    });
    timer.start(600);
    window->update();
    return app.exec();
}

static bool isWindowsXpFamily()
{
#ifdef Q_OS_WIN
    const QOperatingSystemVersion current = QOperatingSystemVersion::current();
    return current.type() == QOperatingSystemVersion::Windows && current.majorVersion() <= 5;
#else
    return false;
#endif
}

static bool hasUnreliableNativeQmlPopups()
{
#ifdef Q_OS_MACOS
    // In this static/osxcross build, separate native QML popup windows on
    // macOS can show as solid gray surfaces while staying clickable. Keep the
    // API checks in --selftest, but do not present unreadable manual examples.
    return true;
#else
    return isWindowsXpFamily();
#endif
}
#endif  // SMOKE_QT5

int main(int argc, char *argv[])
{
#if defined(QT_WIN95_SUPPORT)
    std::fputs("QML startup: entered main\n", stdout);
    std::fflush(stdout);
#endif
#ifdef Q_OS_WIN
    SmokeCrashInfo::install();
#endif
#if QT_VERSION_MAJOR >= 6
    // Qt 5's Default Controls 2 style was renamed Basic in Qt 6. Qt 6
    // otherwise selects the native Windows style, which changes every control
    // in this visual comparison. Preserve explicit user style overrides.
    bool explicitQuickStyle = qEnvironmentVariableIsSet("QT_QUICK_CONTROLS_STYLE");
    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "-style") == 0
                || std::strncmp(argv[i], "-style=", 7) == 0)
            explicitQuickStyle = true;
    }
    QByteArray nativeTextureBackend;
    for (int i = 1; i + 1 < argc; ++i) {
        if (QByteArray(argv[i]) == "--native-texture-probe") {
            nativeTextureBackend = argv[i + 1];
            if (!configureNativeTextureProbe(nativeTextureBackend))
                return 77;
            break;
        }
    }
#endif

    // QApplication (not QGuiApplication): the selftest constructs a
    // QQuickWidget, which is a real QWidget and needs one. Qt 4 has no
    // QGuiApplication at all, so this is also the only spelling that works
    // across all three versions.
    QApplication app(argc, argv);
#if defined(QT_WIN95_SUPPORT)
    std::fputs("QML startup: QApplication created\n", stdout);
    std::fflush(stdout);
#endif

#if !SMOKE_QT5
    // Qt 4's QML loader only resolves a qmldir plugin entry to a physical DLL;
    // unlike later Qt it does not consult the static plugin registry there.
    // Register the four linked-in labs modules directly before any engine is
    // created, keeping the deployed gallery a single executable.
    registerQt4QmlPlugins();
#if defined(QT_WIN95_SUPPORT)
    std::fputs("QML startup: static plugins registered\n", stdout);
    std::fflush(stdout);
#endif
#endif

#if QT_VERSION_MAJOR >= 6
    if (app.arguments().contains(QStringLiteral("--quick3d-extension-probe"))) {
#ifdef SMOKE_HAVE_QUICK3D
        return runQuick3DExtensionProbe();
#else
        return 77; // Optional module unavailable in this SDK.
#endif
    }
    if (!nativeTextureBackend.isEmpty())
        return runNativeTextureProbe(nativeTextureBackend);
#endif

    if (app.arguments().contains("--selftest"))
        return runSelfTest();

#if SMOKE_QT5
#if QT_VERSION_MAJOR >= 6
    if (!explicitQuickStyle)
        QQuickStyle::setStyle(QStringLiteral("Basic"));
#endif
    QQmlApplicationEngine engine;
    engine.rootContext()->setContextProperty(QStringLiteral("appShaderSuffix"),
        QT_VERSION_MAJOR >= 6 ? QStringLiteral(".qsb") : QString());
    engine.rootContext()->setContextProperty(QStringLiteral("appLegacyWindowsXp"), isWindowsXpFamily());
    engine.rootContext()->setContextProperty(QStringLiteral("appUnreliableNativeQmlPopups"),
                                             hasUnreliableNativeQmlPopups());
    engine.load(QUrl(QStringLiteral("qrc:/qml/main.qml")));
    if (engine.rootObjects().isEmpty())
        return 1;
    if (app.arguments().contains(QStringLiteral("--gallery-selftest")))
        return runGallerySelftest(app, engine);
#if defined(Q_OS_IOS)
    if (qgetenv("LONGREACH_GALLERY_LIFECYCLE") == "1") {
        if (auto *window = qobject_cast<QQuickWindow *>(engine.rootObjects().first()))
            new GalleryLifecycle(window);
    }
#endif
#else
    // QDeclarativeView is a QGraphicsView that owns the engine, so there is no
    // separate root-object check: a QML error leaves the view without a root
    // and status() says so.
    QDeclarativeView view;
    configureQt4QmlView(view);
    view.setSource(QUrl(QLatin1String("qrc:/qml_qt4/qml_qt4/main.qml")));
    if (view.status() == QDeclarativeView::Error)
        return 1;
    view.setWindowTitle(QLatin1String("Qt Quick 1 gallery - " QT_VERSION_STR));
    // The same gallery also runs in narrow mobile/desktop windows.
    view.setMinimumSize(240, 320);
    view.resize(960, 680);
    view.show();
#endif
    return app.exec();
}
