package fca.swing.border;

import fca.awt.Component;
import fca.awt.Insets;

public class EmptyBorder extends AbstractBorder {
    protected final int top, left, bottom, right;
    public EmptyBorder(int top, int left, int bottom, int right) { this.top = top; this.left = left; this.bottom = bottom; this.right = right; }
    public EmptyBorder(Insets i) { this(i.top, i.left, i.bottom, i.right); }
    @Override public Insets getBorderInsets(Component c) { return new Insets(top, left, bottom, right); }
}
