package fca.swing;

import fca.awt.*;
import fca.awt.event.*;
import fca.swing.border.Border;
import fca.swing.border.TitledBorder;

public class JComponent extends Container {
    public static final int WHEN_FOCUSED = 0, WHEN_ANCESTOR_OF_FOCUSED_COMPONENT = 1, WHEN_IN_FOCUSED_WINDOW = 2;
    private boolean opaque;
    private Border border;
    private String tip;
    private float alignX = .5f, alignY = .5f;
    private final InputMap[] inputs = {new InputMap(), new InputMap(), new InputMap()};
    private final ActionMap actions = new ActionMap();
    private final java.util.Map<Object, Object> client = new java.util.HashMap<>();

    public JComponent() { }
    public boolean isOpaque() { return opaque; }
    public void setOpaque(boolean value) { opaque = value; repaint(); }
    public Border getBorder() { return border; }
    public void setBorder(Border value) { border = value; repaint(); }
    public String getToolTipText() { return tip; }
    public void setToolTipText(String text) { tip = text; }
    public void setDoubleBuffered(boolean value) { }
    public void setAutoscrolls(boolean value) { }
    public void setRequestFocusEnabled(boolean value) { }
    public void setAlignmentX(float value) { alignX = value; }
    public void setAlignmentY(float value) { alignY = value; }
    @Override public float getAlignmentX() { return alignX; }
    @Override public float getAlignmentY() { return alignY; }
    public void putClientProperty(Object key, Object value) { client.put(key, value); }
    public Object getClientProperty(Object key) { return client.get(key); }
    public InputMap getInputMap() { return inputs[0]; }
    public InputMap getInputMap(int condition) { return inputs[condition]; }
    public ActionMap getActionMap() { return actions; }
    public void updateUI() { }
    public void paintImmediately(int x, int y, int w, int h) { repaint(); }
    public void scrollRectToVisible(Rectangle r) { }
    public Rectangle getVisibleRect() { return new Rectangle(0, 0, width, height); }
    public void grabFocus() { requestFocus(); }

    @Override public Insets getInsets() {
        return border == null ? new Insets(0, 0, 0, 0) : border.getBorderInsets(this);
    }
    @Override protected Dimension computeSize() {
        Dimension d = super.computeSize();
        if (border instanceof TitledBorder) d.width = Math.max(d.width, ((TitledBorder) border).minimumWidth(this));
        return d;
    }
    @Override public void paint(Graphics g) {
        paintComponent(g.create());
        paintBorder(g.create());
        paintChildren(g.create());
    }
    protected void paintComponent(Graphics g) {
        if (opaque) {
            g.setColor(getBackground());
            g.fillRect(0, 0, width, height);
            g.setColor(getForeground());
        }
    }
    protected void paintBorder(Graphics g) {
        if (border != null) border.paintBorder(this, g, 0, 0, width, height);
    }
    protected void paintChildren(Graphics g) { super.paint(g); }

    @Override public boolean fcaWantsKeys() {
        return super.fcaWantsKeys() || !inputs[0].isEmpty() || !inputs[1].isEmpty() || !inputs[2].isEmpty();
    }
    @Override protected void processKey(KeyEvent e) {
        super.processKey(e);
        if (e.getID() == KeyEvent.KEY_TYPED || e.isConsumed()) return;
        KeyStroke stroke = KeyStroke.getKeyStroke(e.getKeyCode(), 0, e.getID() == KeyEvent.KEY_RELEASED);
        for (InputMap map : inputs) {
            Object key = map.get(stroke);
            Action action = key == null ? null : actions.get(key);
            if (action != null && action.isEnabled()) {
                action.actionPerformed(new ActionEvent(this, ActionEvent.ACTION_PERFORMED, null));
                return;
            }
        }
    }
}
