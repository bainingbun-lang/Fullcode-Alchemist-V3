package fca.awt;

import fca.awt.event.ActionEvent;
import fca.awt.event.ActionListener;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

public class MenuItem extends MenuComponent {
    private String label, command;
    private boolean enabled = true;
    private MenuShortcut shortcut;
    private final List<ActionListener> listeners = new CopyOnWriteArrayList<>();
    public MenuItem() { this(""); }
    public MenuItem(String label) { this.label = label; }
    public MenuItem(String label, MenuShortcut shortcut) { this(label); this.shortcut = shortcut; }
    public String getLabel() { return label; }
    public void setLabel(String value) { label = value; fcaChanged(); }
    public boolean isEnabled() { return enabled; }
    public void setEnabled(boolean value) { enabled = value; fcaChanged(); }
    public void enable() { setEnabled(true); }
    public void disable() { setEnabled(false); }
    public MenuShortcut getShortcut() { return shortcut; }
    public void setShortcut(MenuShortcut value) { shortcut = value; }
    public void deleteShortcut() { shortcut = null; }
    public String getActionCommand() { return command != null ? command : label; }
    public void setActionCommand(String value) { command = value; }
    public void addActionListener(ActionListener l) { if (l != null) listeners.add(l); }
    public void removeActionListener(ActionListener l) { listeners.remove(l); }
    public ActionListener[] getActionListeners() { return listeners.toArray(new ActionListener[0]); }
    public void fcaFire() {
        ActionEvent e = new ActionEvent(this, ActionEvent.ACTION_PERFORMED, getActionCommand(), 0);
        for (ActionListener l : listeners) l.actionPerformed(e);
    }
    void fcaChanged() { fca.desktop.Desktop.repaint(); }
}
