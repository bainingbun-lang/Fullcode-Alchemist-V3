package fca.awt;

import java.util.ArrayList;
import java.util.List;

public class FlowLayout implements LayoutManager, java.io.Serializable {
    public static final int LEFT = 0, CENTER = 1, RIGHT = 2, LEADING = 3, TRAILING = 4;
    private int align, hgap, vgap;
    public FlowLayout() { this(CENTER, 5, 5); }
    public FlowLayout(int align) { this(align, 5, 5); }
    public FlowLayout(int align, int hgap, int vgap) { this.align = align; this.hgap = hgap; this.vgap = vgap; }
    public void setHgap(int h) { hgap = h; }
    public void setVgap(int v) { vgap = v; }
    public void setAlignment(int a) { align = a; }
    public void addLayoutComponent(String name, Component c) { }
    public void removeLayoutComponent(Component c) { }
    public Dimension preferredLayoutSize(Container t) {
        int w = 0, h = 0;
        for (Component c : t.getComponents()) {
            if (!c.isVisible()) continue;
            Dimension d = c.getPreferredSize();
            w += d.width + (w > 0 ? hgap : 0);
            h = Math.max(h, d.height);
        }
        Insets i = t.getInsets();
        return new Dimension(w + i.left + i.right + 2 * hgap, h + i.top + i.bottom + 2 * vgap);
    }
    public Dimension minimumLayoutSize(Container t) { return preferredLayoutSize(t); }
    public void layoutContainer(Container t) {
        Insets i = t.getInsets();
        int max = t.getWidth() - i.left - i.right - 2 * hgap;
        List<Component> row = new ArrayList<>();
        int width = 0, height = 0, y = i.top + vgap;
        for (Component c : t.getComponents()) {
            if (!c.isVisible()) continue;
            Dimension d = c.getPreferredSize();
            c.setSize(d.width, d.height);
            if (!row.isEmpty() && width + hgap + d.width > max) {
                place(row, i.left + hgap, y, max - width, height);
                y += height + vgap;
                row.clear();
                width = 0;
                height = 0;
            }
            width += d.width + (row.isEmpty() ? 0 : hgap);
            height = Math.max(height, d.height);
            row.add(c);
        }
        place(row, i.left + hgap, y, max - width, height);
    }
    private void place(List<Component> row, int x, int y, int free, int height) {
        if (align == CENTER) x += free / 2;
        else if (align == RIGHT || align == TRAILING) x += free;
        for (Component c : row) {
            c.setLocation(x, y + (height - c.getHeight()) / 2);
            x += c.getWidth() + hgap;
        }
    }
}
