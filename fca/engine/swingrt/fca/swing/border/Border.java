package fca.swing.border;

import fca.awt.Component;
import fca.awt.Graphics;
import fca.awt.Insets;

public interface Border {
    void paintBorder(Component c, Graphics g, int x, int y, int width, int height);
    Insets getBorderInsets(Component c);
    boolean isBorderOpaque();
}
