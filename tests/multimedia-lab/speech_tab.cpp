// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon

#include "speech_tab.h"

#include "../common/smokecheck.h"

#include <QComboBox>
#include <QEventLoop>
#include <QSignalBlocker>
#include <QTimer>
#include <QVariant>
#include <QFormLayout>
#include <QHBoxLayout>
#include <QLabel>
#include <QPushButton>
#include <QSlider>
#include <QStringList>
#include <QTextEdit>
#include <QTextToSpeech>
#include <QVBoxLayout>
#include <QVoice>

#if QT_VERSION_MAJOR < 6
Q_DECLARE_METATYPE(QVoice)
#endif

namespace {

QString stateName(QTextToSpeech::State state)
{
    switch (state) {
    case QTextToSpeech::Ready: return QStringLiteral("Ready");
    case QTextToSpeech::Speaking: return QStringLiteral("Speaking");
    case QTextToSpeech::Paused: return QStringLiteral("Paused");
#if QT_VERSION_MAJOR < 6
    case QTextToSpeech::BackendError: return QStringLiteral("Backend error");
#else
    case QTextToSpeech::Error: return QStringLiteral("Error");
    case QTextToSpeech::Synthesizing: return QStringLiteral("Synthesizing");
#endif
    }
    return QStringLiteral("Unknown");
}

bool backendFailed(const QTextToSpeech &speech)
{
#if QT_VERSION_MAJOR < 6
    return speech.state() == QTextToSpeech::BackendError;
#else
    return speech.state() == QTextToSpeech::Error;
#endif
}

} // namespace

QWidget *makeSpeechTab()
{
    QWidget *page = new QWidget;
    QVBoxLayout *layout = new QVBoxLayout(page);
    QTextToSpeech *speech = new QTextToSpeech(page);

    QLabel *backend = new QLabel;
    backend->setWordWrap(true);
    const QStringList engines = QTextToSpeech::availableEngines();
    backend->setText(engines.isEmpty()
        ? QStringLiteral("No text-to-speech backend is available in this static SDK.")
        : QStringLiteral("Engines: %1").arg(engines.join(QStringLiteral(", "))));
    layout->addWidget(backend);

    QComboBox *voices = new QComboBox;
    QTextEdit *text = new QTextEdit;
    text->setPlainText(QStringLiteral(
        "Qt can read this text using the operating system's installed voice."));
    text->setMinimumHeight(120);

    QSlider *rate = new QSlider(Qt::Horizontal);
    QSlider *pitch = new QSlider(Qt::Horizontal);
    QSlider *volume = new QSlider(Qt::Horizontal);
    rate->setRange(-100, 100);
    pitch->setRange(-100, 100);
    volume->setRange(0, 100);
    rate->setValue(qRound(speech->rate() * 100.0));
    pitch->setValue(qRound(speech->pitch() * 100.0));
    volume->setValue(qRound(speech->volume() * 100.0));

    QFormLayout *form = new QFormLayout;
    form->addRow(QStringLiteral("Voice"), voices);
    form->addRow(QStringLiteral("Rate"), rate);
    form->addRow(QStringLiteral("Pitch"), pitch);
    form->addRow(QStringLiteral("Volume"), volume);
    layout->addLayout(form);
    layout->addWidget(text, 1);

    QPushButton *speak = new QPushButton(QStringLiteral("Speak"));
    QPushButton *stop = new QPushButton(QStringLiteral("Stop"));
    QLabel *status = new QLabel(stateName(speech->state()));
    QHBoxLayout *buttons = new QHBoxLayout;
    buttons->addWidget(speak);
    buttons->addWidget(stop);
    buttons->addWidget(status, 1);
    layout->addLayout(buttons);

    const auto refreshVoices = [speech, voices, speak, stop] {
        const QSignalBlocker blocker(voices);
        voices->clear();
        const auto available = speech->availableVoices();
        const QString current = speech->voice().name();
        for (const QVoice &voice : available) {
#if QT_VERSION_MAJOR < 6
            const QString label = QStringLiteral("%1 — %2, %3")
                    .arg(voice.name(), QVoice::genderName(voice.gender()), QVoice::ageName(voice.age()));
#else
            const QString label = QStringLiteral("%1 — %2")
                    .arg(voice.name(), voice.locale().nativeLanguageName());
#endif
            voices->addItem(label, QVariant::fromValue(voice));
            if (voice.name() == current)
                voices->setCurrentIndex(voices->count() - 1);
        }
        if (available.isEmpty())
            voices->addItem(QStringLiteral("No voices reported"));
        speak->setEnabled(!available.isEmpty() && !backendFailed(*speech));
        stop->setEnabled(speak->isEnabled());
    };
    refreshVoices();
    QObject::connect(voices, QOverload<int>::of(&QComboBox::currentIndexChanged),
                     page, [speech, voices](int index) {
        const QVariant voice = voices->itemData(index);
        if (voice.canConvert<QVoice>())
            speech->setVoice(voice.value<QVoice>());
    });
    QObject::connect(rate, &QSlider::valueChanged, page,
                     [speech](int value) { speech->setRate(value / 100.0); });
    QObject::connect(pitch, &QSlider::valueChanged, page,
                     [speech](int value) { speech->setPitch(value / 100.0); });
    QObject::connect(volume, &QSlider::valueChanged, page,
                     [speech](int value) { speech->setVolume(value / 100.0); });
    QObject::connect(speak, &QPushButton::clicked, page,
                     [speech, text] { speech->say(text->toPlainText()); });
    QObject::connect(stop, &QPushButton::clicked, page,
                     [speech] { speech->stop(); });
    QObject::connect(speech, &QTextToSpeech::stateChanged, page,
                     [status, speech, refreshVoices](QTextToSpeech::State state) {
        status->setText(stateName(state));
        if (state == QTextToSpeech::Ready || backendFailed(*speech))
            refreshVoices();
    });

    return page;
}

