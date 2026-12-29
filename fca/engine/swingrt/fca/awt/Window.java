package fca.awt;

import fca.awt.event.*;
import fca.desktop.Desktop;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

public class Window extends Container {
    protected static final List<Window> ALL = new CopyOnWriteArrayList<>();
    protected Window owner;
    protected String title = "";
    protected boolean undecorated;
    private boolean opened, disposed, positioned;
    private Image icon;
    protected Component menuView;
    private final List<WindowListener> listeners = new CopyOnWriteArrayList<>();

    public Window() { this(null); }
    public Window(Window owner) {
        this.owner = owner;
        visible = false;
        ALL.add(this);
        setLayout(new BorderLayout());
    }
    public static Window[] getWindows() { return ALL.toArray(new Window[0]); }
    public Window getOwner() { return owner; }
    @Override public boolean isShowing() { return visible; }
    @Override public boolean isDisplayable() { return !disposed; }
    @Override public Insets getInsets() {
        int menu = menuView == null ? 0 : menuView.getPreferredSize().height;
        return undecorated ? new Insets(menu, 0, 0, 0) : new Insets(30 + menu, 3, 0, 4);
    }
    public Component fcaMenu() { return menuView; }
    public void addWindowListener(WindowListener l) { if (l != null) listeners.add(l); }
    public void removeWindowListener(WindowListener l) { listeners.remove(l); }
    public void pack() {
        Dimension d = getPreferredSize();
        setSize(d.width, d.height);
        validate();
    }
    @Override public void setSize(int w, int h) { super.setSize(w, h); validate(); }
    public void setIconImage(Image image) { icon = image; }
    public Image getIconImage() { return icon; }
    public void setAlwaysOnTop(boolean value) { }
    public void setLocationRelativeTo(Component c) { }
    public void setLocationByPlatform(boolean value) { }
    public void toFront() { if (visible) Desktop.show(this); }
    public void toBack() { }
    @Override public void setVisible(boolean value) {
        if (value) {
            disposed = false;
            if (!ALL.contains(this)) ALL.add(this);
            if (width <= 0 || height <= 0) pack();
            validate();
            visible = true;
            Desktop.show(this);
            if (!opened) {
                opened = true;
                Desktop.post(() -> fire(WindowEvent.WINDOW_OPENED));
            }
        } else {
            visible = false;
            Desktop.hide(this);
        }
    }
    public void dispose() {
        if (disposed) return;
        disposed = true;
        visible = false;
        ALL.remove(this);
        Desktop.hide(this);
        opened = false;
        Desktop.post(() -> { fire(WindowEvent.WINDOW_CLOSED); Desktop.checkExit(); });
    }
    @Override public void paint(Graphics g) {
        g.setColor(getBackground());
        g.fillRect(0, 0, width, height);
        if (!undecorated) {
            g.setColor(new Color(60, 63, 65));
            g.fillRect(0, 0, width, 30);
            g.setColor(Color.white);
            g.setFont(new Font(Font.DIALOG, Font.BOLD, 14));
            g.drawString(title == null ? "" : title, 8, 20);
            g.fillRect(width - 30, 0, 30, 30);
            g.setColor(new Color(60, 63, 65));
            ((Graphics2D) g).setStroke(new BasicStroke(2));
            g.drawLine(width - 21, 9, width - 10, 20);
            g.drawLine(width - 10, 9, width - 21, 20);
        }
        if (menuView != null) {
            Insets insets = getInsets();
            int h = menuView.getPreferredSize().height;
            menuView.setBounds(insets.left, insets.top - h, width - insets.left - insets.right, h);
            menuView.validate();
            Graphics bar = g.create();
            bar.translate(menuView.getX(), menuView.getY());
            bar.clipRect(0, 0, menuView.getWidth(), h);
            menuView.paint(bar);
            bar.dispose();
        }
        super.paint(g);
    }
    private void fire(int id) {
        WindowEvent e = new WindowEvent(this, id);
        for (WindowListener l : listeners) {
            if (id == WindowEvent.WINDOW_OPENED) l.windowOpened(e);
            else if (id == WindowEvent.WINDOW_CLOSING) l.windowClosing(e);
            else if (id == WindowEvent.WINDOW_CLOSED) l.windowClosed(e);
        }
    }
    @Override protected void processEvent(AWTEvent e) {
        if (e instanceof WindowEvent) {
            fire(e.getID());
            if (e.getID() == WindowEvent.WINDOW_CLOSING) fcaDefaultClose();
        } else {
            super.processEvent(e);
        }
    }
    protected void fcaDefaultClose() { }
}
