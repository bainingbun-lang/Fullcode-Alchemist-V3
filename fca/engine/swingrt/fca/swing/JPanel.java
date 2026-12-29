package fca.swing;

import fca.awt.FlowLayout;
import fca.awt.LayoutManager;

public class JPanel extends JComponent {
    public JPanel() { this(new FlowLayout()); }
    public JPanel(boolean buffered) { this(); }
    public JPanel(LayoutManager layout) { setLayout(layout); setOpaque(true); }
    public JPanel(LayoutManager layout, boolean buffered) { this(layout); }
}
