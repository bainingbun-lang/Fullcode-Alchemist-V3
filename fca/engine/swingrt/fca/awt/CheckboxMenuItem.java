package fca.awt;

import fca.awt.event.ItemEvent;
import fca.awt.event.ItemListener;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

public class CheckboxMenuItem extends MenuItem {
    private boolean state;
    private final List<ItemListener> listeners = new CopyOnWriteArrayList<>();
    public CheckboxMenuItem() { this(""); }
    public CheckboxMenuItem(String label) { super(label); }
    public CheckboxMenuItem(String label, boolean state) { super(label); this.state = state; }
    public boolean getState() { return state; }
    public void setState(boolean value) { state = value; fcaChanged(); }
    public void addItemListener(ItemListener l) { if (l != null) listeners.add(l); }
    public void removeItemListener(ItemListener l) { listeners.remove(l); }
    public void fcaToggle() {
        setState(!state);
        ItemEvent e = new ItemEvent(this, ItemEvent.ITEM_STATE_CHANGED, getLabel(), state ? ItemEvent.SELECTED : ItemEvent.DESELECTED);
        for (ItemListener l : listeners) l.itemStateChanged(e);
    }
}
