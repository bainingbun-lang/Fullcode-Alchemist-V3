package org.fca.jme;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.view.HapticFeedbackConstants;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** On-screen stick (arrow keys) and buttons, sent to the game as the keyboard keys named in assets/fca-touch.json. */
final class FcaTouchPad extends View {
    private static final class Button {
        final int key;
        final String label;
        final boolean top;
        float x, y, radius;

        Button(JSONObject json, boolean top) throws JSONException {
            int code = KeyEvent.keyCodeFromString("KEYCODE_" + json.getString("key"));
            // jME's Android table stops before ESCAPE and turns BACK into it
            key = code == KeyEvent.KEYCODE_ESCAPE ? KeyEvent.KEYCODE_BACK : code;
            label = json.getString("label");
            this.top = top;
        }
    }

    private final View target;
    private final List<Button> buttons = new ArrayList<>();
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private Set<Integer> held = new HashSet<>();
    private float stickX, stickY, stickRadius, knobX, knobY;
    private int stickPointer = -1;
    private int topCount;
    private boolean stick = true;

    FcaTouchPad(Context context, View target) {
        super(context);
        this.target = target;
        try (InputStream in = context.getAssets().open("fca-touch.json")) {
            byte[] data = new byte[in.available()];
            new java.io.DataInputStream(in).readFully(data);
            JSONObject layout = new JSONObject(new String(data, StandardCharsets.UTF_8));
            add(layout.optJSONArray("buttons"), false);
            add(layout.optJSONArray("top"), true);
            stick = layout.optBoolean("stick", true); // false for games played with the pointer
        } catch (IOException | JSONException e) {
            throw new IllegalStateException("bad fca-touch.json", e);
        }
    }

    private void add(JSONArray list, boolean top) throws JSONException {
        for (int i = 0; list != null && i < list.length(); i++) {
            buttons.add(new Button(list.getJSONObject(i), top));
            if (top) {
                topCount++;
            }
        }
    }

    @Override
    protected void onSizeChanged(int width, int height, int oldWidth, int oldHeight) {
        float u = height / 10f;
        stickX = knobX = 2.2f * u;
        stickY = knobY = height - 2.4f * u;
        stickRadius = stick ? 1.7f * u : 0;
        // distance from the right and bottom edges, and radius
        float[][] slots = {{1.3f, 1.8f, 1.05f}, {3.2f, 2.7f, 0.95f}, {3.0f, 4.8f, 0.7f}, {1.3f, 4.3f, 0.7f},
                {3.0f, 6.5f, 0.6f}, {1.3f, 6.0f, 0.6f}};
        int low = 0, high = 0;
        for (Button b : buttons) {
            if (b.top) {
                b.radius = 0.55f * u;
                // corner, so a centred scoreboard stays visible
                b.x = width - 0.8f * u - (topCount - 1 - high++) * 1.3f * u;
                b.y = 0.8f * u;
            } else {
                float[] slot = slots[Math.min(low++, slots.length - 1)];
                b.x = width - slot[0] * u;
                b.y = height - slot[1] * u;
                b.radius = slot[2] * u;
            }
        }
    }