void addSpeechChecks(SmokeReporter &r)
{
    r.check("speech/platform-backend-and-voices", [&r](QString &detail) {
        const QStringList engines = QTextToSpeech::availableEngines();
        QTextToSpeech speech;
        if (!engines.isEmpty() && backendFailed(speech)) {
            // Android binds its speech service asynchronously. Give it a
            // bounded opportunity to report readiness before inspecting voices.
            QEventLoop loop;
            QObject::connect(&speech, &QTextToSpeech::stateChanged, &loop, &QEventLoop::quit);
            QTimer::singleShot(3000, &loop, &QEventLoop::quit);
            loop.exec();
        }
        const auto voices = speech.availableVoices();
        detail = QStringLiteral("engines=%1 voices=%2 state=%3")
                .arg(engines.join(QStringLiteral(",")))
                .arg(voices.size()).arg(stateName(speech.state()));
        if (engines.isEmpty() || backendFailed(speech)) {
            r.skip(detail, QStringLiteral("no usable platform speech backend"));
            return false;
        }
        return !voices.isEmpty();
    });
}

#if defined(Q_OS_ANDROID) && QT_VERSION_MAJOR >= 5
#include <QElapsedTimer>
#include <QThread>
#include <QPointer>
#include <atomic>
#include <memory>
#if QT_VERSION_MAJOR >= 6
#include <QJniObject>
#endif

namespace {

// Keep these real-service diagnostics separate from the default smoke suite.
// Requested zero volume can be ignored by legacy providers. States observe
// enqueue/provider callbacks, not audio output. Qt5 resume restarts the saved
// utterance; sample-position resume is not claimed.
class AndroidSpeechAttempt
{
public:
    explicit AndroidSpeechAttempt(SmokeReporter &reporter)
        : speech(QStringLiteral("android")), reporter(reporter)
    {
        connection = QObject::connect(&speech, &QTextToSpeech::stateChanged,
            &speech, [this](QTextToSpeech::State state) {
                if (QThread::currentThread() != speech.thread()) {
                    wrongThread.store(true);
                    return;
                }
                states << state;
                this->reporter.observe(phase, QStringLiteral("state=%1").arg(stateName(state)));
            }, Qt::DirectConnection);
        speech.setVolume(0.0);
    }

