package fca.desktop;

import android.app.Activity;
import android.app.AlertDialog;
import android.os.Bundle;
import android.util.Log;
import android.view.HapticFeedbackConstants;
import android.view.KeyEvent;
import android.view.View;
import android.view.WindowManager;
import java.lang.reflect.Method;

public class Host extends Activity {
    private Screen screen;
    private static boolean launched;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        Env.init(getFilesDir());
        getWindow().getDecorView().setBackgroundColor(0xff202124);
        immerse();
        screen = new Screen(this);
        setContentView(screen);
        screen.requestFocus();
        Desktop.start(this);
        screen.post(this::choose);
    }

    private void choose() {
        if (launched) return;
        launched = true;
        if (Config.MAINS.length == 1) {
            launch(Config.MAINS[0]);
            return;
        }
        String[] names = new String[Config.MAINS.length];
        for (int i = 0; i < names.length; i++) names[i] = Config.MAINS[i].substring(Config.MAINS[i].lastIndexOf('.') + 1);
        new AlertDialog.Builder(this).setCancelable(false).setItems(names, (d, which) -> launch(Config.MAINS[which])).show();
    }

    private void launch(String name) {
        new Thread(null, () -> {
            try {
                Disk.unpack(Env.files());
                Method main = Class.forName(name).getDeclaredMethod("main", String[].class);
                main.setAccessible(true);
                main.invoke(null, (Object) new String[0]);
            } catch (Throwable e) {
                Throwable cause = e.getCause() != null ? e.getCause() : e;
                Log.e("fca", "main", cause);
                runOnUiThread(() -> new AlertDialog.Builder(this).setMessage(String.valueOf(cause)).show());
            }
        }, "main", 16 << 20).start();
    }

    @Override protected void onStart() {
        super.onStart();
        fca.sound.sampled.Output.suspend(false);
    }

    @Override protected void onStop() {
        fca.sound.sampled.Output.suspend(true);
        super.onStop();
    }

    void redraw() { screen.postInvalidate(); }
    void vibrate() { screen.post(() -> screen.performHapticFeedback(HapticFeedbackConstants.LONG_PRESS)); }
    void quit() {
        runOnUiThread(() -> {
            finishAndRemoveTask();
            screen.postDelayed(() -> android.os.Process.killProcess(android.os.Process.myPid()), 300);
        });
    }

    @Override public void onWindowFocusChanged(boolean focus) {
        super.onWindowFocusChanged(focus);
        if (focus) immerse();
    }

    private void immerse() {
            getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                    | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN);
    }

    private static int virtualKey(int code) {
        if (code >= KeyEvent.KEYCODE_A && code <= KeyEvent.KEYCODE_Z) return 'A' + code - KeyEvent.KEYCODE_A;
        if (code >= KeyEvent.KEYCODE_0 && code <= KeyEvent.KEYCODE_9) return '0' + code - KeyEvent.KEYCODE_0;
        switch (code) {
            case KeyEvent.KEYCODE_DPAD_LEFT: return 37;
            case KeyEvent.KEYCODE_DPAD_UP: return 38;
            case KeyEvent.KEYCODE_DPAD_RIGHT: return 39;
            case KeyEvent.KEYCODE_DPAD_DOWN: return 40;
            case KeyEvent.KEYCODE_SPACE:
            case KeyEvent.KEYCODE_BUTTON_A: return 32;
            case KeyEvent.KEYCODE_ENTER:
            case KeyEvent.KEYCODE_DPAD_CENTER:
            case KeyEvent.KEYCODE_BUTTON_START: return '\n';
            case KeyEvent.KEYCODE_ESCAPE: return 27;
            case KeyEvent.KEYCODE_DEL: return '\b';
            case KeyEvent.KEYCODE_SHIFT_LEFT:
            case KeyEvent.KEYCODE_SHIFT_RIGHT: return 16;
            case KeyEvent.KEYCODE_CTRL_LEFT:
            case KeyEvent.KEYCODE_CTRL_RIGHT: return 17;
            default: return 0;
        }
    }

    @Override public boolean dispatchKeyEvent(KeyEvent e) {
        if (e.getKeyCode() == KeyEvent.KEYCODE_BACK) {
            if (e.getAction() == KeyEvent.ACTION_UP) Desktop.back();
            return true;
        }
        int code = virtualKey(e.getKeyCode());
        if (code == 0) return super.dispatchKeyEvent(e);
        int typed = e.getUnicodeChar();
        Desktop.key(code, typed > 0 ? (char) typed : Screen.character(code), e.getAction() == KeyEvent.ACTION_DOWN, e.getRepeatCount() > 0);
        return true;
    }
}
