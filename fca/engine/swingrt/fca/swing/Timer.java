package fca.swing;

import fca.awt.event.ActionEvent;
import fca.awt.event.ActionListener;
import fca.desktop.Desktop;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class Timer {
    private final List<ActionListener> listeners = new CopyOnWriteArrayList<>();
    private int delay, initial;
    private boolean repeats = true;
    private String command;
    private ScheduledFuture<?> task;
    private int generation;
    private final AtomicBoolean pending = new AtomicBoolean();
    public Timer(int delay, ActionListener listener) {
        this.delay = delay;
        initial = delay;
        if (listener != null) listeners.add(listener);
    }
    public void addActionListener(ActionListener l) { listeners.add(l); }
    public void removeActionListener(ActionListener l) { listeners.remove(l); }
    public synchronized void start() {
        if (task != null) return;
        int current = ++generation;
        pending.set(false);
        Runnable tick = () -> {
            if (!pending.compareAndSet(false, true)) return;
            Desktop.post(() -> fire(current));
        };
        task = repeats ? Desktop.clock().scheduleAtFixedRate(tick, initial, Math.max(1, delay), TimeUnit.MILLISECONDS)
                : Desktop.clock().schedule(tick, initial, TimeUnit.MILLISECONDS);
    }
    private void fire(int current) {
        pending.set(false);
        synchronized (this) {
            if (current != generation || task == null) return;
            if (!repeats) task = null;
        }
        ActionEvent e = new ActionEvent(this, ActionEvent.ACTION_PERFORMED, command);
        for (ActionListener l : listeners) l.actionPerformed(e);
    }
    public synchronized void stop() {
        if (task != null) task.cancel(false);
        task = null;
        generation++;
    }
    public synchronized void restart() { stop(); start(); }
    public synchronized boolean isRunning() { return task != null; }
    public int getDelay() { return delay; }
    public synchronized void setDelay(int value) {
        delay = value;
        if (task != null && repeats) {
            stop();
            int first = initial;
            initial = value;
            start();
            initial = first;
        }
    }
    public void setInitialDelay(int value) { initial = value; }
    public void setRepeats(boolean value) { repeats = value; }
    public boolean isRepeats() { return repeats; }
    public void setCoalesce(boolean value) { }
    public void setActionCommand(String value) { command = value; }
}