    ~AndroidSpeechAttempt() { QObject::disconnect(connection); }

    template <typename Predicate>
    bool wait(Predicate predicate, int milliseconds)
    {
        QElapsedTimer timer;
        timer.start();
        while (!predicate() && !wrongThread.load() && timer.elapsed() < milliseconds) {
            QCoreApplication::processEvents(QEventLoop::AllEvents, 20);
            QThread::msleep(5);
        }
        return !wrongThread.load() && predicate();
    }

    bool ready()
    {
        QElapsedTimer timer;
        timer.start();
        const bool initialized = wait([this] { return speech.state() == QTextToSpeech::Ready
                                  && !speech.availableVoices().isEmpty(); }, 10000);
        reporter.observe(phase, QStringLiteral("ready=%1 elapsed_ms=%2 state=%3 voices=%4 callback_thread_ok=%5")
            .arg(initialized).arg(timer.elapsed()).arg(stateName(speech.state()))
            .arg(speech.availableVoices().size()).arg(!wrongThread.load()));
        return initialized;
    }

#if QT_VERSION_MAJOR >= 6
    bool inputErrorAndRecover()
    {
        const QString previousPhase = phase;
        phase = QStringLiteral("speech/input-error-and-recover");
        const int limit = QJniObject::callStaticMethod<jint>("android/speech/tts/TextToSpeech",
                                                           "getMaxSpeechInputLength", "()I");
        if (limit < 1 || limit > 65536) {
            phase = previousPhase;
            return false;
        }
        reporter.observe(phase, QStringLiteral("input_boundary_contract=2 input_limit=%1").arg(limit));
        // Android rejects input at or above this limit before synthesis.
        // Check the exact boundary too: limit+1 alone misses a > versus >= bug.
        // Each attempt starts after an independent adapter reset on this engine.
        for (int extra = 0; extra != 2; ++extra) {
            const QString boundary = extra == 0 ? QStringLiteral("at-limit") : QStringLiteral("above-limit");
            int errors = 0;
            QTextToSpeech::ErrorReason reason = QTextToSpeech::ErrorReason::NoError;
            const auto errorConnection = QObject::connect(&speech, &QTextToSpeech::errorOccurred,
                &speech, [&](QTextToSpeech::ErrorReason value, const QString &) {
                    if (QThread::currentThread() != speech.thread()) {
                        wrongThread.store(true);
                        return;
                    }
                    reason = value;
                    ++errors;
                }, Qt::DirectConnection);
            speech.say(QString(limit + extra, QLatin1Char('x')));
            const bool signaled = wait([&] { return errors > 0; }, 10000);
            QObject::disconnect(errorConnection);
            const bool inputError = signaled && errors == 1
                && speech.state() == QTextToSpeech::Error
                && reason == QTextToSpeech::ErrorReason::Input
                && speech.errorReason() == reason && !speech.errorString().isEmpty();
            reporter.observe(phase, QStringLiteral("boundary=%1 input_limit=%2 input_length=%3 state=%4 reason=%5 errors=%6 callback_thread_ok=%7")
                .arg(boundary).arg(limit).arg(limit + extra).arg(stateName(speech.state()))
                .arg(speech.errorReason() == QTextToSpeech::ErrorReason::Input
                     ? QStringLiteral("Input") : QString::number(int(speech.errorReason())))
                .arg(errors).arg(!wrongThread.load()));
            if (!inputError) {
                phase = previousPhase;
                return false;
            }
            speech.stop();
            const bool reset = ready()
                && speech.errorReason() == QTextToSpeech::ErrorReason::NoError
                && speech.errorString().isEmpty();
            reporter.observe(phase, QStringLiteral("boundary=%1 reset=%2 state=%3 reason=%4 error_string_empty=%5 callback_thread_ok=%6")
                .arg(boundary).arg(reset).arg(stateName(speech.state()))
                .arg(speech.errorReason() == QTextToSpeech::ErrorReason::NoError
                     ? QStringLiteral("NoError") : QString::number(int(speech.errorReason())))
                .arg(speech.errorString().isEmpty()).arg(!wrongThread.load()));
            if (!reset) {
                phase = previousPhase;
                return false;
            }
        }
        // Ready after stop is an adapter reset. Require a subsequent provider
        // completion on this same engine before calling the input error recovered.
        phase = QStringLiteral("speech/input-recovery-completion");
        const bool recovered = complete(QStringLiteral("Recovery."));
        reporter.observe(phase, QStringLiteral("provider_completion=%1 state=%2 reason=%3 callback_thread_ok=%4")
            .arg(recovered).arg(stateName(speech.state()))
            .arg(speech.errorReason() == QTextToSpeech::ErrorReason::NoError
                 ? QStringLiteral("NoError") : QString::number(int(speech.errorReason())))
            .arg(!wrongThread.load()));
        phase = previousPhase;
        return recovered;
    }
#endif

