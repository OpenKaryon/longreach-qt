package org.longreachqt.donut.quick;

import android.app.Activity;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.app.Instrumentation;
import android.content.Intent;
import android.content.Context;
import android.content.pm.ActivityInfo;
import android.content.res.Configuration;
import android.graphics.Rect;
import android.os.Bundle;
import android.os.SystemClock;
import android.util.Log;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewTreeObserver;
import android.view.WindowManager;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.io.FileOutputStream;

public class QuickInstrumentation extends Instrumentation {
    private static final String TAG = "LongreachDonut";
    private static final int OFF = 0xff3a404b;
    private static final int ON = 0xff50b848;
    private final StringBuilder report = new StringBuilder();

    public void onCreate(Bundle arguments) {
        super.onCreate(arguments);
        start();
    }

    private Intent activity(Class<?> type) {
        return new Intent(getTargetContext(), type).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
    }

    private void waitForFrame(QuickActivity app, int color, int after) {
        long deadline = SystemClock.uptimeMillis() + 8000;
        while (SystemClock.uptimeMillis() < deadline) {
            if (app.frames > after && app.frameColor == color)
                return;
            SystemClock.sleep(50);
        }
        throw new IllegalStateException("Expected frame color " + Integer.toHexString(color)
                                        + ", actual " + Integer.toHexString(app.frameColor));
    }

    private void tap(QuickActivity app) {
        tapAt(app, 0.5f, 0.5f);
    }

    private void tapAt(QuickActivity app, float x, float y) {
        tapAt(app, x, y, -1);
    }

    private void tapAt(final QuickActivity app, final float x, final float y, final int control) {
        final CountDownLatch ready = new CountDownLatch(1);
        final int[] point = new int[2];
        final int[] beforeReveal = new int[1];
        final String[] observation = { "no pre-draw event" };
        final ViewTreeObserver.OnPreDrawListener[] listener = new ViewTreeObserver.OnPreDrawListener[1];
        runOnMainSync(new Runnable() {
            public void run() {
                final View view = app.display();
                beforeReveal[0] = app.frames;
                if (control >= 0)
                    app.revealControl(control);
                listener[0] = new ViewTreeObserver.OnPreDrawListener() {
                    public boolean onPreDraw() {
                        if (ready.getCount() == 0)
                            return true;
                        Rect visible = new Rect();
                        Rect window = new Rect();
                        view.getWindowVisibleDisplayFrame(window);
                        boolean shown = view.getGlobalVisibleRect(visible);
                        boolean landscape = app.getRequestedOrientation() == ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE;
                        observation[0] = "activity=" + app.getClass().getSimpleName()
                            + " focus=" + view.hasWindowFocus() + " view=" + view.getWidth() + "x" + view.getHeight()
                            + " drawn=" + app.drawnWidth + "x" + app.drawnHeight
                            + " visible=" + visible + " window=" + window;
                        if (app.isFinishing() || !app.focused || !view.hasWindowFocus()
                                || !view.isShown() || !shown || view.getWindowToken() == null
                                || (app.getWindow().getAttributes().flags & WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE) != 0
                                || view.getWidth() <= 0 || view.getHeight() <= 0
                                || app.drawnWidth != view.getWidth() || app.drawnHeight != view.getHeight()
                                || (control >= 0 && app.frames <= beforeReveal[0])
                                || (landscape && (app.getResources().getConfiguration().orientation != Configuration.ORIENTATION_LANDSCAPE
                                    || view.getWidth() <= view.getHeight())))
                            return true;
                        view.getLocationOnScreen(point);
                        if (control < 0) {
                            point[0] += (int) (view.getWidth() * x);
                            point[1] += (int) (view.getHeight() * y);
                        } else {
                            int[] center = app.controlCenter(control);
                            if (center == null) {
                                observation[0] += " missing control=" + control;
                                return true;
                            }
                            point[0] += (int) ((center[0] + 0.5f) * view.getWidth() / app.frameWidth);
                            point[1] += (int) ((center[1] + 0.5f) * view.getHeight() / app.frameHeight);
                        }
                        if (!visible.contains(point[0], point[1]) || !window.contains(point[0], point[1])) {
                            observation[0] += " control outside visible window at " + point[0] + "," + point[1];
                            return true;
                        }
                        ready.countDown();
                        return true;
                    }
                };
                view.getViewTreeObserver().addOnPreDrawListener(listener[0]);
                view.invalidate();
            }
        });
        try {
            if (!ready.await(8, TimeUnit.SECONDS))
                throw new IllegalStateException("Android input window was not ready: " + observation[0]);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted waiting for Android input window", interrupted);
        } finally {
            runOnMainSync(new Runnable() {
                public void run() {
                    ViewTreeObserver observer = app.display().getViewTreeObserver();
                    if (observer.isAlive())
                        observer.removeOnPreDrawListener(listener[0]);
                }
            });
        }
        Log.i(TAG, "Android input ready: " + observation[0] + " target=" + point[0] + "," + point[1]);
        long now = SystemClock.uptimeMillis();
        MotionEvent down = MotionEvent.obtain(now, now, MotionEvent.ACTION_DOWN, point[0], point[1], 0);
        MotionEvent up = MotionEvent.obtain(now, now + 40, MotionEvent.ACTION_UP, point[0], point[1], 0);
        try {
            sendPointerSync(down);
            sendPointerSync(up);
        } finally {
            down.recycle();
            up.recycle();
        }
    }

