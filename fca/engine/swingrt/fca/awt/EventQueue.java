package fca.awt;

import fca.desktop.Desktop;
import java.lang.reflect.InvocationTargetException;

public class EventQueue {
    public static void invokeLater(Runnable r) { Desktop.post(r); }
    public static void invokeAndWait(Runnable r) throws InterruptedException, InvocationTargetException { Desktop.postAndWait(r); }
    public static boolean isDispatchThread() { return Desktop.isDispatch(); }
}