    @Override
    public boolean onTouchEvent(MotionEvent event) {
        Set<Integer> now = new HashSet<>();
        if (event.getActionMasked() == MotionEvent.ACTION_DOWN) {
            // a touch that starts away from every control belongs to the game under the pad
            press(event.getX(), event.getY(), now);
            if (now.isEmpty() && Math.hypot(event.getX() - stickX, event.getY() - stickY) >= stickRadius * 1.8f) {
                return false;
            }
            now.clear();
        }
        int action = event.getActionMasked();
        if (action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_POINTER_DOWN) {
            int i = event.getActionIndex();
            // the thumb that lands on the stick keeps it, however far it slides
            if (Math.hypot(event.getX(i) - stickX, event.getY(i) - stickY) < stickRadius * 1.8f) {
                stickPointer = event.getPointerId(i);
            }
        }
        boolean stickHeld = false;
        for (int i = 0; i < event.getPointerCount(); i++) {
            boolean lifted = action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL
                    || action == MotionEvent.ACTION_POINTER_UP && i == event.getActionIndex();
            if (lifted) {
                continue;
            }
            if (event.getPointerId(i) == stickPointer) {
                stickHeld = true;
                steer(event.getX(i), event.getY(i), now);
            } else {
                press(event.getX(i), event.getY(i), now);
            }
        }
        if (!stickHeld) {
            stickPointer = -1;
            knobX = stickX;
            knobY = stickY;
        }
        for (int key : held) {
            if (!now.contains(key)) {
                target.dispatchKeyEvent(new KeyEvent(KeyEvent.ACTION_UP, key));
            }
        }
        for (int key : now) {
            if (!held.contains(key)) {
                performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY);
                target.dispatchKeyEvent(new KeyEvent(KeyEvent.ACTION_DOWN, key));
            }
        }
        held = now;
        invalidate();
        return true;
    }

    private void steer(float x, float y, Set<Integer> keys) {
        float dx = x - stickX, dy = y - stickY;
        float reach = (float) Math.hypot(dx, dy);
        float limit = Math.min(1, stickRadius / Math.max(reach, 1));
        knobX = stickX + dx * limit;
        knobY = stickY + dy * limit;
        if (reach < stickRadius * 0.25f) {
            return;
        }
        // up and down need a clearer push than left and right, so running does not aim or open doors by accident
        if (Math.abs(dx) > Math.abs(dy) * 0.45f) {
            keys.add(dx < 0 ? KeyEvent.KEYCODE_DPAD_LEFT : KeyEvent.KEYCODE_DPAD_RIGHT);
        }
        if (Math.abs(dy) > Math.abs(dx) * 0.7f) {
            keys.add(dy < 0 ? KeyEvent.KEYCODE_DPAD_UP : KeyEvent.KEYCODE_DPAD_DOWN);
        }
    }

    private void press(float x, float y, Set<Integer> keys) {
        for (Button b : buttons) {
            if (Math.hypot(x - b.x, y - b.y) < b.radius * 1.15f) {
                keys.add(b.key);
            }
        }
    }

    @Override
    protected void onDraw(Canvas canvas) {
        if (stick) {
            circle(canvas, stickX, stickY, stickRadius, "", false);
            arrow(canvas, 0, -1, held.contains(KeyEvent.KEYCODE_DPAD_UP));
            arrow(canvas, 0, 1, held.contains(KeyEvent.KEYCODE_DPAD_DOWN));
            arrow(canvas, -1, 0, held.contains(KeyEvent.KEYCODE_DPAD_LEFT));
            arrow(canvas, 1, 0, held.contains(KeyEvent.KEYCODE_DPAD_RIGHT));
            circle(canvas, knobX, knobY, stickRadius * 0.4f, "", stickPointer >= 0);
        }
        for (Button b : buttons) {
            circle(canvas, b.x, b.y, b.radius, b.label, held.contains(b.key));
        }
    }

    private void arrow(Canvas canvas, int dx, int dy, boolean down) {
        float tip = stickRadius * 0.88f, base = stickRadius * 0.62f, half = stickRadius * 0.17f;
        Path path = new Path();
        path.moveTo(stickX + dx * tip, stickY + dy * tip);
        path.lineTo(stickX + dx * base + dy * half, stickY + dy * base + dx * half);
        path.lineTo(stickX + dx * base - dy * half, stickY + dy * base - dx * half);
        path.close();
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(down ? 0xFFFFFFFF : 0x99FFFFFF);
        canvas.drawPath(path, paint);
    }

    private void circle(Canvas canvas, float x, float y, float radius, String label, boolean down) {
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(down ? 0x88FFFFFF : 0x33FFFFFF);
        canvas.drawCircle(x, y, radius, paint);
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeWidth(radius * 0.05f);
        paint.setColor(down ? 0xFFFFFFFF : 0x88FFFFFF);
        canvas.drawCircle(x, y, radius, paint);
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(0xEEFFFFFF);
        paint.setTextAlign(Paint.Align.CENTER);
        paint.setTextSize(radius * (label.length() > 4 ? 0.45f : label.length() > 2 ? 0.55f : 0.7f));
        canvas.drawText(label, x, y - (paint.ascent() + paint.descent()) / 2, paint);
    }
}
