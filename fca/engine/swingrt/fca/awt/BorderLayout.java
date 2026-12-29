package fca.awt;

public class BorderLayout implements LayoutManager2, java.io.Serializable {
    public static final String NORTH = "North", SOUTH = "South", EAST = "East", WEST = "West", CENTER = "Center",
            PAGE_START = NORTH, PAGE_END = SOUTH, LINE_START = WEST, LINE_END = EAST, BEFORE_FIRST_LINE = NORTH,
            AFTER_LAST_LINE = SOUTH, BEFORE_LINE_BEGINS = WEST, AFTER_LINE_ENDS = EAST;
    private int hgap, vgap;
    private final java.util.Map<String, Component> slots = new java.util.HashMap<>();
    public BorderLayout() { }
    public BorderLayout(int hgap, int vgap) { this.hgap = hgap; this.vgap = vgap; }
    public void setHgap(int h) { hgap = h; }
    public void setVgap(int v) { vgap = v; }
    public void addLayoutComponent(Component c, Object constraints) { slots.put(constraints == null ? CENTER : constraints.toString(), c); }
    public void addLayoutComponent(String name, Component c) { addLayoutComponent(c, name); }
    public void removeLayoutComponent(Component c) { slots.values().removeIf(v -> v == c); }
    private Component at(String key) { Component c = slots.get(key); return c != null && c.isVisible() ? c : null; }
    public Dimension preferredLayoutSize(Container t) {
        int w = 0, h = 0;
        Component west = at(WEST), east = at(EAST), center = at(CENTER), north = at(NORTH), south = at(SOUTH);
        for (Component c : new Component[]{west, center, east}) {
            if (c == null) continue;
            Dimension d = c.getPreferredSize();
            w += d.width + (w > 0 ? hgap : 0);
            h = Math.max(h, d.height);
        }
        for (Component c : new Component[]{north, south}) {
            if (c == null) continue;
            Dimension d = c.getPreferredSize();
            w = Math.max(w, d.width);
            h += d.height + (h > 0 ? vgap : 0);
        }
        Insets i = t.getInsets();
        return new Dimension(w + i.left + i.right, h + i.top + i.bottom);
    }
    public void layoutContainer(Container t) {
        Insets i = t.getInsets();
        int top = i.top, bottom = t.getHeight() - i.bottom, left = i.left, right = t.getWidth() - i.right;
        Component c;
        if ((c = at(NORTH)) != null) {
            int h = c.getPreferredSize().height;
            c.setBounds(left, top, right - left, h);
            top += h + vgap;
        }
        if ((c = at(SOUTH)) != null) {
            int h = c.getPreferredSize().height;
            c.setBounds(left, bottom - h, right - left, h);
            bottom -= h + vgap;
        }
        if ((c = at(EAST)) != null) {
            int w = c.getPreferredSize().width;
            c.setBounds(right - w, top, w, bottom - top);
            right -= w + hgap;
        }
        if ((c = at(WEST)) != null) {
            int w = c.getPreferredSize().width;
            c.setBounds(left, top, w, bottom - top);
            left += w + hgap;
        }
        if ((c = at(CENTER)) != null) c.setBounds(left, top, Math.max(0, right - left), Math.max(0, bottom - top));
    }
    public Dimension minimumLayoutSize(Container t) { return preferredLayoutSize(t); }
    public Dimension maximumLayoutSize(Container t) { return new Dimension(32767, 32767); }
    public float getLayoutAlignmentX(Container t) { return .5f; }
    public float getLayoutAlignmentY(Container t) { return .5f; }
    public void invalidateLayout(Container t) { }
}
