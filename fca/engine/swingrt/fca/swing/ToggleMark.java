package fca.swing;

import fca.awt.*;

final class ToggleMark {
    static void paint(Component c, Graphics g, boolean round, boolean selected) {
        int y = c.getHeight() / 2 - 7;
        g.setColor(Color.white);
        if (round) g.fillOval(2, y, 14, 14);
        else g.fillRect(2, y, 14, 14);
        g.setColor(Color.darkGray);
        if (round) g.drawOval(2, y, 14, 14);
        else g.drawRect(2, y, 14, 14);
        if (!selected) return;
        if (round) g.fillOval(5, y + 3, 8, 8);
        else g.fillRect(5, y + 3, 9, 9);
    }
}
