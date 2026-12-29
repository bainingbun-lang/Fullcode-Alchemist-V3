package fca.desktop;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Rect;
import android.graphics.RectF;
import android.os.Handler;
import android.os.Looper;
import android.text.InputType;
import android.util.SparseArray;
import android.view.MotionEvent;
import android.view.View;
import android.view.inputmethod.BaseInputConnection;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputConnection;
import android.view.inputmethod.InputMethodManager;
import fca.awt.event.KeyEvent;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

final class Screen extends View {
    private static final class Button {
        final RectF area;
        final String label;
        final int code;
        Button(float x, float y, float w, float h, String label, int code) {
            area = new RectF(x, y, x + w, y + h);
            this.label = label;
            this.code = code;
        }
    }

    private final List<Button> buttons = new ArrayList<>();
    private final SparseArray<Button> held = new SparseArray<>();
    private final SparseArray<Runnable> repeats = new SparseArray<>();
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
    private float ratio = 1;
    private int pointer = -1;

    Screen(Context context) {
        super(context);
        setFocusable(true);
        setFocusableInTouchMode(true);
    }

    static char character(int code) {
        if (code >= 'A' && code <= 'Z') return Character.toLowerCase((char) code);
        if (code >= '0' && code <= '9' || code == ' ' || code == '\n' || code == '\b' || code == 27) return (char) code;
        return KeyEvent.CHAR_UNDEFINED;
    }

    @Override protected void onSizeChanged(int w, int h, int ow, int oh) {
        ratio = Math.max(1f, w / 1280f);
        float b = Math.min(h * .14f, w * .075f), gap = b * .12f;
        buttons.clear();
        List<Integer> keys = new ArrayList<>();
        for (int code : Config.KEYS) keys.add(code);
        int[][] sets = {{38, 37, 40, 39}, {'W', 'A', 'S', 'D'}};
        int[] pad = null;
        for (int[] set : sets) {
            if (pad == null && Arrays.stream(set).anyMatch(keys::contains)) pad = set;
        }
        float left = 0, right = 0;
        if (pad != null) {
            String[] labels = {"▲", "◀", "▼", "▶"};
            float[][] at = {{1, 2}, {0, 1}, {1, 0}, {2, 1}};
            boolean sideways = keys.contains(pad[1]) || keys.contains(pad[3]);
            for (int i = 0; i < 4; i++) {
                if (keys.remove(Integer.valueOf(pad[i]))) {
                    float column = sideways ? at[i][0] : 0;
                    buttons.add(new Button(gap + column * b, h - gap - (at[i][1] + 1) * b, b, b, labels[i], pad[i]));
                }
            }
            left = (sideways ? 3 : 1) * b + 2 * gap;
        }
        int columns = keys.size() > 3 ? 2 : 1;
        float wide = b * 1.5f;
        for (int i = 0; i < keys.size() && i < 10; i++) {
            float x = w - (i % columns + 1) * (wide + gap), y = h - (i / columns + 1) * (b + gap);
            buttons.add(new Button(x, y, wide, b, name(keys.get(i)), keys.get(i)));
        }
        if (!keys.isEmpty()) right = columns * (wide + gap) + gap;
        if (Config.TYPING) buttons.add(new Button(w - b - gap, gap, b, b * .8f, "⌨", -1));
        if (left > 0 || right > 0) {
            left = Math.max(left, right);
            right = left;
        }
        Desktop.resize((int) (w / ratio), (int) (h / ratio), (int) (left / ratio), (int) (right / ratio));
    }

    private static String name(int code) {
        if (code == 32) return "SPACE";
        if (code == '\n') return "ENTER";
        if (code == 27) return "ESC";
        return KeyEvent.getKeyText(code).toUpperCase();
    }

    @Override protected void onDraw(Canvas canvas) {
        synchronized (Desktop.SCREEN) {
            if (Desktop.front != null) canvas.drawBitmap(Desktop.front, null, new Rect(0, 0, getWidth(), getHeight()), paint);
        }
        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        p.setTextAlign(Paint.Align.CENTER);
        for (Button button : buttons) {
            p.setColor(0x55ffffff);
            canvas.drawRoundRect(button.area, 18, 18, p);
            p.setColor(0xddffffff);
            p.setTextSize(button.area.height() * (button.label.length() > 2 ? .25f : .45f));
            canvas.drawText(button.label, button.area.centerX(), button.area.centerY() + p.getTextSize() * .35f, p);
        }
    }

    private void press(int id, Button button) {
        if (button.code < 0) {
            requestFocus();
            InputMethodManager manager = (InputMethodManager) getContext().getSystemService(Context.INPUT_METHOD_SERVICE);
            manager.showSoftInput(this, 0);
            return;
        }
        held.put(id, button);
        Desktop.key(button.code, character(button.code), true, false);
        Runnable repeat = new Runnable() {
            @Override public void run() {
                Desktop.key(button.code, character(button.code), true, true);
                handler.postDelayed(this, 60);
            }
        };
        repeats.put(id, repeat);
        handler.postDelayed(repeat, 400);
    }

    private void release(int id) {
        Button button = held.get(id);
        if (button == null) return;
        held.remove(id);
        handler.removeCallbacks(repeats.get(id));
        repeats.remove(id);
        Desktop.key(button.code, character(button.code), false, false);
    }

    @Override public boolean onTouchEvent(MotionEvent e) {
        int index = e.getActionIndex(), id = e.getPointerId(index);
        switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
            case MotionEvent.ACTION_POINTER_DOWN:
                for (Button button : buttons) {
                    if (button.area.contains(e.getX(index), e.getY(index))) {
                        press(id, button);
                        return true;
                    }
                }
                if (pointer < 0) {
                    pointer = id;
                    Desktop.touch(0, e.getX(index) / ratio, e.getY(index) / ratio);
                }
                break;
            case MotionEvent.ACTION_MOVE:
                int i = e.findPointerIndex(pointer);
                if (i >= 0) Desktop.touch(1, e.getX(i) / ratio, e.getY(i) / ratio);
                break;
            case MotionEvent.ACTION_UP:
            case MotionEvent.ACTION_POINTER_UP:
            case MotionEvent.ACTION_CANCEL:
                if (id == pointer) {
                    pointer = -1;
                    Desktop.touch(2, e.getX(index) / ratio, e.getY(index) / ratio);
                } else {
                    release(id);
                }
                break;
            default:
                break;
        }
        return true;
    }

    @Override public boolean onCheckIsTextEditor() { return Config.TYPING; }

    @Override public InputConnection onCreateInputConnection(EditorInfo info) {
        info.inputType = InputType.TYPE_NULL;
        info.imeOptions = EditorInfo.IME_FLAG_NO_EXTRACT_UI;
        return new BaseInputConnection(this, false);
    }
}
