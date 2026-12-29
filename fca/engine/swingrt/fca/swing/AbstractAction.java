package fca.swing;

public abstract class AbstractAction implements Action {
    private final java.util.Map<String, Object> values = new java.util.HashMap<>();
    private boolean enabled = true;
    public AbstractAction() { }
    public AbstractAction(String name) { putValue(NAME, name); }
    public AbstractAction(String name, Icon icon) { this(name); putValue(SMALL_ICON, icon); }
    public Object getValue(String key) { return values.get(key); }
    public void putValue(String key, Object value) { values.put(key, value); }
    public void setEnabled(boolean value) { enabled = value; }
    public boolean isEnabled() { return enabled; }
}