    void begin(const QString &name)
    {
        phase = name;
        states.clear();
        reporter.observe(phase, QStringLiteral("initial=%1").arg(stateName(speech.state())));
    }

    bool complete(const QString &text)
    {
        states.clear();
        speech.say(text);
        return wait([this] {
            return backendFailed(speech) || (speech.state() == QTextToSpeech::Ready
                && states.indexOf(QTextToSpeech::Speaking) >= 0
                && states.lastIndexOf(QTextToSpeech::Ready) > states.indexOf(QTextToSpeech::Speaking));
        }, 15000) && !backendFailed(speech);
    }

    bool startLong()
    {
        states.clear();
        speech.say(QStringLiteral("Longreach speech lifecycle observation. ").repeated(12));
        return wait([this] { return speech.state() == QTextToSpeech::Speaking
                                  || backendFailed(speech); }, 10000)
            && speech.state() == QTextToSpeech::Speaking;
    }

    bool stable(QTextToSpeech::State expected, int milliseconds)
    {
        QElapsedTimer timer;
        timer.start();
        bool changed = speech.state() != expected;
        while (!changed && !wrongThread.load() && timer.elapsed() < milliseconds) {
            QCoreApplication::processEvents(QEventLoop::AllEvents, 20);
            changed = speech.state() != expected;
            QThread::msleep(5);
        }
        reporter.observe(phase, QStringLiteral("observation_ms=%1 final=%2 callback_thread_ok=%3")
            .arg(timer.elapsed()).arg(stateName(speech.state())).arg(!wrongThread.load()));
        return !changed && !wrongThread.load();
    }

    QTextToSpeech speech;
    SmokeReporter &reporter;
    QString phase = QStringLiteral("speech/initialize");
    QList<QTextToSpeech::State> states;
    std::atomic<bool> wrongThread{false};
    QMetaObject::Connection connection;
};

} // namespace

