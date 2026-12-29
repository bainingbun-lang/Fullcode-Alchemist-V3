package fca.swing;

import fca.awt.*;
import fca.desktop.Desktop;

public class JMenuItem extends AbstractButton {
    private KeyStroke accelerator;
    public JMenuItem() { this(""); }
    public JMenuItem(String text) { setText(text); horizontal = LEADING; }
    public JMenuItem(String text, Icon icon) { this(text); setIcon(icon); }
    public JMenuItem(String text, int mnemonic) { this(text); }
    public JMenuItem(Icon icon) { this(""); setIcon(icon); }
    public JMenuItem(Action action) { this(""); setAction(action); }
    public void setAccelerator(KeyStroke value) { accelerator = value; }
    public KeyStroke getAccelerator() { return accelerator; }
    @Override protected void click(int modifiers) {
        Desktop.closePopup();
        super.click(modifiers);
    }
    protected boolean marked() { return false; }
    @Override protected Dimension computeSize() {
        Dimension d = Painting.content(this, text, icon, gap);
        return new Dimension(Math.max(d.width + 40, 140), Math.max(d.height + 12, 30));
    }
    @Override protected void paintComponent(Graphics g) {
        g.setColor(armed ? new Color(184, 207, 229) : new Color(244, 244, 244));
        g.fillRect(0, 0, width, height);
        if (marked()) ToggleMark.paint(this, g, false, selected);
        Painting.label(this, g, text, icon, LEADING, CENTER, gap, new Insets(0, 22, 0, 6), isEnabled());
    }
    @Override protected void paintBorder(Graphics g) { }
}
