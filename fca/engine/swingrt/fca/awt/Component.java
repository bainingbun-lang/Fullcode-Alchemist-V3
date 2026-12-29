package fca.awt;

import fca.awt.event.*;
import fca.awt.image.BufferedImage;
import fca.awt.image.ImageObserver;
import fca.desktop.Desktop;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

public abstract class Component implements ImageObserver {
    public static final float TOP_ALIGNMENT = 0, CENTER_ALIGNMENT = .5f, BOTTOM_ALIGNMENT = 1, LEFT_ALIGNMENT = 0, RIGHT_ALIGNMENT = 1;
    protected int x, y, width, height;
    protected Container parent;
    protected boolean visible = true, enabled = true, focusable = true;
    protected Color background, foreground;
    protected Font font;
    protected Dimension preferred, minimum, maximum;
    protected String name;
    private Cursor cursor;
    private final List<KeyListener> keys = new CopyOnWriteArrayList<>();
    private final List<MouseListener> mice = new CopyOnWriteArrayList<>();
    private final List<MouseMotionListener> motions = new CopyOnWriteArrayList<>();
    private final List<MouseWheelListener> wheels = new CopyOnWriteArrayList<>();
    private final List<FocusListener> focuses = new CopyOnWriteArrayList<>();
    private final List<ComponentListener> resizes = new CopyOnWriteArrayList<>();

    public int getX() { return x; }
    public int getY() { return y; }
    public int getWidth() { return width; }
    public int getHeight() { return height; }
    public Point getLocation() { return new Point(x, y); }
    public Dimension getSize() { return new Dimension(width, height); }
    public Rectangle getBounds() { return new Rectangle(x, y, width, height); }
    public void setLocation(int x, int y) { setBounds(x, y, width, height); }
    public void setLocation(Point p) { setLocation(p.x, p.y); }
    public void setSize(int w, int h) { setBounds(x, y, w, h); }
    public void setSize(Dimension d) { setSize(d.width, d.height); }
    public void setBounds(Rectangle r) { setBounds(r.x, r.y, r.width, r.height); }
    public void setBounds(int nx, int ny, int w, int h) {
        boolean resized = w != width || h != height;
        x = nx; y = ny; width = w; height = h;
        if (resized) for (ComponentListener l : resizes) l.componentResized(new ComponentEvent(this, ComponentEvent.COMPONENT_RESIZED));
        if (resized) repaint();
    }
    public Point getLocationOnScreen() {
        int px = 0, py = 0;
        for (Component c = this; c != null; c = c.parent) { px += c.x; py += c.y; }
        return new Point(px, py);
    }
    public boolean contains(int px, int py) { return px >= 0 && py >= 0 && px < width && py < height; }
    public boolean contains(Point p) { return contains(p.x, p.y); }
    public Container getParent() { return parent; }
    public void fcaSetParent(Container p) { parent = p; }
    public boolean isVisible() { return visible; }
    public boolean isShowing() { return visible && parent != null && parent.isShowing(); }
    public boolean isDisplayable() { return parent != null && parent.isDisplayable(); }
    public boolean isValid() { return true; }
    public void setVisible(boolean v) { visible = v; repaint(); }
    public boolean isEnabled() { return enabled; }
    public void setEnabled(boolean e) { enabled = e; repaint(); }
    public Color getBackground() { return background != null ? background : parent != null ? parent.getBackground() : new Color(238, 238, 238); }
    public Color getForeground() { return foreground != null ? foreground : parent != null ? parent.getForeground() : Color.black; }
    public Font getFont() { return font != null ? font : parent != null ? parent.getFont() : new Font(Font.DIALOG, Font.PLAIN, 12); }
    public void setBackground(Color c) { background = c; repaint(); }
    public void setForeground(Color c) { foreground = c; repaint(); }
    public void setFont(Font f) { font = f; repaint(); }
    public boolean isBackgroundSet() { return background != null; }
    public void setPreferredSize(Dimension d) { preferred = d; }
    public void setMinimumSize(Dimension d) { minimum = d; }
    public void setMaximumSize(Dimension d) { maximum = d; }
    public Dimension getPreferredSize() { return preferred != null ? new Dimension(preferred) : computeSize(); }
    public Dimension getMinimumSize() { return minimum != null ? new Dimension(minimum) : getPreferredSize(); }
    public Dimension getMaximumSize() { return maximum != null ? new Dimension(maximum) : new Dimension(32767, 32767); }
    protected Dimension computeSize() { return new Dimension(width, height); }
    public float getAlignmentX() { return .5f; }
    public float getAlignmentY() { return .5f; }
    public String getName() { return name; }
    public void setName(String n) { name = n; }
    public void setCursor(Cursor c) { cursor = c; }
    public Cursor getCursor() { return cursor == null ? Cursor.getDefaultCursor() : cursor; }
    public FontMetrics getFontMetrics(Font f) { return new FontMetrics(f); }
    public Toolkit getToolkit() { return Toolkit.getDefaultToolkit(); }
    public BufferedImage createImage(int w, int h) { return new BufferedImage(w, h, BufferedImage.TYPE_INT_ARGB); }

