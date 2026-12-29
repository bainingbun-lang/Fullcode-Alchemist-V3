package fca.awt;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class GridBagLayout implements LayoutManager2, java.io.Serializable {
    private final Map<Component, GridBagConstraints> constraints = new HashMap<>();
    public GridBagLayout() { }
    public void setConstraints(Component c, GridBagConstraints g) { constraints.put(c, (GridBagConstraints) g.clone()); }
    public void addLayoutComponent(Component c, Object g) {
        if (g instanceof GridBagConstraints) setConstraints(c, (GridBagConstraints) g);
    }
    public void addLayoutComponent(String name, Component c) { }
    public void removeLayoutComponent(Component c) { constraints.remove(c); }

    private static final class Cell {
        Component c;
        GridBagConstraints g;
        Dimension d;
        int x, y, w, h;
    }

    private static final class Grid {
        final List<Cell> cells = new ArrayList<>();
        int[] widths, heights;
        double[] weightx, weighty;
    }

    private Grid grid(Container t) {
        Grid grid = new Grid();
        int curX = 0, curY = 0, cols = 0, rows = 0;
        for (Component c : t.getComponents()) {
            if (!c.isVisible()) continue;
            Cell cell = new Cell();
            cell.c = c;
            cell.g = constraints.containsKey(c) ? constraints.get(c) : new GridBagConstraints();
            cell.d = c.getPreferredSize();
            cell.x = cell.g.gridx >= 0 ? cell.g.gridx : cell.g.gridy >= 0 && cell.g.gridy != curY ? 0 : curX;
            cell.y = cell.g.gridy >= 0 ? cell.g.gridy : curY;
            cell.w = Math.max(1, cell.g.gridwidth);
            cell.h = Math.max(1, cell.g.gridheight);
            grid.cells.add(cell);
            curX = cell.x + cell.w;
            curY = cell.y;
            if (cell.g.gridwidth == GridBagConstraints.REMAINDER) {
                curX = 0;
                curY = cell.y + cell.h;
            }
            cols = Math.max(cols, cell.x + cell.w);
            rows = Math.max(rows, cell.y + cell.h);
        }
        for (Cell cell : grid.cells) {
            if (cell.g.gridwidth == GridBagConstraints.REMAINDER) cell.w = Math.max(1, cols - cell.x);
            if (cell.g.gridheight == GridBagConstraints.REMAINDER) cell.h = Math.max(1, rows - cell.y);
        }
        grid.widths = new int[cols];
        grid.heights = new int[rows];
        grid.weightx = new double[cols];
        grid.weighty = new double[rows];
        for (int pass = 1; pass <= 2; pass++) {
            for (Cell cell : grid.cells) {
                if ((cell.w == 1) == (pass == 1)) {
                    spread(grid.widths, cell.x, cell.w, cell.d.width + cell.g.ipadx + cell.g.insets.left + cell.g.insets.right);
                    weigh(grid.weightx, cell.x, cell.w, cell.g.weightx);
                }
                if ((cell.h == 1) == (pass == 1)) {
                    spread(grid.heights, cell.y, cell.h, cell.d.height + cell.g.ipady + cell.g.insets.top + cell.g.insets.bottom);
                    weigh(grid.weighty, cell.y, cell.h, cell.g.weighty);
                }
            }
        }
        return grid;
    }

    private static void spread(int[] sizes, int from, int span, int need) {
        int have = 0;
        for (int i = from; i < from + span; i++) have += sizes[i];
        if (need > have) sizes[from + span - 1] += need - have;
    }

    private static void weigh(double[] weights, int from, int span, double weight) {
        double have = 0;
        for (int i = from; i < from + span; i++) have += weights[i];
        if (weight > have) weights[from + span - 1] += weight - have;
    }

    private static int[] starts(int[] sizes, double[] weights, int origin, int available) {
        int total = 0;
        double sum = 0;
        for (int s : sizes) total += s;
        for (double w : weights) sum += w;
        int extra = available - total;
        int[] starts = new int[sizes.length + 1];
        starts[0] = sum == 0 ? origin + Math.max(0, extra) / 2 : origin;
        for (int i = 0; i < sizes.length; i++) {
            int size = sizes[i] + (sum > 0 ? (int) (extra * weights[i] / sum) : 0);
            starts[i + 1] = starts[i] + Math.max(0, size);
        }
        return starts;
    }

    public void layoutContainer(Container t) {
        Grid grid = grid(t);
        Insets i = t.getInsets();
        int[] xs = starts(grid.widths, grid.weightx, i.left, t.getWidth() - i.left - i.right);
        int[] ys = starts(grid.heights, grid.weighty, i.top, t.getHeight() - i.top - i.bottom);
        for (Cell cell : grid.cells) {
            GridBagConstraints g = cell.g;
            int left = xs[cell.x] + g.insets.left, top = ys[cell.y] + g.insets.top;
            int aw = xs[cell.x + cell.w] - xs[cell.x] - g.insets.left - g.insets.right;
            int ah = ys[cell.y + cell.h] - ys[cell.y] - g.insets.top - g.insets.bottom;
            int w = g.fill == GridBagConstraints.BOTH || g.fill == GridBagConstraints.HORIZONTAL ? aw : Math.min(aw, cell.d.width + g.ipadx);
            int h = g.fill == GridBagConstraints.BOTH || g.fill == GridBagConstraints.VERTICAL ? ah : Math.min(ah, cell.d.height + g.ipady);
            int a = g.anchor;
            boolean west = a == 16 || a == 17 || a == 18 || a == 21 || a == 23 || a == 25;
            boolean east = a == 12 || a == 13 || a == 14 || a == 22 || a == 24 || a == 26;
            boolean north = a == 11 || a == 12 || a == 18 || a == 19 || a == 23 || a == 24;
            boolean south = a == 14 || a == 15 || a == 16 || a == 20 || a == 25 || a == 26;
            int x = west ? left : east ? left + aw - w : left + (aw - w) / 2;
            int y = north ? top : south ? top + ah - h : top + (ah - h) / 2;
            cell.c.setBounds(x, y, Math.max(0, w), Math.max(0, h));
        }
    }

    public Dimension preferredLayoutSize(Container t) {
        Grid grid = grid(t);
        Insets i = t.getInsets();
        int w = i.left + i.right, h = i.top + i.bottom;
        for (int s : grid.widths) w += s;
        for (int s : grid.heights) h += s;
        return new Dimension(w, h);
    }
    public Dimension minimumLayoutSize(Container t) { return preferredLayoutSize(t); }
    public Dimension maximumLayoutSize(Container t) { return new Dimension(32767, 32767); }
    public float getLayoutAlignmentX(Container t) { return .5f; }
    public float getLayoutAlignmentY(Container t) { return .5f; }
    public void invalidateLayout(Container t) { }
}
