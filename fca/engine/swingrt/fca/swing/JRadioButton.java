package fca.swing;

import fca.awt.*;

public class JRadioButton extends JToggleButton {
    public JRadioButton() { this(""); }
    public JRadioButton(String text) { super(text); setOpaque(false); horizontal = LEADING; }
    public JRadioButton(String text, boolean selected) { this(text); this.selected = selected; }
    @Override protected Dimension computeSize() {
        Dimension d = Painting.content(this, text, icon, gap);
        return new Dimension(d.width + 24, Math.max(d.height, 16) + 6);
    }
    @Override protected void paintComponent(Graphics g) {
        if (isOpaque()) {
            g.setColor(getBackground());
            g.fillRect(0, 0, width, height);
        }
        ToggleMark.paint(this, g, true, selected);
        Painting.label(this, g, text, icon, LEADING, CENTER, gap, new Insets(0, 20, 0, 0), isEnabled());
    }
    @Override protected void paintBorder(Graphics g) { }
}