    public void paint(Graphics g) { }
    public void update(Graphics g) { paint(g); }
    public void paintAll(Graphics g) { paint(g); }
    public void print(Graphics g) { paint(g); }
    public void printAll(Graphics g) { paint(g); }
    public Graphics getGraphics() { return Desktop.graphics(this); }
    public void repaint() { Desktop.repaint(); }
    public void repaint(long delay) { Desktop.repaint(); }
    public void repaint(int x, int y, int w, int h) { Desktop.repaint(); }
    public void repaint(long delay, int x, int y, int w, int h) { Desktop.repaint(); }
    public void invalidate() { }
    public void validate() { }
    public void revalidate() { repaint(); }
    public void doLayout() { }

    public void setFocusable(boolean f) { focusable = f; }
    public boolean isFocusable() { return focusable; }
    public void setFocusTraversalKeysEnabled(boolean enabled) { }
    public boolean hasFocus() { return Desktop.focusOwner() == this; }
    public boolean isFocusOwner() { return hasFocus(); }
    public void requestFocus() { if (focusable) Desktop.focus(this); }
    public boolean requestFocusInWindow() { requestFocus(); return focusable; }

    public void addKeyListener(KeyListener l) { if (l != null) keys.add(l); }
    public void removeKeyListener(KeyListener l) { keys.remove(l); }
    public KeyListener[] getKeyListeners() { return keys.toArray(new KeyListener[0]); }
    public void addMouseListener(MouseListener l) { if (l != null) mice.add(l); }
    public void removeMouseListener(MouseListener l) { mice.remove(l); }
    public MouseListener[] getMouseListeners() { return mice.toArray(new MouseListener[0]); }
    public void addMouseMotionListener(MouseMotionListener l) { if (l != null) motions.add(l); }
    public void removeMouseMotionListener(MouseMotionListener l) { motions.remove(l); }
    public void addMouseWheelListener(MouseWheelListener l) { if (l != null) wheels.add(l); }
    public void addFocusListener(FocusListener l) { if (l != null) focuses.add(l); }
    public void removeFocusListener(FocusListener l) { focuses.remove(l); }
    public void addComponentListener(ComponentListener l) { if (l != null) resizes.add(l); }
    public void removeComponentListener(ComponentListener l) { resizes.remove(l); }

    public boolean fcaWantsMouse() { return !mice.isEmpty() || !motions.isEmpty(); }
    public boolean fcaWantsKeys() { return !keys.isEmpty(); }
    public void fcaFocus(boolean gained) {
        for (FocusListener l : focuses) {
            FocusEvent e = new FocusEvent(this, gained ? FocusEvent.FOCUS_GAINED : FocusEvent.FOCUS_LOST);
            if (gained) l.focusGained(e); else l.focusLost(e);
        }
    }
    public void dispatchEvent(AWTEvent e) { processEvent(e); }
    protected void processEvent(AWTEvent e) {
        if (e instanceof MouseEvent) processMouse((MouseEvent) e);
        else if (e instanceof KeyEvent) processKey((KeyEvent) e);
    }
    protected void processMouse(MouseEvent e) {
        switch (e.getID()) {
            case MouseEvent.MOUSE_MOVED: for (MouseMotionListener l : motions) l.mouseMoved(e); break;
            case MouseEvent.MOUSE_DRAGGED: for (MouseMotionListener l : motions) l.mouseDragged(e); break;
            case MouseEvent.MOUSE_PRESSED: for (MouseListener l : mice) l.mousePressed(e); break;
            case MouseEvent.MOUSE_RELEASED: for (MouseListener l : mice) l.mouseReleased(e); break;
            case MouseEvent.MOUSE_CLICKED: for (MouseListener l : mice) l.mouseClicked(e); break;
            case MouseEvent.MOUSE_ENTERED: for (MouseListener l : mice) l.mouseEntered(e); break;
            case MouseEvent.MOUSE_EXITED: for (MouseListener l : mice) l.mouseExited(e); break;
            default: break;
        }
    }
    protected void processKey(KeyEvent e) {
        for (KeyListener l : keys) {
            if (e.getID() == KeyEvent.KEY_PRESSED) l.keyPressed(e);
            else if (e.getID() == KeyEvent.KEY_RELEASED) l.keyReleased(e);
            else l.keyTyped(e);
        }
    }
}
