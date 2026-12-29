package fca.swing;

public class InputMap {
    private final java.util.Map<KeyStroke, Object> map = new java.util.HashMap<>();
    public void put(KeyStroke stroke, Object key) { if (stroke != null) map.put(stroke, key); }
    public Object get(KeyStroke stroke) { return map.get(stroke); }
    public void remove(KeyStroke stroke) { map.remove(stroke); }
    public void clear() { map.clear(); }
    public boolean isEmpty() { return map.isEmpty(); }
}
