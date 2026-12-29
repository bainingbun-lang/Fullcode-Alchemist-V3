package fca.swing;

import fca.awt.*;
import fca.awt.event.*;

public class JScrollPane extends JComponent {
    public static final int VERTICAL_SCROLLBAR_AS_NEEDED = 20, VERTICAL_SCROLLBAR_NEVER = 21, VERTICAL_SCROLLBAR_ALWAYS = 22,
            HORIZONTAL_SCROLLBAR_AS_NEEDED = 30, HORIZONTAL_SCROLLBAR_NEVER = 31, HORIZONTAL_SCROLLBAR_ALWAYS = 32;
    private Component view;
    public JScrollPane() { setLayout(null); }
    public JScrollPane(Component view) { this(); setViewportView(view); }
    public JScrollPane(Component view, int vertical, int horizontal) { this(view); }
    public void setViewportView(Component value) {
        removeAll();
        view = value;
        add(value);
    }
    public void setVerticalScrollBarPolicy(int policy) { }
    public void setHorizontalScrollBarPolicy(int policy) { }
    @Override protected Dimension computeSize() { return view == null ? new Dimension() : view.getPreferredSize(); }
    @Override public void doLayout() {
        if (view == null) return;
        Dimension d = view.getPreferredSize();
        view.setBounds(0, 0, Math.max(width, d.width), Math.max(height, d.height));
    }
}
