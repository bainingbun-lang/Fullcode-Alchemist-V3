package fca.swing;

public class ActionMap {
    private final java.util.Map<Object, Action> map = new java.util.HashMap<>();
    public void put(Object key, Action action) { map.put(key, action); }
    public Action get(Object key) { return map.get(key); }
    public void remove(Object key) { map.remove(key); }
    public void clear() { map.clear(); }
}
