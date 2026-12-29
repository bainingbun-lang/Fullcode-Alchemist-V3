package fca.swing;

import fca.awt.*;
import fca.desktop.Desktop;
import java.lang.reflect.InvocationTargetException;

public class SwingUtilities implements SwingConstants {
    public static void invokeLater(Runnable r) { Desktop.post(r); }
    public static void invokeAndWait(Runnable r) throws InterruptedException, InvocationTargetException { Desktop.postAndWait(r); }
    public static boolean isEventDispatchThread() { return Desktop.isDispatch(); }
    public static Window windowForComponent(Component c) { return getWindowAncestor(c); }
    public static Window getWindowAncestor(Component c) {
        for (Container p = c.getParent(); p != null; p = p.getParent()) if (p instanceof Window) return (Window) p;
        return null;
    }
    public static Component getRoot(Component c) { return c instanceof Window ? c : getWindowAncestor(c); }
    public static void updateComponentTreeUI(Component c) { c.repaint(); }
    public static boolean isLeftMouseButton(fca.awt.event.MouseEvent e) { return e.getButton() == 1; }
    public static boolean isRightMouseButton(fca.awt.event.MouseEvent e) { return e.getButton() == 3; }
    public static boolean isMiddleMouseButton(fca.awt.event.MouseEvent e) { return e.getButton() == 2; }
    public static Point convertPoint(Component from, int x, int y, Component to) {
        Point a = from.getLocationOnScreen(), b = to.getLocationOnScreen();
        return new Point(x + a.x - b.x, y + a.y - b.y);
    }
}
