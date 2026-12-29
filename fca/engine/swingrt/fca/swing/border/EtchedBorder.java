package fca.swing.border;

import fca.awt.Color;
import fca.awt.Component;
import fca.awt.Graphics;
import fca.awt.Insets;

public class EtchedBorder extends AbstractBorder {
    public static final int RAISED = 0, LOWERED = 1;
    private final int type;
    public EtchedBorder() { this(LOWERED); }
    public EtchedBorder(int type) { this.type = type; }
    @Override public void paintBorder(Component c, Graphics g, int x, int y, int w, int h) {
        g.setColor(type == LOWERED ? Color.gray : Color.white);
        g.drawRect(x, y, w - 2, h - 2);
        g.setColor(type == LOWERED ? Color.white : Color.gray);
        g.drawRect(x + 1, y + 1, w - 2, h - 2);
    }
    @Override public Insets getBorderInsets(Component c) { return new Insets(2, 2, 2, 2); }
}
