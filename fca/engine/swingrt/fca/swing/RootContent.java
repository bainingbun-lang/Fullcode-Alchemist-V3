package fca.swing;

import fca.awt.*;

final class RootContent {
    static void layout(Window window, JMenuBar bar, Component content) {
        Insets i = window.getInsets();
        int w = window.getWidth() - i.left - i.right, top = i.top;
        if (bar != null) {
            int h = bar.getPreferredSize().height;
            bar.setBounds(i.left, top, w, h);
            top += h;
        }
        content.setBounds(i.left, top, Math.max(0, w), Math.max(0, window.getHeight() - top - i.bottom));
    }
    static Dimension size(Window window, JMenuBar bar, Component content) {
        Insets i = window.getInsets();
        Dimension d = content.getPreferredSize();
        if (bar != null) {
            Dimension m = bar.getPreferredSize();
            d = new Dimension(Math.max(d.width, m.width), d.height + m.height);
        }
        return new Dimension(d.width + i.left + i.right, d.height + i.top + i.bottom);
    }
}
