package fca.swing.border;

import fca.awt.*;

public class TitledBorder extends AbstractBorder {
    public static final int DEFAULT_JUSTIFICATION = 0, LEFT = 1, CENTER = 2, RIGHT = 3, DEFAULT_POSITION = 0, TOP = 2;
    private String title;
    private Border border;
    private int justification;
    private Font font = new Font(Font.DIALOG, Font.BOLD, 12);
    private Color color = Color.black;
    public TitledBorder(String title) { this(new EtchedBorder(), title); }
    public TitledBorder(Border border, String title) { this.border = border; this.title = title; }
    public TitledBorder(Border border) { this(border, ""); }
    public void setTitle(String value) { title = value; }
    public void setTitleJustification(int value) { justification = value; }
    public void setTitlePosition(int value) { }
    public void setTitleFont(Font value) { if (value != null) font = value; }
    public void setTitleColor(Color value) { if (value != null) color = value; }
    public int minimumWidth(Component c) { return c.getFontMetrics(font).stringWidth(title) + 20; }
    @Override public void paintBorder(Component c, Graphics g, int x, int y, int w, int h) {
        FontMetrics m = c.getFontMetrics(font);
        int half = m.getHeight() / 2;
        if (border != null) border.paintBorder(c, g, x + 2, y + half, w - 4, h - half - 2);
        int tw = m.stringWidth(title);
        int tx = justification == CENTER ? x + (w - tw) / 2 : justification == RIGHT ? x + w - tw - 10 : x + 10;
        g.setColor(c.getBackground());
        g.fillRect(tx - 2, y, tw + 4, m.getHeight());
        g.setColor(color);
        g.setFont(font);
        g.drawString(title, tx, y + m.getAscent());
    }
    @Override public Insets getBorderInsets(Component c) {
        return new Insets(c.getFontMetrics(font).getHeight() + 3, 6, 6, 6);
    }
}
