package fca.awt.event;

import fca.awt.AWTEvent;
import fca.awt.Window;

public class WindowEvent extends AWTEvent {
    public static final int WINDOW_OPENED = 200, WINDOW_CLOSING = 201, WINDOW_CLOSED = 202, WINDOW_ICONIFIED = 203,
            WINDOW_DEICONIFIED = 204, WINDOW_ACTIVATED = 205, WINDOW_DEACTIVATED = 206;
    public WindowEvent(Window source, int id) { super(source, id); }
    public Window getWindow() { return (Window) getSource(); }
}
