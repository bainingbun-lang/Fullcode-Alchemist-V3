package fca.desktop;

import android.app.AlertDialog;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.text.InputType;
import android.util.Log;
import android.widget.EditText;
import fca.awt.*;
import fca.awt.event.*;
import fca.awt.geom.AffineTransform;
import java.lang.reflect.InvocationTargetException;
import java.util.ArrayList;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.Executors;
import java.util.concurrent.FutureTask;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Consumer;
import java.util.function.Supplier;

public final class Desktop {
    private static final LinkedBlockingQueue<Runnable> QUEUE = new LinkedBlockingQueue<>();
    private static final ScheduledExecutorService CLOCK = Executors.newSingleThreadScheduledExecutor();
    private static final List<Window> SHOWN = new CopyOnWriteArrayList<>();
    private static final Map<Window, float[]> PLACES = new IdentityHashMap<>();
    private static final AtomicBoolean DIRTY = new AtomicBoolean();
    static final Object SCREEN = new Object();
    static Bitmap front;
    private static Bitmap back;
    private static int screenW = 1280, screenH = 720, marginLeft, marginRight;
    private static Thread dispatcher;
    private static Host host;
    private static Component focused;
    private static Container popup;
    private static boolean everShown;
    private static long painted;

    private static Component target;
    private static Window targetWindow;
    private static float downX, downY;
    private static boolean pressed, moved, spent;
    private static int gesture, clicks;
    private static long lastClick;

    static synchronized void start(Host activity) {
        host = activity;
        if (dispatcher != null) return;
        dispatcher = new Thread(null, () -> {
            while (true) pump();
        }, "fca-edt", 16 << 20);
        dispatcher.start();
    }

    private static void pump() {
        try {
            QUEUE.take().run();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } catch (Throwable e) {
            Log.e("fca", "event", e);
        }
    }

    public static void post(Runnable r) { QUEUE.add(r); }
    public static boolean isDispatch() { return Thread.currentThread() == dispatcher; }
    public static ScheduledExecutorService clock() { return CLOCK; }

    public static void postAndWait(Runnable r) throws InterruptedException, InvocationTargetException {
        FutureTask<Void> task = new FutureTask<>(r, null);
        post(task);
        try { task.get(); }
        catch (java.util.concurrent.ExecutionException e) { throw new InvocationTargetException(e.getCause()); }
    }

    public static <T> T call(Supplier<T> supplier) {
        if (isDispatch()) return supplier.get();
        FutureTask<T> task = new FutureTask<>(supplier::get);
        post(task);
        try { return task.get(); }
        catch (Exception e) { throw new IllegalStateException(e); }
    }

    public static void runModal(Window window) {
        while (window.isVisible()) {
            if (isDispatch()) {
                pump();
            } else {
                try { Thread.sleep(30); }
                catch (InterruptedException e) { return; }
            }
        }
    }

    public static int screenWidth() { return screenW; }
    public static int screenHeight() { return screenH; }

    static void resize(int w, int h, int left, int right) {
        synchronized (SCREEN) {
            screenW = w;
            screenH = h;
            marginLeft = left;
            marginRight = right;
            front = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
            back = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
        }
        repaint();
    }

    public static void show(Window window) {
        SHOWN.remove(window);
        SHOWN.add(window);
        everShown = true;
        repaint();
    }

    public static void hide(Window window) {
        SHOWN.remove(window);
        if (popup != null && popup.getParent() == window) popup = null;
        repaint();
    }

    public static void repaint() {
        if (DIRTY.getAndSet(true)) return;
        long wait = Math.max(1, painted + 16 - System.currentTimeMillis());
        CLOCK.schedule(() -> post(Desktop::render), wait, TimeUnit.MILLISECONDS);
    }