#if QT_VERSION_MAJOR == 5
int runAndroidSpeechOwnerChecks()
{
    SmokeReporter r(QStringLiteral("tts-owners"));
    r.setTrace(true);
    r.observe(QStringLiteral("owners/contract"), QStringLiteral(
        "version=1 engines=2 live_requests=3 post_destroy_requests=1"));
    r.observe(QStringLiteral("owners/scope"), QStringLiteral(
        "real Android engines; requested volume=0 may be ignored; API10 Speaking=accepted enqueue; "
        "Ready after Speaking requires completion; no audible output or arbitrarily late callback proof"));
    AndroidSpeechAttempt first(r);
    std::unique_ptr<AndroidSpeechAttempt> second;
    r.check(QStringLiteral("owners/ready"), [&](QString &detail) {
        first.begin(QStringLiteral("owners/initialize-first"));
        if (!first.ready()) return false;
        // Register the second legacy callback only after the first initialized.
        second.reset(new AndroidSpeechAttempt(r));
        second->begin(QStringLiteral("owners/initialize-second"));
        const bool ok = second->ready() && !first.wrongThread.load()
            && !second->wrongThread.load() && first.speech.state() == QTextToSpeech::Ready;
        detail = QStringLiteral("first_ready=%1 second_ready=%2 first_voices=%3 second_voices=%4 callback_thread_ok=%5")
            .arg(first.speech.state() == QTextToSpeech::Ready)
            .arg(second->speech.state() == QTextToSpeech::Ready)
            .arg(first.speech.availableVoices().size()).arg(second->speech.availableVoices().size())
            .arg(!first.wrongThread.load() && !second->wrongThread.load());
        r.observe(QStringLiteral("owners/ready"), detail);
        return ok;
    });
    if (r.failed()) return r.summary();
    const auto events = [](const AndroidSpeechAttempt &attempt) {
        QStringList names;
        for (QTextToSpeech::State state : attempt.states) names << stateName(state);
        return names.isEmpty() ? QStringLiteral("none") : names.join(QStringLiteral(","));
    };
    const auto complete = [&](const char *name, AndroidSpeechAttempt &active,
                              const char *owner, AndroidSpeechAttempt *idle, const char *other) {
        const QString phase = QString::fromLatin1(name);
        r.check(phase, [&](QString &detail) {
            active.begin(phase + QStringLiteral("/active"));
            if (idle) idle->begin(phase + QStringLiteral("/idle"));
            const bool completed = active.complete(QStringLiteral("Owner completion."));
            const bool threads = !active.wrongThread.load() && (!idle || !idle->wrongThread.load());
            const QString activeEvents = events(active);
            const QString idleEvents = idle ? events(*idle) : QStringLiteral("none");
            const QString idleState = idle ? stateName(idle->speech.state()) : QStringLiteral("destroyed");
            detail = QStringLiteral("active=%1 active_events=%2 active_state=%3 idle=%4 idle_events=%5 idle_state=%6 callback_thread_ok=%7")
                .arg(QString::fromLatin1(owner)).arg(activeEvents).arg(stateName(active.speech.state()))
                .arg(QString::fromLatin1(other)).arg(idleEvents).arg(idleState).arg(threads);
            r.observe(phase, detail);
            return completed && threads && activeEvents == QStringLiteral("Speaking,Ready")
                && idleEvents == QStringLiteral("none")
                && (!idle || idle->speech.state() == QTextToSpeech::Ready);
        });
        return r.failed() == 0;
    };
    // Both initial requests use their respective fresh engines. A package-wide
    // callback must route by owner as well as that engine's request generation.
    if (!complete("owners/first", first, "first", second.get(), "second")) return r.summary();
    if (!complete("owners/second", *second, "second", &first, "first")) return r.summary();
    if (!complete("owners/first-again", first, "first", second.get(), "second")) return r.summary();
    QPointer<QTextToSpeech> pointer(&second->speech);
    second.reset();
    r.observe(QStringLiteral("owners/after-second-destroy"),
              QStringLiteral("second_destroyed=%1").arg(pointer.isNull()));
    if (pointer) {
        r.check(QStringLiteral("owners/after-second-destroy"), [](QString &) { return false; });
        return r.summary();
    }
    complete("owners/after-second-destroy", first, "first", nullptr, "destroyed");
    return r.summary();
}
#endif

