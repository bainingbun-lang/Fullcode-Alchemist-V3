package fca.awt;

public class CardLayout implements LayoutManager2 {
    private final java.util.Map<String, Component> named = new java.util.HashMap<>();
    private int hgap, vgap;
    private Component current;
    public CardLayout() { }
    public CardLayout(int hgap, int vgap) { this.hgap = hgap; this.vgap = vgap; }
    public void addLayoutComponent(Component c, Object constraints) {
        if (constraints != null) named.put(constraints.toString(), c);
        if (current == null) current = c;
        else c.setVisible(false);
    }
    public void addLayoutComponent(String name, Component c) { addLayoutComponent(c, name); }
    public void removeLayoutComponent(Component c) {
        named.values().removeIf(v -> v == c);
        if (current == c) current = null;
    }
    private void choose(Component c) {
        if (c == null) return;
        if (current != null) current.setVisible(false);
        current = c;
        c.setVisible(true);
        c.getParent().validate();
        c.requestFocusInWindow();
    }
    public void show(Container parent, String name) { choose(named.get(name)); }
    public void first(Container parent) { if (parent.getComponentCount() > 0) choose(parent.getComponent(0)); }
    public void last(Container parent) { if (parent.getComponentCount() > 0) choose(parent.getComponent(parent.getComponentCount() - 1)); }
    public void next(Container parent) { step(parent, 1); }
    public void previous(Container parent) { step(parent, -1); }
    private void step(Container parent, int by) {
        Component[] all = parent.getComponents();
        for (int i = 0; i < all.length; i++) {
            if (all[i] == current) { choose(all[(i + by + all.length) % all.length]); return; }
        }
    }
    public Dimension preferredLayoutSize(Container t) {
        int w = 0, h = 0;
        for (Component c : t.getComponents()) {
            Dimension d = c.getPreferredSize();
            w = Math.max(w, d.width);
            h = Math.max(h, d.height);
        }
        Insets i = t.getInsets();
        return new Dimension(w + i.left + i.right + 2 * hgap, h + i.top + i.bottom + 2 * vgap);
    }
    public Dimension minimumLayoutSize(Container t) { return preferredLayoutSize(t); }
    public Dimension maximumLayoutSize(Container t) { return new Dimension(32767, 32767); }
    public void layoutContainer(Container t) {
        Insets i = t.getInsets();
        for (Component c : t.getComponents()) {
            c.setBounds(i.left + hgap, i.top + vgap, t.getWidth() - i.left - i.right - 2 * hgap, t.getHeight() - i.top - i.bottom - 2 * vgap);
        }
    }
    public float getLayoutAlignmentX(Container t) { return .5f; }
    public float getLayoutAlignmentY(Container t) { return .5f; }
    public void invalidateLayout(Container t) { }
}