    private static float[] place(Window w, float base) {
        float fitAll = Math.min((float) screenW / w.getWidth(), (float) screenH / w.getHeight());
        float inside = Math.min((float) (screenW - marginLeft - marginRight) / w.getWidth(), (float) screenH / w.getHeight());
        boolean dialog = w instanceof fca.awt.Dialog;
        float scale = dialog ? Math.min(base > 0 ? Math.max(base, 1.5f) : 2.5f, fitAll * .95f) : Math.min(inside, 3f);
        float area = screenW - marginLeft - marginRight;
        float x = dialog ? (screenW - w.getWidth() * scale) / 2 : marginLeft + (area - w.getWidth() * scale) / 2;
        return new float[]{scale, Math.round(x), Math.round((screenH - w.getHeight() * scale) / 2)};
    }

    private static void render() {
        DIRTY.set(false);
        painted = System.currentTimeMillis();
        Bitmap canvas = back;
        if (canvas == null) return;
        canvas.eraseColor(0xff202124);
        PLACES.clear();
        float base = 0;
        for (Window w : SHOWN) {
            try {
                w.validate();
                if (w.getWidth() <= 0 || w.getHeight() <= 0) continue;
                float[] at = place(w, base);
                if (!(w instanceof fca.awt.Dialog)) base = at[0];
                PLACES.put(w, at);
                Graphics2D g = surface(canvas, at);
                g.clipRect(0, 0, w.getWidth(), w.getHeight());
                g.setColor(w.getForeground());
                g.setFont(w.getFont());
                w.paint(g);
                if (popup != null && popup.getParent() == w) {
                    popup.validate();
                    Graphics2D p = surface(canvas, at);
                    p.translate(popup.getX(), popup.getY());
                    popup.paint(p);
                }
            } catch (RuntimeException e) {
                Log.e("fca", "paint", e);
            }
        }
        synchronized (SCREEN) {
            back = front;
            front = canvas;
        }
        host.redraw();
    }

    private static Graphics2D surface(Bitmap bitmap, float[] at) {
        Graphics2D g = new Graphics2D(bitmap);
        AffineTransform t = AffineTransform.getTranslateInstance(at[1], at[2]);
        t.scale(at[0], at[0]);
        g.setTransform(t);
        return g;
    }

    public static Graphics graphics(Component c) {
        Window w = c instanceof Window ? (Window) c : fca.swing.SwingUtilities.getWindowAncestor(c);
        float[] at = w == null ? null : PLACES.get(w);
        if (at == null || front == null) return new Graphics2D(Bitmap.createBitmap(1, 1, Bitmap.Config.ARGB_8888));
        Graphics2D g = surface(front, at);
        int[] p = relative(c);
        g.translate(p[0], p[1]);
        g.clipRect(0, 0, c.getWidth(), c.getHeight());
        host.redraw();
        return g;
    }

    private static int[] relative(Component c) {
        int x = 0, y = 0;
        for (Component p = c; p != null && !(p instanceof Window); p = p.getParent()) {
            x += p.getX();
            y += p.getY();
        }
        return new int[]{x, y};
    }

    private static Window top() { return SHOWN.isEmpty() ? null : SHOWN.get(SHOWN.size() - 1); }

    public static Component focusOwner() { return focused; }
    public static void focus(Component c) {
        if (focused == c) return;
        Component old = focused;
        focused = c;
        if (old != null) old.fcaFocus(false);
        c.fcaFocus(true);
    }

    private static Component keyTarget(Window window) {
        if (focused != null && (focused == window || window.isAncestorOf(focused))) {
            for (Component c = focused; c != null; c = c.getParent()) if (c.fcaWantsKeys()) return c;
        }
        if (window.fcaWantsKeys()) return window;
        List<Component> open = new ArrayList<>();
        open.add(window);
        for (int i = 0; i < open.size(); i++) {
            Component c = open.get(i);
            if (c.isVisible() && c.fcaWantsKeys()) return c;
            if (c instanceof Container) for (Component child : ((Container) c).getComponents()) open.add(child);
        }
        return window;
    }

