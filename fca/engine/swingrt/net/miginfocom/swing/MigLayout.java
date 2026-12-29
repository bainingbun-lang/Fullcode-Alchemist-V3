package net.miginfocom.swing;

import fca.awt.Component;
import fca.awt.Container;
import fca.awt.Dimension;
import fca.awt.Insets;
import fca.awt.LayoutManager2;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class MigLayout implements LayoutManager2 {
    private static final int GAP = 7;
    private final Map<Component, String> constraints = new HashMap<>();
    private int wrapAfter;
    public MigLayout() { }
    public MigLayout(String layout) {
        Matcher m = Pattern.compile("wrap\\s+(\\d+)").matcher(layout);
        if (m.find()) wrapAfter = Integer.parseInt(m.group(1));
    }
    public MigLayout(String layout, String columns) { this(layout); }
    public MigLayout(String layout, String columns, String rows) { this(layout); }
    public void addLayoutComponent(Component c, Object o) { if (o != null) constraints.put(c, o.toString().toLowerCase()); }
    public void addLayoutComponent(String name, Component c) { addLayoutComponent(c, name); }
    public void removeLayoutComponent(Component c) { constraints.remove(c); }

    private static final class Cell {
        final List<Component> parts = new ArrayList<>();
        int x, y, span = 1;
    }

    private static int number(String text, String pattern, int missing) {
        Matcher m = Pattern.compile(pattern).matcher(text);
        return m.find() ? Integer.parseInt(m.group(1)) : missing;
    }

    private List<Cell> cells(Container t) {
        List<Cell> cells = new ArrayList<>();
        int x = 0, y = 0, split = 0, inRow = 0;
        Cell open = null;
        for (Component c : t.getComponents()) {
            if (!c.isVisible()) continue;
            String o = constraints.getOrDefault(c, "");
            Matcher at = Pattern.compile("cell\\s+(\\d+)\\s+(\\d+)").matcher(o);
            Cell cell;
            if (split > 0 && open != null) {
                cell = open;
                split--;
                cell.parts.add(c);
            } else {
                cell = new Cell();
                if (at.find()) {
                    cell.x = Integer.parseInt(at.group(1));
                    cell.y = Integer.parseInt(at.group(2));
                    x = cell.x;
                    y = cell.y;
                } else {
                    cell.x = x;
                    cell.y = y;
                }
                cell.span = number(o, "span\\s+(\\d+)", 1);
                cell.parts.add(c);
                cells.add(cell);
                split = number(o, "split\\s+(\\d+)", 1) - 1;
                open = cell;
                x += cell.span;
                inRow++;
            }
            if (split == 0 && (o.matches(".*\\bwrap\\b.*") || wrapAfter > 0 && inRow >= wrapAfter)) {
                x = 0;
                y++;
                inRow = 0;
            }
        }
        return cells;
    }

    private static Dimension size(Cell cell) {
        Dimension total = new Dimension();
        for (Component c : cell.parts) {
            Dimension d = c.getPreferredSize();
            total.width += d.width + (total.width > 0 ? GAP : 0);
            total.height = Math.max(total.height, d.height);
        }
        return total;
    }

    private int[][] tracks(List<Cell> cells) {
        int cols = 0, rows = 0;
        for (Cell cell : cells) {
            cols = Math.max(cols, cell.x + cell.span);
            rows = Math.max(rows, cell.y + 1);
        }
        int[] widths = new int[cols], heights = new int[rows];
        for (Cell cell : cells) {
            Dimension d = size(cell);
            if (cell.span == 1) widths[cell.x] = Math.max(widths[cell.x], d.width);
            heights[cell.y] = Math.max(heights[cell.y], d.height);
        }
        return new int[][]{widths, heights};
    }

    private static int offset(int[] sizes, int index) {
        int at = GAP;
        for (int i = 0; i < index; i++) if (sizes[i] > 0) at += sizes[i] + GAP;
        return at;
    }

    public void layoutContainer(Container t) {
        List<Cell> cells = cells(t);
        int[][] tracks = tracks(cells);
        Insets i = t.getInsets();
        for (Cell cell : cells) {
            int x = i.left + offset(tracks[0], cell.x), y = i.top + offset(tracks[1], cell.y);
            for (Component c : cell.parts) {
                Dimension d = c.getPreferredSize();
                c.setBounds(x, y + (tracks[1][cell.y] - d.height) / 2, d.width, d.height);
                x += d.width + GAP;
            }
        }
    }

    public Dimension preferredLayoutSize(Container t) {
        List<Cell> cells = cells(t);
        int[][] tracks = tracks(cells);
        int w = offset(tracks[0], tracks[0].length), h = offset(tracks[1], tracks[1].length);
        for (Cell cell : cells) w = Math.max(w, offset(tracks[0], cell.x) + size(cell).width + GAP);
        Insets i = t.getInsets();
        return new Dimension(w + i.left + i.right, h + i.top + i.bottom);
    }
    public Dimension minimumLayoutSize(Container t) { return preferredLayoutSize(t); }
    public Dimension maximumLayoutSize(Container t) { return new Dimension(32767, 32767); }
    public float getLayoutAlignmentX(Container t) { return .5f; }
    public float getLayoutAlignmentY(Container t) { return .5f; }
    public void invalidateLayout(Container t) { }
}