    private void waitForSection(QuickActivity app, int section, int previousFrames) {
        long deadline = SystemClock.uptimeMillis() + 8000;
        while (SystemClock.uptimeMillis() < deadline) {
            if (app.frames > previousFrames && app.visibleSection == section)
                return;
            SystemClock.sleep(50);
        }
        throw new IllegalStateException("Expected gallery state " + section + ", actual " + app.visibleSection);
    }

    private int waitForCheckbox(QuickActivity app, int previousFrames) {
        long deadline = SystemClock.uptimeMillis() + 8000;
        while (SystemClock.uptimeMillis() < deadline) {
            int state = app.visibleSection;
            if (app.frames > previousFrames && (state == 1 || state == 2))
                return state;
            SystemClock.sleep(50);
        }
        throw new IllegalStateException("Widget checkbox did not respond to Android input");
    }

    private void passed(String check) {
        String line = "PASS: " + check;
        Log.i(TAG, line);
        report.append(line).append('\n');
    }

    private void saveFrame(final QuickActivity app, final String name) {
        runOnMainSync(new Runnable() {
            public void run() {
                View view = app.display();
                Bitmap image = Bitmap.createBitmap(view.getWidth(), view.getHeight(), Bitmap.Config.ARGB_8888);
                try {
                    view.draw(new Canvas(image));
                    FileOutputStream file = app.openFileOutput(name, Context.MODE_PRIVATE);
                    try {
                        if (!image.compress(Bitmap.CompressFormat.PNG, 100, file))
                            throw new java.io.IOException("PNG encoder failed");
                    } finally {
                        file.close();
                    }
                } catch (java.io.IOException failure) {
                    throw new IllegalStateException("Cannot save gallery frame", failure);
                } finally {
                    image.recycle();
                }
            }
        });
    }

    private void saveReport() throws java.io.IOException {
        FileOutputStream file = getTargetContext().openFileOutput("quick-smoke.txt", Context.MODE_PRIVATE);
        try {
            file.write(report.toString().getBytes("UTF-8"));
        } finally {
            file.close();
        }
    }

    public void onStart() {
        Bundle result = new Bundle();
        try {
            QuickActivity app = (QuickActivity) startActivitySync(activity(QuickActivity.class));
            waitForFrame(app, OFF, 0);
            passed("qrc and first frame");
            int beforeTap = app.frames;
            tap(app);
            waitForFrame(app, ON, beforeTap);
            if (!app.checked)
                throw new IllegalStateException("Tap did not reach QML switch");
            passed("Android tap updates QML and frame");

            int before = app.resumes;
            int beforePause = app.pauses;
            final Activity cover = startActivitySync(activity(QuickCoverActivity.class));
            waitForIdleSync();
            if (app.pauses <= beforePause)
                throw new IllegalStateException("Android did not pause the Quick activity");
            int beforeResume = app.frames;
            runOnMainSync(new Runnable() {
                public void run() { cover.finish(); }
            });
            long deadline = SystemClock.uptimeMillis() + 8000;
            while (app.resumes == before && SystemClock.uptimeMillis() < deadline)
                SystemClock.sleep(50);
            if (app.resumes <= before || !app.checked)
                throw new IllegalStateException("Quick activity did not resume with its state");
            waitForFrame(app, ON, beforeResume);
            beforeTap = app.frames;
            tap(app);
            waitForFrame(app, OFF, beforeTap);
            passed("Android pause and resume preserve input and rendering");
            QuickActivity gallery = (QuickActivity) startActivitySync(activity(GalleryActivity.class));
            waitForSection(gallery, 0, 0);
            int galleryFrames = gallery.frames;
            tapAt(gallery, 0, 0, 1);
            waitForSection(gallery, 1, galleryFrames);
            passed("shared Qt Quick Gallery renders and navigates");
            saveFrame(gallery, "qml-gallery.png");
            QuickActivity widgets = (QuickActivity) startActivitySync(activity(WidgetsActivity.class));
            waitForSection(widgets, 0, 0);
            int widgetFrames = widgets.frames;
            tapAt(widgets, 0, 0, 0);
            int checkState = waitForCheckbox(widgets, widgetFrames);
            widgetFrames = widgets.frames;
            tapAt(widgets, 0, 0, 1);
            // Each tab has four positions in the renderer's state value.
            waitForSection(widgets, 4 + checkState, widgetFrames);
            passed("shared Widgets Gallery toggles a checkbox and changes tabs");
            saveFrame(widgets, "widgets-gallery.png");
            saveReport();
            Log.i(TAG, "Quick smoke passed");
            result.putString("result", "Quick smoke passed");
            finish(Activity.RESULT_OK, result);
        } catch (Throwable failure) {
            Log.e(TAG, "Quick smoke failed", failure);
            result.putString("result", failure.toString());
            finish(Activity.RESULT_CANCELED, result);
        }
    }
}
