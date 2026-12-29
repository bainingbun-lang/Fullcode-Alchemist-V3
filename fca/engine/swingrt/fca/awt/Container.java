package fca.awt;

import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

public class Container extends Component {
    private final List<Component> children = new CopyOnWriteArrayList<>();
    private LayoutManager layout;

    public void setLayout(LayoutManager manager) { layout = manager; revalidate(); }
    public LayoutManager getLayout() { return layout; }
    public Component add(Component c) { addImpl(c, null, -1); return c; }
    public Component add(Component c, int index) { addImpl(c, null, index); return c; }
    public void add(Component c, Object constraints) { addImpl(c, constraints, -1); }
    public void add(Component c, Object constraints, int index) { addImpl(c, constraints, index); }
    public Component add(String name, Component c) { addImpl(c, name, -1); return c; }
    protected void addImpl(Component c, Object constraints, int index) {
        if (c.parent != null) c.parent.remove(c);
        if (index < 0 || index > children.size()) children.add(c);
        else children.add(index, c);
        c.parent = this;
        if (layout instanceof LayoutManager2) ((LayoutManager2) layout).addLayoutComponent(c, constraints);
        else if (layout != null && constraints instanceof String) layout.addLayoutComponent((String) constraints, c);
        revalidate();
    }
    public void remove(Component c) {
        if (children.remove(c)) {
            if (layout != null) layout.removeLayoutComponent(c);
            c.parent = null;
            revalidate();
        }
    }
    public void remove(int index) { remove(children.get(index)); }
    public void removeAll() { for (Component c : children) remove(c); }
    public int getComponentCount() { return children.size(); }
    public Component getComponent(int i) { return children.get(i); }
    public Component[] getComponents() { return children.toArray(new Component[0]); }
    public Insets getInsets() { return new Insets(0, 0, 0, 0); }
    public boolean isAncestorOf(Component c) {
        for (Container p = c.getParent(); p != null; p = p.getParent()) if (p == this) return true;
        return false;
    }
    @Override public void doLayout() { if (layout != null) layout.layoutContainer(this); }
    @Override public void validate() {
        doLayout();
        for (Component c : children) if (c instanceof Container && c.visible) c.validate();
    }
    @Override protected Dimension computeSize() {
        if (layout != null) return layout.preferredLayoutSize(this);
        Insets i = getInsets();
        int w = 0, h = 0;
        for (Component c : children) { w = Math.max(w, c.x + c.width); h = Math.max(h, c.y + c.height); }
        return new Dimension(Math.max(width, w + i.left + i.right), Math.max(height, h + i.top + i.bottom));
    }
    @Override public void paint(Graphics g) { paintComponents(g); }
    public void paintComponents(Graphics g) {
        Component[] all = getComponents();
        for (int i = all.length - 1; i >= 0; i--) {
            Component c = all[i];
            if (!c.visible || c.width <= 0 || c.height <= 0) continue;
            Graphics child = g.create(c.x, c.y, c.width, c.height);
            child.setColor(c.getForeground());
            child.setFont(c.getFont());
            try { c.paint(child); }
            catch (RuntimeException e) { android.util.Log.e("fca", "paint " + c.getClass().getName(), e); }
        }
    }
    public Component getComponentAt(int px, int py) {
        for (Component c : children) if (c.visible && c.contains(px - c.x, py - c.y)) return c;
        return contains(px, py) ? this : null;
    }
    public Component fcaDeepest(int px, int py) {
        for (Component c : children) {
            if (!c.visible || !c.contains(px - c.x, py - c.y)) continue;
            return c instanceof Container ? ((Container) c).fcaDeepest(px - c.x, py - c.y) : c;
        }
        return this;
    }
}
