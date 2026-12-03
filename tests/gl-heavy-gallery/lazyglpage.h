// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
#ifndef SMOKE_LAZY_GL_PAGE_H
#define SMOKE_LAZY_GL_PAGE_H
#include <QShowEvent>
#include <QTimer>
#include <QVBoxLayout>
#include <QWidget>
#include <functional>
#include <utility>

// Build native rendering windows only when their page is first visible and
// the real QWidget top level exists. Building orphan native windows before
// attaching the gallery can expose them over unrelated tabs on UIKit.
class LazyGlPage : public QWidget
{
public:
    LazyGlPage(const QString &name, QWidget *parent,
               std::function<QWidget *(QWidget *)> factory)
        : QWidget(parent), m_factory(std::move(factory)) {
        setObjectName(name);
        auto *box = new QVBoxLayout(this);
        box->setContentsMargins(0, 0, 0, 0);
    }
protected:
    void showEvent(QShowEvent *event) override {
        QWidget::showEvent(event);
        if (m_built || m_pending) return;
        m_pending = true;
        QTimer::singleShot(0, this, [this]() {
            m_pending = false;
            if (!isVisible() || m_built) return;
            qInfo("GL page: building %s in native parent %p", qPrintable(objectName()),
                  static_cast<void *>(window()->windowHandle()));
            QWidget *content = m_factory(this);
            layout()->addWidget(content);
            m_built = true;
            m_factory = {};
        });
    }
private:
    std::function<QWidget *(QWidget *)> m_factory;
    bool m_built = false;
    bool m_pending = false;
};
#endif
