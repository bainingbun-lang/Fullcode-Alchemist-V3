package fca.swing.border;

import fca.awt.Color;
import fca.awt.Component;
import fca.awt.Graphics;
import fca.awt.Insets;

public class LineBorder extends AbstractBorder {
    private final Color color;
    private final int thickness;
    private final boolean rounded;
    public LineBorder(Color color) { this(color, 1, false); }
    public LineBorder(Color color, int thickness) { this(color, thickness, false); }
    public LineBorder(Color color, int thickness, boolean rounded) { this.color = color; this.thickness = thickness; this.rounded = rounded; }
    @Override public void paintBorder(Component c, Graphics g, int x, int y, int w, int h) {
        g.setColor(color);
        for (int i = 0; i < thickness; i++) g.drawRect(x + i, y + i, w - 2 * i - 1, h - 2 * i - 1);
    }
    @Override public Insets getBorderInsets(Component c) { return new Insets(thickness, thickness, thickness, thickness); }
}
