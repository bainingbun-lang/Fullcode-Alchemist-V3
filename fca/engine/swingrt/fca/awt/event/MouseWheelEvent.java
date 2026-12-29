package fca.awt.event;

import fca.awt.Component;

public class MouseWheelEvent extends MouseEvent {
    public MouseWheelEvent(Component source) { super(source, 507, 0, 0, 0, 0, 0, false, 0); }
    public int getWheelRotation() { return 0; }
}
