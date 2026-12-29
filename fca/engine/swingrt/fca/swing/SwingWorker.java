package fca.swing;

import fca.desktop.Desktop;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.FutureTask;
import java.util.concurrent.RunnableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public abstract class SwingWorker<T, V> implements RunnableFuture<T> {
    private final FutureTask<T> task = new FutureTask<T>(this::doInBackground) {
        @Override protected void done() { Desktop.post(SwingWorker.this::done); }
    };
    protected abstract T doInBackground() throws Exception;
    protected void done() { }
    protected void process(List<V> chunks) { }
    @SafeVarargs protected final void publish(V... chunks) {
        List<V> copy = new ArrayList<>(Arrays.asList(chunks));
        Desktop.post(() -> process(copy));
    }
    public final void execute() { new Thread(task, "SwingWorker").start(); }
    public final void run() { task.run(); }
    public boolean cancel(boolean interrupt) { return task.cancel(interrupt); }
    public boolean isCancelled() { return task.isCancelled(); }
    public boolean isDone() { return task.isDone(); }
    public T get() throws InterruptedException, ExecutionException { return task.get(); }
    public T get(long time, TimeUnit unit) throws InterruptedException, ExecutionException, TimeoutException { return task.get(time, unit); }
}
