package fca.swing.border;

import fca.awt.Component;
import fca.awt.Graphics;
import fca.awt.Insets;

public class CompoundBorder extends AbstractBorder {
    private final Border outside, inside;
    public CompoundBorder(Border outside, Border inside) { this.outside = outside; this.inside = inside; }
    @Override public void paintBorder(Component c, Graphics g, int x, int y, int w, int h) {
        Insets i = new Insets(0, 0, 0, 0);
        if (outside != null) {
            outside.paintBorder(c, g, x, y, w, h);
            i = outside.getBorderInsets(c);
        }
        if (inside != null) inside.paintBorder(c, g, x + i.left, y + i.top, w - i.left - i.right, h - i.top - i.bottom);
    }
    @Override public Insets getBorderInsets(Component c) {
        Insets a = outside == null ? new Insets(0, 0, 0, 0) : outside.getBorderInsets(c);
        Insets b = inside == null ? new Insets(0, 0, 0, 0) : inside.getBorderInsets(c);
        return new Insets(a.top + b.top, a.left + b.left, a.bottom + b.bottom, a.right + b.right);
    }
}
