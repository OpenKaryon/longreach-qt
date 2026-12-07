<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Qt6 Android speech callback contracts

The three upstream sources are from the pinned Qt 6.8.5 archive. Their bytes
after the fixture SPDX line are verified before applying the actual repository
patches 08 and 12 through 17. Upstream copyright and license notices are retained.

The Java fixture executes the patched adapter using recording Android API
substitutes. `javap` checks all eight native descriptors against the patched
C++ declarations. With `--qmake qmake6`, the native fixture compiles the actual
registry, callback dispatch, constructor/destructor, generation and speech state
method bodies against real Qt6 Core. JNI, the speech base and audio format are
explicit substitutes. Canceled callbacks already queued before stop, pause or
replacement are exercised on the Qt owner thread, including worker callbacks
and queued receiver destruction. Oversized speech and synthesis must return
one Input error before any provider call, including the API21 case where a
provider invokes onError before returning ERROR. Exact-limit input is rejected too: the API21 service rejects lengths greater
than or equal to its limit. Limit-minus-one input reaches the provider.

Initialization has its own exactly-once callback, independent of utterance
generations. Native cases cover say/synthesize/stop/pause before inline-queued
and asynchronous initialization, failure, duplicate init and use after success.
Early utterances report Initialization without reaching the provider; stop and
pause cannot fake Ready before init or after failed init.

This functional regression does not qualify an Android SDK/ABI, real speech
provider, audio output, synthesis PCM or physical device. Those require the
separate Android runs.


A registry-access tracking wrapper preserves real `Q_GLOBAL_STATIC` lazy
construction and destruction, then fails on any dereference after destruction.
An atexit callback registered before first construction injects late JNI events
after the actual registry destructor. The guarded production path returns
without accessing the registry. Removing only the guard rejects the negative
control. A release build without tracking can accidentally survive a stale
access, so absence of a crash alone is not the regression criterion.
