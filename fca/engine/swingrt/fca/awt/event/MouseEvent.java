package fca.awt.event;

import fca.awt.Component;
import fca.awt.Point;

public class MouseEvent extends InputEvent {
    public static final int MOUSE_CLICKED = 500, MOUSE_PRESSED = 501, MOUSE_RELEASED = 502, MOUSE_MOVED = 503,
            MOUSE_ENTERED = 504, MOUSE_EXITED = 505, MOUSE_DRAGGED = 506, NOBUTTON = 0, BUTTON1 = 1, BUTTON2 = 2, BUTTON3 = 3;
    private final int x, y, clicks, button;
    public MouseEvent(Component source, int id, long when, int modifiers, int x, int y, int clicks, boolean popup, int button) {
        super(source, id, when, modifiers);
        this.x = x; this.y = y; this.clicks = clicks; this.button = button;
    }
    public int getX() { return x; }
    public int getY() { return y; }
    public Point getPoint() { return new Point(x, y); }
    public int getButton() { return button; }
    public int getClickCount() { return clicks; }
    public boolean isPopupTrigger() { return button == BUTTON3; }
    public int getXOnScreen() { return ((Component) getSource()).getLocationOnScreen().x + x; }
    public int getYOnScreen() { return ((Component) getSource()).getLocationOnScreen().y + y; }
    public Point getLocationOnScreen() { return new Point(getXOnScreen(), getYOnScreen()); }
}
