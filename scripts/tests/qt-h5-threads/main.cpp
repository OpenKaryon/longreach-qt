// SPDX-License-Identifier: GPL-3.0-or-later
#include <QtCore/QCoreApplication>
#include <QtCore/QLocale>
#include <QtCore/QSemaphore>
#include <QtCore/QThread>
#include <QtCore/QThreadPool>
#include <QtCore/QThreadStorage>
#include <cstdio>

extern "C" {
int h5_explicit_locales();
int h5_inherited();
void *h5_owner_record();
int h5_enter(int index, void *owner);
int h5_live(int index);
int h5_enter_task(int index, void *owner, void **saved);
int h5_restore_inherited();
int h5_leave();
void h5_owner_done();
int h5_released();
}

static bool qtLocales()
{
    for (const char *name : {"en_US", "ru_RU", "ja_JP"}) {
        const QLocale locale(QString::fromLatin1(name));
        const auto text = locale.toString(1.5, 'f', 1);
        bool ok = false;
        if (locale.name() != QString::fromLatin1(name)
            || text != (locale.language() == QLocale::Russian ? QStringLiteral("1,5") : QStringLiteral("1.5"))
            || locale.toDouble(text, &ok) != 1.5 || !ok)
            return false;
    }
    return true;
}

class Worker final : public QThread {
public:
    Worker(int i, void *record, QSemaphore &ready, QSemaphore &resume)
        : index(i), owner(record), entered(ready), proceed(resume) {}
    int result = -1;
    void run() override
    {
        result = h5_enter(index, owner);
        entered.release();
        proceed.acquire();
        if (!result && (!h5_live(index) || !qtLocales()))
            result = 44;
        if (!h5_leave() && !result)
            result = 45;
    }
private:
    int index;
    void *owner;
    QSemaphore &entered, &proceed;
};

struct PoolState {
    void *owner;
    Qt::HANDLE id = nullptr;
    int result = 0;
};

class Task final : public QRunnable {
public:
    Task(PoolState &s, int i) : state(s), turn(i) {}
    void run() override
    {
        const auto tid = QThread::currentThreadId();
        if (!turn)
            state.id = tid;
        if (!state.result && tid != state.id)
            state.result = 46;
        // Two successive tasks demonstrate that returning from run() alone
        // does not reset a live worker. Then detach before every reuse.
        if (turn == 1) {
            if (!state.result && !h5_live(2))
                state.result = 47;
        } else if (!state.result) {
            const int index = 2 + turn % 2;
            state.result = h5_enter(index, state.owner);
            if (!state.result && !h5_live(index))
                state.result = 48;
        }
        if (turn && !h5_leave() && !state.result)
            state.result = 49;
    }
private:
    PoolState &state;
    int turn;
};

// This probe controls every use of H5 on this worker. In particular no
// C++ thread_local destructor or other storage callback uses it afterwards.
struct PoolExit {
    PoolState &state;
    void *calendar = nullptr;
    int &count;
    ~PoolExit()
    {
        ++count;
        if (state.id != QThread::currentThreadId() || !calendar
            || h5_owner_record() != calendar) {
            state.result = 54;
        }
        if (!h5_leave() && !state.result)
            state.result = 55;
    }
};

static int checkWorkerExit(void *owner)
{
    PoolState state{owner};
    int count = 0;
    QThreadStorage<PoolExit *> storage;
    QThreadPool pool;
    pool.setMaxThreadCount(1);
    pool.setExpiryTimeout(-1);
    for (int i = 0; i < 64; ++i) {
        pool.start([&, i] {
            if (state.result)
                return;
            if (!i) {
                state.id = QThread::currentThreadId();
                storage.setLocalData(new PoolExit{state, nullptr, count});
            }
            if (state.id != QThread::currentThreadId() || !storage.hasLocalData()) {
                state.result = 56;
                return;
            }
            const int index = 2 + i % 2;
            state.result = h5_enter_task(index, owner, &storage.localData()->calendar);
            if (!state.result && (!h5_live(index) || !h5_restore_inherited()))
                state.result = 57;
        });
    }
    pool.waitForDone();
    if (state.result)
        return state.result;
    return count == 1 && h5_owner_record() == owner ? 0 : 58;
}

static int check()
{
    if (int result = h5_explicit_locales())
        return result;
    if (!qtLocales())
        return 40;
    std::puts("PASS explicit CRT locales=7 Qt locales=3");
    void *owner = h5_owner_record();
    if (!owner)
        return 50;
    QSemaphore ready, resume;
    Worker a(2, owner, ready, resume), b(3, owner, ready, resume);
    a.start();
    b.start();
    ready.acquire(2);
    const bool isolated = h5_inherited() && h5_owner_record() == owner;
    resume.release(2);
    a.wait();
    b.wait();
    if (a.result || b.result)
        return a.result ? a.result : b.result;
    if (!isolated)
        return 51;
    std::puts("PASS concurrent QThreads=2 private CTYPE and UTC storage, owner unchanged");
    PoolState state{owner};
    QThreadPool pool;
    pool.setMaxThreadCount(1);
    pool.setExpiryTimeout(-1);
    for (int i = 0; i != 66; ++i)
        pool.start(new Task(state, i));
    pool.waitForDone();
    if (state.result)
        return state.result;
    if (h5_owner_record() != owner)
        return 52;
    std::puts("PASS pool retained state across the control pair, 64 clean reuses with explicit detach");
    if (int result = checkWorkerExit(owner))
        return result;
    std::puts("PASS 64 locale restores, one calendar record, one worker exit detach");
    return 0;
}

int main(int argc, char **argv)
{
    int result;
    {
        QCoreApplication app(argc, argv);
        result = check();
    }
    h5_owner_done();
    if (!result && !h5_released())
        result = 53;
    if (result)
        std::printf("FAIL H5 locale/thread check %d\n", result);
    else
        std::puts("PASS owner shutdown released both TLS slots");
    return result;
}
