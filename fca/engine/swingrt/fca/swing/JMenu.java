package fca.swing;

import fca.awt.*;
import fca.desktop.Desktop;
import java.util.ArrayList;
import java.util.List;

public class JMenu extends JMenuItem {
    private final List<JComponent> items = new ArrayList<>();
    public JMenu() { this(""); }
    public JMenu(String text) { super(text); }
    public JMenuItem add(JMenuItem item) { items.add(item); return item; }
    public JMenuItem add(String text) { return add(new JMenuItem(text)); }
    public JMenuItem add(Action action) { return add(new JMenuItem(action)); }
    @Override public Component add(Component c) {
        items.add((JComponent) c);
        return c;
    }
    void removeItems() { items.clear(); }
    public void addSeparator() { items.add(new JSeparator()); }
    public int getItemCount() { return items.size(); }
    public JMenuItem getItem(int i) { return items.get(i) instanceof JMenuItem ? (JMenuItem) items.get(i) : null; }
    @Override protected void click(int modifiers) {
        if (!isEnabled()) return;
        JPanel popup = new JPanel(new GridLayoutColumn());
        popup.setBorder(BorderFactory.createLineBorder(Color.gray));
        for (JComponent item : items) popup.add(item);
        Desktop.openPopup(this, popup);
    }
    private boolean nested() { return !(getParent() instanceof JMenuBar); }
    @Override protected Dimension computeSize() {
        if (nested()) return super.computeSize();
        Dimension d = Painting.content(this, text, icon, gap);
        return new Dimension(d.width + 24, Math.max(d.height + 8, 26));
    }
    @Override protected void paintComponent(Graphics g) {
        g.setColor(armed ? new Color(184, 207, 229) : new Color(232, 232, 232));
        g.fillRect(0, 0, width, height);
        Painting.label(this, g, nested() ? text + "  ›" : text, icon, nested() ? LEADING : CENTER, CENTER, gap,
                new Insets(0, nested() ? 22 : 0, 0, 0), isEnabled());
    }
}
