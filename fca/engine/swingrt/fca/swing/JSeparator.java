package fca.swing;

import fca.awt.*;

public class JSeparator extends JComponent {
    public JSeparator() { }
    public JSeparator(int orientation) { }
    @Override protected Dimension computeSize() { return new Dimension(2, 8); }
    @Override protected void paintComponent(Graphics g) {
        g.setColor(Color.gray);
        g.drawLine(2, height / 2, width - 3, height / 2);
    }
}
