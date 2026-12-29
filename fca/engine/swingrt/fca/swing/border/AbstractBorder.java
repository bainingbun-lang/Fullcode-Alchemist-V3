package fca.swing.border;

import fca.awt.Component;
import fca.awt.Graphics;
import fca.awt.Insets;

public abstract class AbstractBorder implements Border {
    public void paintBorder(Component c, Graphics g, int x, int y, int width, int height) { }
    public Insets getBorderInsets(Component c) { return new Insets(0, 0, 0, 0); }
    public boolean isBorderOpaque() { return false; }
}
