package fca.swing;

import fca.awt.*;

public class JLabel extends JComponent implements SwingConstants {
    private String text;
    private Icon icon;
    private int horizontal, vertical = CENTER, gap = 4, textPosition = TRAILING;
    public JLabel() { this("", null, LEADING); }
    public JLabel(String text) { this(text, null, LEADING); }
    public JLabel(String text, int alignment) { this(text, null, alignment); }
    public JLabel(Icon icon) { this("", icon, CENTER); }
    public JLabel(Icon icon, int alignment) { this("", icon, alignment); }
    public JLabel(String text, Icon icon, int alignment) {
        this.text = text;
        this.icon = icon;
        horizontal = alignment;
        setLayout(null);
    }
    public String getText() { return text; }
    public void setText(String value) { text = value; repaint(); }
    public Icon getIcon() { return icon; }
    public void setIcon(Icon value) { icon = value; repaint(); }
    public void setDisabledIcon(Icon value) { }
    public void setHorizontalAlignment(int value) { horizontal = value; repaint(); }
    public void setVerticalAlignment(int value) { vertical = value; repaint(); }
    public void setHorizontalTextPosition(int value) { textPosition = value; }
    public void setVerticalTextPosition(int value) { }
    public void setIconTextGap(int value) { gap = value; }
    public void setLabelFor(Component c) { }
    @Override public Font getFont() { return font != null ? font : new Font(Font.DIALOG, Font.BOLD, 12); }
    @Override protected Dimension computeSize() {
        if (getLayout() != null) return super.computeSize();
        Dimension d = Painting.content(this, text, icon, gap);
        Insets i = getInsets();
        return new Dimension(d.width + i.left + i.right, d.height + i.top + i.bottom);
    }
    @Override protected void paintComponent(Graphics g) {
        super.paintComponent(g);
        Painting.label(this, g, text, icon, horizontal, vertical, gap, getInsets(), isEnabled());
    }
}
