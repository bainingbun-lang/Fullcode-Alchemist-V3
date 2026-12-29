package fca.swing;

import fca.awt.*;

public class JMenuBar extends JComponent {
    public JMenuBar() { setLayout(new FlowLayout(FlowLayout.LEFT, 0, 0)); setOpaque(true); }
    public JMenu add(JMenu menu) { super.add(menu); return menu; }
    public int getMenuCount() { return getComponentCount(); }
    @Override protected Dimension computeSize() {
        Dimension d = super.computeSize();
        if (getComponentCount() == 0) return new Dimension(0, 0);
        return d;
    }
    @Override public Color getBackground() { return background != null ? background : new Color(232, 232, 232); }
}