int runAndroidSpeechChecks()
{
    SmokeReporter r(QStringLiteral("tts-behavior"));
    r.setTrace(true);
    r.observe(QStringLiteral("speech/scope"), QStringLiteral(
        "real Android engine; requested synthesis volume=0 (legacy providers may ignore it); "
        "Speaking below API15 means accepted enqueue, otherwise provider onStart; "
        "stop/pause checks observe adapter state for 250ms; no audio-start/stop or arbitrarily late callback proof"));
    AndroidSpeechAttempt attempt(r);
    const auto check = [&r, &attempt](const char *name, const std::function<bool(QString &)> &fn) {
        attempt.begin(QString::fromLatin1(name));
        r.check(QString::fromLatin1(name), fn);
        return r.failed() == 0;
    };
    if (!check("speech/android-ready-and-voices", [&](QString &d) {
        bool ok = QTextToSpeech::availableEngines().contains(QStringLiteral("android")) && attempt.ready();
#if QT_VERSION_MAJOR >= 6
        if (ok)
            ok = attempt.inputErrorAndRecover();
#endif
        d = QStringLiteral("engines=%1 voices=%2 state=%3 callback_thread_ok=%4")
            .arg(QTextToSpeech::availableEngines().join(QStringLiteral(",")))
            .arg(attempt.speech.availableVoices().size()).arg(stateName(attempt.speech.state()))
            .arg(!attempt.wrongThread.load());
        r.observe(attempt.phase, d);
        return ok;
    })) return r.summary();
    if (!check("speech/short-completion", [&](QString &) {
        return attempt.complete(QStringLiteral("Hello."));
    })) return r.summary();
    if (!check("speech/repeated-short-completions", [&](QString &d) {
        for (int i = 0; i < 4; ++i) {
            if (!attempt.complete(QStringLiteral("One."))) {
                d = QStringLiteral("completion iteration=%1").arg(i + 1);
                return false;
            }
        }
        r.observe(attempt.phase, QStringLiteral("completed_requests=4"));
        return true;
    })) return r.summary();
    if (!check("speech/stop-active-request", [&](QString &) {
#if QT_VERSION_MAJOR >= 6
        attempt.begin(QStringLiteral("speech/stop-active-request/pending"));
        attempt.speech.say(QStringLiteral("Pending cancellation."));
        attempt.speech.stop();
        if (!attempt.stable(QTextToSpeech::Ready, 250)) return false;
        attempt.begin(QStringLiteral("speech/stop-active-request"));
#endif
        if (!attempt.startLong()) return false;
        attempt.speech.stop();
        return attempt.stable(QTextToSpeech::Ready, 250);
    })) return r.summary();
    if (!check("speech/pause-stable-before-resume", [&](QString &) {
        if (!attempt.startLong()) return false;
        attempt.speech.pause();
        return attempt.stable(QTextToSpeech::Paused, 250);
    })) return r.summary();
    if (!check("speech/resume-to-completion", [&](QString &) {
        attempt.states.clear();
        // Request the maximum rate to bound the restarted saved phrase.
        // This exercises resume, not sample-position continuation.
        attempt.speech.setRate(1.0);
        attempt.speech.resume();
        const bool completed = attempt.wait([&] {
            return backendFailed(attempt.speech) || (attempt.speech.state() == QTextToSpeech::Ready
                && attempt.states.indexOf(QTextToSpeech::Speaking) >= 0
                && attempt.states.lastIndexOf(QTextToSpeech::Ready) > attempt.states.indexOf(QTextToSpeech::Speaking));
        }, 45000);
        attempt.speech.setRate(0.0);
        return completed && !backendFailed(attempt.speech);
    })) return r.summary();
    if (!check("speech/replace-active-request", [&](QString &) {
        if (!attempt.startLong()) return false;
        return attempt.complete(QStringLiteral("Replacement request."));
    })) return r.summary();
    if (!check("speech/destroy-active-and-recreate", [&](QString &) {
        std::unique_ptr<AndroidSpeechAttempt> active(new AndroidSpeechAttempt(r));
        active->begin(QStringLiteral("speech/destroy-active-and-recreate/old"));
        if (!active->ready() || !active->startLong()) return false;
        QPointer<QTextToSpeech> pointer(&active->speech);
        active.reset();
        if (pointer) return false;
        if (!attempt.stable(QTextToSpeech::Ready, 250)) return false;
        AndroidSpeechAttempt replacement(r);
        replacement.begin(QStringLiteral("speech/destroy-active-and-recreate/new"));
        return replacement.ready() && replacement.complete(QStringLiteral("New engine."));
    })) return r.summary();
    return r.summary();
}
#endif
