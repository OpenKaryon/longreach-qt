// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
#ifndef SMOKE_RESPONSIVE_H
#define SMOKE_RESPONSIVE_H

#include <QBoxLayout>
#include <QFormLayout>
#include <QIcon>
#include <QScrollArea>
#include <QResizeEvent>
#include <QTabWidget>
#include <QVariant>

// The same gallery pages serve desktop and phone windows. Reflow horizontal
// groups when space is tight; keep scroll bars for intrinsically wide demos.
inline void smokeReflowLayout(QLayout *layout, bool narrow)
{
    if (!layout) return;
    QBoxLayout *box = qobject_cast<QBoxLayout *>(layout);
    if (box) {
        const char *key = "smokeOriginalBoxDirection";
        if (!box->property(key).isValid()) box->setProperty(key, int(box->direction()));
        const QBoxLayout::Direction original = QBoxLayout::Direction(box->property(key).toInt());
        if (original == QBoxLayout::LeftToRight || original == QBoxLayout::RightToLeft)
            box->setDirection(narrow ? QBoxLayout::TopToBottom : original);
    }
    QFormLayout *form = qobject_cast<QFormLayout *>(layout);
    if (form) {
        const char *key = "smokeOriginalRowWrapPolicy";
        if (!form->property(key).isValid()) form->setProperty(key, int(form->rowWrapPolicy()));
        form->setRowWrapPolicy(narrow ? QFormLayout::WrapLongRows
            : QFormLayout::RowWrapPolicy(form->property(key).toInt()));
    }
    for (int i = 0; i < layout->count(); ++i) {
        QLayoutItem *item = layout->itemAt(i);
        smokeReflowLayout(item->layout(), narrow);
        if (item->widget()) smokeReflowLayout(item->widget()->layout(), narrow);
    }
}

class SmokeScrollArea : public QScrollArea
{
public:
    explicit SmokeScrollArea(QWidget *content)
    {
        setFrameShape(QFrame::NoFrame);
        setWidget(content);
        setWidgetResizable(true);
    }
    QSize minimumSizeHint() const { return QSize(80, 80); }
protected:
    void resizeEvent(QResizeEvent *event)
    {
        smokeReflowLayout(widget() ? widget()->layout() : 0, event->size().width() < 480);
        QScrollArea::resizeEvent(event);
    }
};

inline QWidget *smokeScrollPage(QWidget *page)
{
    return new SmokeScrollArea(page);
}

inline void smokeScrollTabs(QTabWidget *tabs)
{
    const int selected = tabs->currentIndex();
    tabs->setUsesScrollButtons(true);
    for (int i = 0; i < tabs->count(); ++i) {
        QWidget *page = tabs->widget(i);
        const QString label = tabs->tabText(i);
        const QIcon icon = tabs->tabIcon(i);
        tabs->removeTab(i);
        tabs->insertTab(i, smokeScrollPage(page), icon, label);
    }
    tabs->setCurrentIndex(selected);
}
#endif
