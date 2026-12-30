// SPDX-License-Identifier: GPL-3.0-or-later
#include <QtCore/QCoreApplication>
#include <QtCore/QTimer>
#include <QtCore/QFileInfo>
#include <thread>
#include <ctime>
#include <sys/stat.h>
#include <longreach/calendar.h>
#include <longreach/files.h>
#include <longreach/h5.h>
extern "C" void h5_owner_done(void);
static_assert(sizeof(time_t) == sizeof(void *) && sizeof(off_t) == 8
              && sizeof(struct stat) == (sizeof(void *) == 4 ? 48 : 56), "Windows file ABI");
static int run(int argc, char **argv) {
    QCoreApplication app(argc, argv);
    bool ok = false;
    std::thread worker([&ok] {
        {
            auto t = lr_filetime_to_unix(0xd53e8000u,0x019db1deu);
            ok = QStringLiteral("Qt%1").arg(t + QT_VERSION_MAJOR).toUtf8() == QByteArray("Qt") + QByteArray::number(QT_VERSION_MAJOR);
        }
        lr_thread_detach();
    });
    worker.join();
    if (!ok) return 4;
    QTimer::singleShot(0, &app, [] {
        const auto path = QCoreApplication::applicationFilePath();
        lr_stat64 st = {};
        bool valid = !lr_u8stat64(path.toUtf8().constData(), &st)
                     && st.st_size > 0 && QFileInfo(path).size() == st.st_size;
        QCoreApplication::exit(valid ? 0 : 5);
    });
    return app.exec();
}
int main(int argc, char **argv) {
    const int result = run(argc, argv);
    h5_owner_done();
    return result;
}
