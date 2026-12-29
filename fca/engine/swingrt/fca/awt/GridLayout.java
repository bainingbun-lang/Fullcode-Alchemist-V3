package fca.awt;

public class GridLayout implements LayoutManager, java.io.Serializable {
    private int rows, cols, hgap, vgap;
    public GridLayout() { this(1, 0, 0, 0); }
    public GridLayout(int rows, int cols) { this(rows, cols, 0, 0); }
    public GridLayout(int rows, int cols, int hgap, int vgap) { this.rows = rows; this.cols = cols; this.hgap = hgap; this.vgap = vgap; }
    public void setHgap(int h) { hgap = h; }
    public void setVgap(int v) { vgap = v; }
    public void setRows(int r) { rows = r; }
    public void setColumns(int c) { cols = c; }
    public void addLayoutComponent(String name, Component c) { }
    public void removeLayoutComponent(Component c) { }
    private int[] shape(int n) {
        int r = rows, c = cols;
        if (r > 0) c = (n + r - 1) / r;
        else r = (n + c - 1) / Math.max(1, c);
        return new int[]{Math.max(1, r), Math.max(1, c)};
    }
    public Dimension preferredLayoutSize(Container t) {
        int[] s = shape(t.getComponentCount());
        int w = 0, h = 0;
        for (Component c : t.getComponents()) {
            Dimension d = c.getPreferredSize();
            w = Math.max(w, d.width);
            h = Math.max(h, d.height);
        }
        Insets i = t.getInsets();
        return new Dimension(i.left + i.right + s[1] * w + (s[1] - 1) * hgap, i.top + i.bottom + s[0] * h + (s[0] - 1) * vgap);
    }
    public Dimension minimumLayoutSize(Container t) { return preferredLayoutSize(t); }
    public void layoutContainer(Container t) {
        int n = t.getComponentCount();
        if (n == 0) return;
        int[] s = shape(n);
        Insets i = t.getInsets();
        int w = Math.max(0, (t.getWidth() - i.left - i.right - (s[1] - 1) * hgap) / s[1]);
        int h = Math.max(0, (t.getHeight() - i.top - i.bottom - (s[0] - 1) * vgap) / s[0]);
        int left = i.left + Math.max(0, t.getWidth() - i.left - i.right - (s[1] * w + (s[1] - 1) * hgap)) / 2;
        int top = i.top + Math.max(0, t.getHeight() - i.top - i.bottom - (s[0] * h + (s[0] - 1) * vgap)) / 2;
        for (int k = 0; k < n; k++) t.getComponent(k).setBounds(left + (k % s[1]) * (w + hgap), top + (k / s[1]) * (h + vgap), w, h);
    }
}
