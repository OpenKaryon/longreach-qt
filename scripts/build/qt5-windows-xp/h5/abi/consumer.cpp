// SPDX-License-Identifier: GPL-3.0-or-later
#include <QtCore/QCoreApplication>
#include <QtCore/QFileInfo>
#include <QtCore/QString>
#include <ios>
#include <locale>
#include <mutex>
#include <string>
#ifdef H5_OPENSSL
# include <openssl/ssl.h>
#endif
#include "contract.h"

#ifdef H5_MINGW13
#if !defined(QT_STATIC) || QT_VERSION != QT_VERSION_CHECK(6, 8, 5)
# error Expected static Qt 6.8.5
#endif
#if _LIBCPP_VERSION != 210108 || _LIBCPP_ABI_VERSION != 1 || !_LIBCPP_HAS_THREAD_API_WIN32
# error Expected LLVM 21.1.8 libc++ ABI v1 with Windows threads
#endif
#else
#if !defined(QT_STATIC) || QT_VERSION != QT_VERSION_CHECK(5, 15, 19)
# error Expected static Qt 5.15.19
#endif
#if _LIBCPP_VERSION != 210108 || _LIBCPP_ABI_VERSION != 1 || !_LIBCPP_HAS_THREAD_API_PTHREAD
# error Expected LLVM 21.1.8 libc++ ABI v1 with pthreads
#endif
#endif
static_assert(sizeof(qint64) == sizeof(off_t), "Qt file size");
static_assert(sizeof(std::streamoff) == 8, "libc++ file size");
extern "C" int h5_check_file(const char *, long long);
extern "C" void h5_owner_done(void);

static int check(int argc, char **argv)
{
    QCoreApplication app(argc, argv);
    if (argc != 2) return 1;
    const std::string path(argv[1]);
    for (unsigned char c : path) if (c >= 128) return 2;
    const QFileInfo file(QString::fromLatin1(path.data(), int(path.size())));
    if (!file.isFile()) return 3;
    int result = 4;
    std::once_flag once;
    std::call_once(once, [&]{ result = h5_check_file(path.c_str(), file.size()); });
    return result;
}

int main(int argc, char **argv)
{
    const int result = check(argc, argv);
    h5_owner_done();
    return result;
}
