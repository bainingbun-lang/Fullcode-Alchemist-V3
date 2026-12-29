package fca.swing;

import fca.awt.*;

final class GridLayoutColumn implements LayoutManager {
    public void addLayoutComponent(String name, Component c) { }
    public void removeLayoutComponent(Component c) { }
    public Dimension preferredLayoutSize(Container t) {
        int w = 0, h = 2;
        for (Component c : t.getComponents()) {
            Dimension d = c.getPreferredSize();
            w = Math.max(w, d.width);
            h += d.height;
        }
        return new Dimension(w + 2, h);
    }
    public Dimension minimumLayoutSize(Container t) { return preferredLayoutSize(t); }
    public void layoutContainer(Container t) {
        int y = 1;
        for (Component c : t.getComponents()) {
            int h = c.getPreferredSize().height;
            c.setBounds(1, y, t.getWidth() - 2, h);
            y += h;
        }
    }
}
