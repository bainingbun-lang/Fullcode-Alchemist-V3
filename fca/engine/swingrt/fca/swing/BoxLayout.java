package fca.swing;

import fca.awt.*;

public class BoxLayout implements LayoutManager2 {
    public static final int X_AXIS = 0, Y_AXIS = 1, LINE_AXIS = 2, PAGE_AXIS = 3;
    private final boolean horizontal;
    public BoxLayout(Container target, int axis) { horizontal = axis == X_AXIS || axis == LINE_AXIS; }
    public void addLayoutComponent(Component c, Object constraints) { }
    public void addLayoutComponent(String name, Component c) { }
    public void removeLayoutComponent(Component c) { }
    public Dimension preferredLayoutSize(Container t) {
        int main = 0, cross = 0;
        for (Component c : t.getComponents()) {
            if (!c.isVisible()) continue;
            Dimension d = c.getPreferredSize();
            main += horizontal ? d.width : d.height;
            cross = Math.max(cross, horizontal ? d.height : d.width);
        }
        Insets i = t.getInsets();
        return horizontal ? new Dimension(main + i.left + i.right, cross + i.top + i.bottom)
                : new Dimension(cross + i.left + i.right, main + i.top + i.bottom);
    }
    public Dimension minimumLayoutSize(Container t) { return preferredLayoutSize(t); }
    public Dimension maximumLayoutSize(Container t) { return new Dimension(32767, 32767); }
    public void layoutContainer(Container t) {
        Insets i = t.getInsets();
        Dimension need = preferredLayoutSize(t);
        int extra = horizontal ? t.getWidth() - need.width : t.getHeight() - need.height;
        int greedy = 0;
        for (Component c : t.getComponents()) {
            Dimension max = c.getMaximumSize(), pref = c.getPreferredSize();
            if (c.isVisible() && (horizontal ? max.width - pref.width : max.height - pref.height) > 10000) greedy++;
        }
        int at = horizontal ? i.left : i.top;
        int cross = horizontal ? t.getHeight() - i.top - i.bottom : t.getWidth() - i.left - i.right;
        for (Component c : t.getComponents()) {
            if (!c.isVisible()) continue;
            Dimension pref = c.getPreferredSize(), max = c.getMaximumSize();
            int main = horizontal ? pref.width : pref.height;
            if (greedy > 0 && extra > 0 && (horizontal ? max.width : max.height) - main > 10000) main += extra / greedy;
            int size = Math.min(cross, horizontal ? max.height : max.width);
            float align = horizontal ? c.getAlignmentY() : c.getAlignmentX();
            int offset = Math.round((cross - size) * align);
            if (horizontal) c.setBounds(at, i.top + offset, main, size);
            else c.setBounds(i.left + offset, at, size, main);
            at += main;
        }
    }
    public float getLayoutAlignmentX(Container t) { return .5f; }
    public float getLayoutAlignmentY(Container t) { return .5f; }
    public void invalidateLayout(Container t) { }
}
