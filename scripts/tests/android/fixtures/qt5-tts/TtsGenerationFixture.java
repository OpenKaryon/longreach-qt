// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
package org.qtproject.qt5.android.speech;
import android.speech.tts.*;
import android.content.*;
import android.os.*;
import java.util.*;

// Actual Java adapter, recording Android substitute; no native bridge or audio.
class TtsGenerationFixture extends QtTextToSpeech {
    static int readyCalls, errorCalls;
    final List<String> events = Collections.synchronizedList(new ArrayList<String>());
    TtsGenerationFixture() {
        super(new Context(), 42L);
        if (!TextToSpeech.last.started) TextToSpeech.last.finishInit(TextToSpeech.SUCCESS);
        events.clear();
    }
    @Override public void notifyReady(long id) { require(id == 42L, "init engine id"); readyCalls++; }
    @Override public void notifyError(long id) { require(id == 42L, "error engine id"); errorCalls++; }
    @Override public void notifyUtterance(long id, long token, boolean speaking) {
        require(id == 42L, "utterance engine id");
        events.add(token + ":" + speaking);
    }
    static void require(boolean value, String message) { if (!value) throw new AssertionError(message); }
    static class RoutingEngine extends QtTextToSpeech {
        static final List<String> routes = new ArrayList<String>();
        RoutingEngine(long id) {
            super(new Context(), id);
            if (!TextToSpeech.last.started) TextToSpeech.last.finishInit(TextToSpeech.SUCCESS);
        }
        public void notifyReady(long id) {}
        public void notifyError(long id) { throw new AssertionError("routing fixture init error"); }
        public void notifyUtterance(long id, long generation, boolean speaking) {
            routes.add(id + ":" + generation + ":" + speaking);
        }
    }
    static void twoEngineRouting(int api) {
        RoutingEngine.routes.clear();
        RoutingEngine a = new RoutingEngine(41L); TextToSpeech ta = TextToSpeech.last;
        RoutingEngine b = new RoutingEngine(42L); TextToSpeech tb = TextToSpeech.last;
        require(a.say("first", 1L) == TextToSpeech.SUCCESS, "first engine dispatch");
        require(b.say("second", 1L) == TextToSpeech.SUCCESS, "second engine dispatch");
        String first = ta.ids.get(0), second = tb.ids.get(0);
        require(first.equals("QtSpeech:41:1") && second.equals("QtSpeech:42:1"), "owner not encoded");
        if (api < 15) {
            // Model AOSP's package-wide last-registration callback delivery.
            tb.complete(first); tb.complete(second);
            require(RoutingEngine.routes.equals(Arrays.asList("41:1:false", "42:1:false")), "legacy completion reached wrong engine");
            b.shutdown(); RoutingEngine.routes.clear(); tb.complete(first);
            require(RoutingEngine.routes.equals(Arrays.asList("41:1:false")), "last listener shutdown lost live first engine");
        } else {
            tb.progress.onDone(first);
            require(RoutingEngine.routes.isEmpty(), "modern listener accepted foreign owner");
            ta.progress.onDone(first); tb.progress.onDone(second);
            require(RoutingEngine.routes.equals(Arrays.asList("41:1:false", "42:1:false")), "modern completion owner");
            b.shutdown();
        }
        a.shutdown();
        System.out.println("PASS actual Java two-engine routing API" + api + " (Android callback delivery modeled)");
    }
    public static void main(String[] args) {
        for (int api : new int[] {10, 14, 15, 21}) {
            Build.VERSION.SDK_INT = api;
            twoEngineRouting(api);
            TtsGenerationFixture e = new TtsGenerationFixture();
            TextToSpeech t = TextToSpeech.last;
            require(t.earlyRegistrations == 0, "listener must wait for bound service");
            require((api < 15) == (t.completed != null), "listener API boundary");
            require(e.say("A", 7L) == TextToSpeech.SUCCESS, "successful dispatch");
            require(e.say("B", Long.MAX_VALUE) == TextToSpeech.SUCCESS, "max-token dispatch");
            require(t.ids.equals(Arrays.asList("QtSpeech:42:7", "QtSpeech:42:9223372036854775807")), "tag IDs");
            require(e.events.isEmpty(), "Speaking belongs to native legacy dispatch / modern onStart");
            if (api < 15) {
                t.complete(t.ids.get(0)); t.complete(t.ids.get(1));
                require(e.events.equals(Arrays.asList("7:false", Long.MAX_VALUE + ":false")), "legacy tokens");
            } else {
                t.progress.onStart(t.ids.get(1)); t.progress.onDone(t.ids.get(0));
                t.progress.onError(t.ids.get(1));
                require(e.events.equals(Arrays.asList(Long.MAX_VALUE + ":true", "7:false", Long.MAX_VALUE + ":false")), "modern callbacks preserve token and policy");
            }
            e.events.clear();
            for (String bad : new String[] {null, "UtteranceId", "QtSpeech:", "QtSpeech:0", "QtSpeech:-1", "QtSpeech:+7", "QtSpeech:07", "QtSpeech:7 ", "QtSpeech:9223372036854775808", "QtSpeech:42:0", "QtSpeech:0:1", "QtSpeech:042:1", "QtSpeech:42:01", "QtSpeech:42:1:2", "QtSpeech:9223372036854775808:1"}) {
                if (api < 15) t.complete(bad);
                else { t.progress.onStart(bad); t.progress.onDone(bad); t.progress.onError(bad); }
            }
            require(e.events.isEmpty(), "malformed token");
            t.result = TextToSpeech.ERROR;
            require(e.say("error", 8L) == TextToSpeech.ERROR, "return start failure");
            t.throwOnSpeak = true;
            require(e.say("exception", 9L) == TextToSpeech.ERROR, "translate runtime failure");
            require(e.events.isEmpty(), "dispatch failure emits no untagged completion");
            if (api < 15) {
                t.throwOnSpeak = false; t.result = TextToSpeech.SUCCESS; t.fast = true;
                require(e.say("fast", 10L) == TextToSpeech.SUCCESS, "fast dispatch");
                require(e.events.equals(Arrays.asList("10:false")), "fast callback token");
            }
            if (api < 15) {
                TextToSpeech.failRegistration = true;
                readyCalls = errorCalls = 0;
                new TtsGenerationFixture();
                require(readyCalls == 0 && errorCalls == 1, "failed registration must not publish Ready");
                TextToSpeech.failRegistration = false;
            }
            TextToSpeech.synchronousInit = true;
            readyCalls = errorCalls = 0;
            new TtsGenerationFixture();
            require(readyCalls == 1 && errorCalls == 0, "early init callback delivered exactly once after assignment");
            require(api >= 15 || TextToSpeech.last.completed != null, "early init installed legacy callback");
            TextToSpeech.synchronousInit = false;
            System.out.println("PASS actual Java adapter API" + api + " token/listener/error/malformed contracts");
        }
    }
}
