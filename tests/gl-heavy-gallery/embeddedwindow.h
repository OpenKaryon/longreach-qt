// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
#ifndef SMOKE_EMBEDDED_WINDOW_H
#define SMOKE_EMBEDDED_WINDOW_H
#include <QEvent>
#include <QObject>
#include <QWindow>

// A window embedded in a QWidget uses the container's rectangle. UIKit can
// retain the initial top-level maximized state after reparenting, in which
// case it ignores that rectangle and covers the gallery navigation.
class EmbeddedWindowGeometry : public QObject
{
public:
    explicit EmbeddedWindowGeometry(QWindow *window) : QObject(window), m_window(window) {
        window->installEventFilter(this);
    }
protected:
    bool eventFilter(QObject *object, QEvent *event) override {
        if (event->type() == QEvent::Show || event->type() == QEvent::Expose
                || event->type() == QEvent::WindowStateChange) {
            if (m_window->parent() && m_window->windowState() != Qt::WindowNoState) {
                qInfo("embedded GL: %s state=%d -> normal, parent=%s",
                      qPrintable(m_window->objectName()), int(m_window->windowState()),
                      qPrintable(m_window->parent()->objectName()));
                m_window->setWindowState(Qt::WindowNoState);
            }
        }
        return QObject::eventFilter(object, event);
    }
private:
    QWindow *m_window;
};
#endif
