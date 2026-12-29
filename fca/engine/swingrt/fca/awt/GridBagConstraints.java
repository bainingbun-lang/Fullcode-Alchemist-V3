package fca.awt;

public class GridBagConstraints implements Cloneable, java.io.Serializable {
    public static final int RELATIVE = -1, REMAINDER = 0, NONE = 0, BOTH = 1, HORIZONTAL = 2, VERTICAL = 3,
            CENTER = 10, NORTH = 11, NORTHEAST = 12, EAST = 13, SOUTHEAST = 14, SOUTH = 15, SOUTHWEST = 16, WEST = 17,
            NORTHWEST = 18, PAGE_START = 19, PAGE_END = 20, LINE_START = 21, LINE_END = 22, FIRST_LINE_START = 23,
            FIRST_LINE_END = 24, LAST_LINE_START = 25, LAST_LINE_END = 26;
    public int gridx = RELATIVE, gridy = RELATIVE, gridwidth = 1, gridheight = 1, anchor = CENTER, fill = NONE, ipadx, ipady;
    public double weightx, weighty;
    public Insets insets = new Insets(0, 0, 0, 0);
    public GridBagConstraints() { }
    public GridBagConstraints(int gridx, int gridy, int gridwidth, int gridheight, double weightx, double weighty, int anchor,
            int fill, Insets insets, int ipadx, int ipady) {
        this.gridx = gridx; this.gridy = gridy; this.gridwidth = gridwidth; this.gridheight = gridheight;
        this.weightx = weightx; this.weighty = weighty; this.anchor = anchor; this.fill = fill; this.insets = insets;
        this.ipadx = ipadx; this.ipady = ipady;
    }
    @Override public Object clone() {
        try {
            GridBagConstraints c = (GridBagConstraints) super.clone();
            c.insets = (Insets) insets.clone();
            return c;
        } catch (CloneNotSupportedException e) {
            throw new AssertionError(e);
        }
    }
}
