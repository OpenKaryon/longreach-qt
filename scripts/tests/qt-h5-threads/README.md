# H5 locale and thread lifetime probe

Run against the experimental Linux-hosted SDK for Qt 5 XP x86, Qt 5 XP x64
or Qt 6 Windows 7 x64. This is a separate console probe for the pinned H5
kits. The ordinary example manifest stays unchanged.

From the Longreach Qt checkout, set `IMAGE` to an H5 image built from
`Dockerfile-h5` (target `sdk` or `examples`).

```sh
out=$(mktemp -d)
docker run --rm --network=none \
    -v "$PWD/scripts/tests/qt-h5-threads:/probe:ro" \
    -v "$out:/out" "$IMAGE" bash /probe/check.sh
```

Run `h5-threads.exe` on the target or in Wine with a 60-second timeout.
Require exit code zero and all five PASS lines. Keep the link map with the
executable. The first failing check returns a code from the following table.

| Code | Check |
| --- | --- |
| 10–16 | Explicit CRT locale creation |
| 20–26 | Byte to UTF-16 conversion |
| 30–36 | Numeric radix and end pointer |
| 40 | Qt locale name, formatting and parsing |
| 41–45 | Initial state, private locale, calendar, isolation and detach |
| 46–49 | Worker identity, control pair, reused tasks and cleanup |
| 50–53 | Owner storage, isolation and slot release |
| 54–58 | Worker identity, saved calendar, locale restoration and final detach |

The test exercises the C locale, CP1252, CP1251, CP932 and three UTF-8
profiles. It holds two QThreads at a barrier with different private
character settings. The owner checks its own state before releasing them.
Both workers call `lr_thread_detach` after the last operation using H5.
A one-thread pool intentionally retains state between its first two tasks.
The second task verifies this control and detaches. Each of the next 64
tasks verifies clean entry and detaches on the same worker.

The repeated detach above is a stress test. A second pool exercises the
normal lifecycle across 64 tasks on one worker. Each task enters with
the inherited C locale, temporarily selects a private locale and restores
the inherited mode. All tasks must see the same calendar record. The
probe owns the last use of H5 in a QThreadStorage destructor. It checks
the worker identity, calls lr_thread_detach once and verifies both slots.
No other storage callback or C++ thread_local destructor in the probe
uses H5 after this point.

## Contract for consumers

Call lr_thread_detach once on the worker after the last H5 call, including
any Qt storage callbacks and C++ thread_local destructors that use H5.
A finished signal or a QRunnable returning does not establish that order.
Do not reset a worker's CRT state automatically between tasks. If a task
changes a private locale, restore both the previous selection and mode.
An external thread has the same obligation. The pinned CRT does not
intercept thread exit. QThreadStorage alone cannot establish the last
use in an arbitrary application.

Join all workers, finish stream use, close owned files and release borrowed
views. Outside DllMain the owner calls lr_thread_shutdown, lr_stdio_shutdown
and lr_locale_shutdown in that order. Each separately linked image owns
its own state and completes this sequence before unload.

The pinned kit exports two private slot indices. Only the C test adapter
reads them to check empty slots and final shutdown. Application code must
use the documented lifecycle calls. Shutdown occurs after joining the
workers, draining the pool and destroying QCoreApplication. The test
checks observable slot state and preservation of the Windows last-error
value. It does not measure total heap usage or establish automatic cleanup
of arbitrary Qt workers, callbacks or plugins.