    static void key(int code, char character, boolean down, boolean repeat) {
        post(() -> {
            Window w = top();
            if (w == null) return;
            Component c = keyTarget(w);
            long now = System.currentTimeMillis();
            c.dispatchEvent(new KeyEvent(c, down ? KeyEvent.KEY_PRESSED : KeyEvent.KEY_RELEASED, now, 0, code, character));
            if (down && character != KeyEvent.CHAR_UNDEFINED) c.dispatchEvent(new KeyEvent(c, KeyEvent.KEY_TYPED, now, 0, 0, character));
        });
    }

    private static void mouse(int id, float x, float y, int button) {
        Component c = target;
        float[] at = PLACES.get(targetWindow);
        if (c == null || at == null) return;
        int[] origin = relative(c);
        int mx = (int) Math.floor((x - at[1]) / at[0]) - origin[0], my = (int) Math.floor((y - at[2]) / at[0]) - origin[1];
        int mask = button == MouseEvent.BUTTON1 ? InputEvent.BUTTON1_MASK | InputEvent.BUTTON1_DOWN_MASK
                : button == MouseEvent.BUTTON3 ? InputEvent.BUTTON3_MASK | InputEvent.BUTTON3_DOWN_MASK | InputEvent.META_MASK : 0;
        c.dispatchEvent(new MouseEvent(c, id, System.currentTimeMillis(), mask, mx, my, clicks, button == MouseEvent.BUTTON3, button));
    }

    static void touch(int action, float x, float y) {
        post(() -> {
            if (action == 0) down(x, y);
            else if (action == 1) move(x, y);
            else up(x, y);
        });
    }

    private static void down(float x, float y) {
        target = null;
        pressed = false;
        moved = false;
        spent = false;
        downX = x;
        downY = y;
        int current = ++gesture;
        if (popup != null) {
            Window w = (Window) popup.getParent();
            float[] at = PLACES.get(w);
            if (at != null) {
                int px = (int) ((x - at[1]) / at[0]) - popup.getX(), py = (int) ((y - at[2]) / at[0]) - popup.getY();
                if (popup.contains(px, py)) {
                    targetWindow = w;
                    target = wanting(popup.fcaDeepest(px, py));
                }
            }
            if (target == null) {
                closePopup();
                spent = true;
                return;
            }
        } else {
            for (int i = SHOWN.size() - 1; i >= 0; i--) {
                Window w = SHOWN.get(i);
                float[] at = PLACES.get(w);
                if (at == null) continue;
                int wx = (int) Math.floor((x - at[1]) / at[0]), wy = (int) Math.floor((y - at[2]) / at[0]);
                if (w.contains(wx, wy)) {
                    targetWindow = w;
                    if (w.getInsets().top > 0 && wy < w.getInsets().top) {
                        Component menu = w.fcaMenu();
                        if (menu != null && menu.getBounds().contains(wx, wy)) {
                            target = wanting(((Container) menu).fcaDeepest(wx - menu.getX(), wy - menu.getY()));
                            break;
                        }
                        if (wx >= w.getWidth() - 36) close(w);
                        spent = true;
                        return;
                    }
                    target = wanting(w.fcaDeepest(wx, wy));
                    break;
                }
                if (w instanceof fca.awt.Dialog && ((fca.awt.Dialog) w).isModal()) break;
            }
        }
        if (target == null) return;
        if (target.isFocusable() && target.fcaWantsKeys()) focus(target);
        long now = System.currentTimeMillis();
        clicks = now - lastClick < 350 ? clicks + 1 : 1;
        mouse(MouseEvent.MOUSE_ENTERED, x, y, 0);
        mouse(MouseEvent.MOUSE_MOVED, x, y, 0);
        if (Config.RIGHT_CLICK) {
            CLOCK.schedule(() -> post(() -> {
                if (current != gesture || pressed || moved || spent) return;
                spent = true;
                Component held = target;
                mouse(MouseEvent.MOUSE_PRESSED, downX, downY, MouseEvent.BUTTON3);
                target = held;
                mouse(MouseEvent.MOUSE_RELEASED, downX, downY, MouseEvent.BUTTON3);
                target = held;
                mouse(MouseEvent.MOUSE_CLICKED, downX, downY, MouseEvent.BUTTON3);
                host.vibrate();
            }), 500, TimeUnit.MILLISECONDS);
        } else {
            pressed = true;
            mouse(MouseEvent.MOUSE_PRESSED, x, y, MouseEvent.BUTTON1);
        }
        repaint();
    }

