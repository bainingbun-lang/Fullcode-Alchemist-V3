package fca.awt;

public class MenuShortcut implements java.io.Serializable {
    private final int key;
    private final boolean shift;
    public MenuShortcut(int key) { this(key, false); }
    public MenuShortcut(int key, boolean shift) { this.key = key; this.shift = shift; }
    public int getKey() { return key; }
    public boolean usesShiftModifier() { return shift; }
}
