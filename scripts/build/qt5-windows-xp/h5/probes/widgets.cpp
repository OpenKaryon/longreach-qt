// SPDX-License-Identifier: GPL-3.0-or-later
#include <QtWidgets/QApplication>
#include <QtWidgets/QLabel>
#include <QtCore/QTimer>
#include <QtGui/QPixmap>
#include <longreach/h5.h>
extern "C" void h5_owner_done(void);

static int run(int argc, char **argv)
{
    QApplication app(argc, argv);
    QLabel label(QStringLiteral("Qt %1 / H5").arg(qVersion()));
    label.resize(280, 100);
    label.setAlignment(Qt::AlignCenter);
    label.show();
    QTimer::singleShot(400, &label, [&label] {
        const QImage img = label.grab().toImage();
        if (img.isNull() || !label.isVisible()) return QCoreApplication::exit(2);
        const QRgb first = img.pixel(0, 0);
        for (int y = 0; y < img.height(); ++y)
            for (int x = 0; x < img.width(); ++x)
                if (img.pixel(x, y) != first) return QCoreApplication::exit(0);
        QCoreApplication::exit(3);
    });
    return app.exec();
}
int main(int argc, char **argv)
{
    int result = run(argc, argv);
    h5_owner_done();
    return result;
}