    private static Component wanting(Component c) {
        while (c != null && !c.fcaWantsMouse()) c = c.getParent();
        return c;
    }

    private static void move(float x, float y) {
        if (spent || target == null) return;
        if (!moved && Math.hypot(x - downX, y - downY) < 16) return;
        moved = true;
        if (!pressed) {
            pressed = true;
            mouse(MouseEvent.MOUSE_PRESSED, downX, downY, MouseEvent.BUTTON1);
        }
        mouse(MouseEvent.MOUSE_DRAGGED, x, y, MouseEvent.BUTTON1);
    }

    private static void up(float x, float y) {
        gesture++;
        if (spent || target == null) return;
        Component held = target;
        Window window = targetWindow;
        boolean click = !moved, first = !pressed;
        pressed = false;
        if (first) mouse(MouseEvent.MOUSE_PRESSED, x, y, MouseEvent.BUTTON1);
        if (click) lastClick = System.currentTimeMillis();
        int count = clicks;
        float[] at = PLACES.get(window);
        target = held;
        targetWindow = window;
        mouse(MouseEvent.MOUSE_RELEASED, x, y, MouseEvent.BUTTON1);
        if (at != null && click) {
            target = held;
            targetWindow = window;
            clicks = count;
            PLACES.putIfAbsent(window, at);
            mouse(MouseEvent.MOUSE_CLICKED, x, y, MouseEvent.BUTTON1);
        }
        if (at != null) {
            target = held;
            targetWindow = window;
            PLACES.putIfAbsent(window, at);
            mouse(MouseEvent.MOUSE_EXITED, x, y, 0);
        }
        repaint();
    }

    public static void openPopup(Component menu, Container content) {
        Window w = fca.swing.SwingUtilities.getWindowAncestor(menu);
        if (w == null) w = popup != null ? (Window) popup.getParent() : top();
        if (w == null) return;
        boolean nested = popup != null && popup.isAncestorOf(menu);
        int[] at = relative(menu);
        Dimension size = content.getPreferredSize();
        int x = nested ? at[0] + 20 : at[0], y = nested ? at[1] : at[1] + menu.getHeight();
        x = Math.max(0, Math.min(x, w.getWidth() - size.width));
        y = Math.max(0, Math.min(y, Math.max(0, w.getHeight() - size.height)));
        content.fcaSetParent(w);
        content.setBounds(x, y, size.width, size.height);
        content.validate();
        popup = content;
        repaint();
    }

    public static void closePopup() {
        popup = null;
        repaint();
    }

    private static void close(Window w) { w.dispatchEvent(new WindowEvent(w, WindowEvent.WINDOW_CLOSING)); }

    static void back() {
        post(() -> {
            if (popup != null) closePopup();
            else if (top() != null) close(top());
            else exit();
        });
    }

    public static void checkExit() {
        CLOCK.schedule(() -> post(() -> {
            if (everShown && SHOWN.isEmpty()) exit();
        }), 700, TimeUnit.MILLISECONDS);
    }

    public static void exit() { host.quit(); }

    public static void prompt(String text, boolean secret, boolean multiline, Consumer<String> done) {
        host.runOnUiThread(() -> {
            EditText field = new EditText(host);
            field.setText(text);
            field.setInputType(InputType.TYPE_CLASS_TEXT | (secret ? InputType.TYPE_TEXT_VARIATION_PASSWORD : 0)
                    | (multiline ? InputType.TYPE_TEXT_FLAG_MULTI_LINE : 0));
            new AlertDialog.Builder(host).setView(field)
                    .setPositiveButton(android.R.string.ok, (d, which) -> post(() -> done.accept(field.getText().toString())))
                    .setNegativeButton(android.R.string.cancel, null).show();
        });
    }
}
