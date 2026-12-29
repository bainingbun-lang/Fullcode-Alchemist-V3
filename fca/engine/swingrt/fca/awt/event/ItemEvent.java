package fca.awt.event;

import fca.awt.AWTEvent;

public class ItemEvent extends AWTEvent {
    public static final int ITEM_STATE_CHANGED = 701, SELECTED = 1, DESELECTED = 2;
    private final Object item;
    private final int state;
    public ItemEvent(Object source, int id, Object item, int state) { super(source, id); this.item = item; this.state = state; }
    public Object getItem() { return item; }
    public Object getItemSelectable() { return getSource(); }
    public int getStateChange() { return state; }
}
