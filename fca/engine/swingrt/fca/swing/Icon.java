package fca.swing;

import fca.awt.Component;
import fca.awt.Graphics;

public interface Icon {
    void paintIcon(Component c, Graphics g, int x, int y);
    int getIconWidth();
    int getIconHeight();
}
