package fca.swing;

import fca.awt.*;
import fca.awt.event.ActionEvent;
import fca.awt.event.ActionListener;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

public class JTextField extends JTextComponent implements SwingConstants {
    private int alignment = LEADING;
    private final List<ActionListener> listeners = new CopyOnWriteArrayList<>();
    public JTextField() { this("", 0); }
    public JTextField(String text) { this(text, 0); }
    public JTextField(int columns) { this("", columns); }
    public JTextField(String text, int columns) { setText(text); this.columns = columns; }
    public void addActionListener(ActionListener l) { listeners.add(l); }
    public void removeActionListener(ActionListener l) { listeners.remove(l); }
    public void setHorizontalAlignment(int value) { alignment = value; }
    @Override protected void accept() {
        for (ActionListener l : listeners) l.actionPerformed(new ActionEvent(this, ActionEvent.ACTION_PERFORMED, text));
    }
    @Override protected Dimension computeSize() {
        FontMetrics m = getFontMetrics(getFont());
        return new Dimension(columns > 0 ? columns * m.charWidth('m') + 8 : m.stringWidth(text) + 40, m.getHeight() + 8);
    }
    protected String shown() { return text; }
    @Override protected void paintComponent(Graphics g) {
        super.paintComponent(g);
        Painting.label(this, g, shown(), null, alignment, CENTER, 0, new Insets(0, 4, 0, 4), isEnabled());
    }
}
