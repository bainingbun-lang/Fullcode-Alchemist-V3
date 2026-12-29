package fca.swing;

import fca.awt.*;

public class JCheckBox extends JToggleButton {
    public JCheckBox() { this(""); }
    public JCheckBox(String text) { super(text); setOpaque(false); horizontal = LEADING; }
    public JCheckBox(String text, boolean selected) { this(text); this.selected = selected; }
    @Override protected Dimension computeSize() {
        Dimension d = Painting.content(this, text, icon, gap);
        return new Dimension(d.width + 24, Math.max(d.height, 16) + 6);
    }
    @Override protected void paintComponent(Graphics g) {
        if (isOpaque()) {
            g.setColor(getBackground());
            g.fillRect(0, 0, width, height);
        }
        ToggleMark.paint(this, g, false, selected);
        Painting.label(this, g, text, icon, LEADING, CENTER, gap, new Insets(0, 20, 0, 0), isEnabled());
    }
    @Override protected void paintBorder(Graphics g) { }
}
