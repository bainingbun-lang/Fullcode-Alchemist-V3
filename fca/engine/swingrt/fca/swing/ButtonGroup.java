package fca.swing;

import java.util.ArrayList;
import java.util.List;

public class ButtonGroup {
    private final List<AbstractButton> buttons = new ArrayList<>();
    private AbstractButton current;
    public void add(AbstractButton b) {
        buttons.add(b);
        b.group = this;
        if (b.isSelected()) {
            if (current == null) current = b;
            else b.selected = false;
        }
    }
    public void remove(AbstractButton b) {
        buttons.remove(b);
        b.group = null;
        if (current == b) current = null;
    }
    void select(AbstractButton b) {
        AbstractButton old = current;
        current = b;
        if (old != null && old != b) old.clearSelection();
    }
    public AbstractButton getSelectionModel() { return current; }
    public void clearSelection() {
        AbstractButton old = current;
        current = null;
        if (old != null) old.clearSelection();
    }
    public java.util.Enumeration<AbstractButton> getElements() { return java.util.Collections.enumeration(buttons); }
    public int getButtonCount() { return buttons.size(); }
}
