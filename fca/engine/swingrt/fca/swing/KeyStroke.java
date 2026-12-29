package fca.swing;

import fca.awt.event.KeyEvent;

public final class KeyStroke implements java.io.Serializable {
    private final int code, modifiers;
    private final boolean release;
    private KeyStroke(int code, int modifiers, boolean release) { this.code = code; this.modifiers = modifiers; this.release = release; }
    public static KeyStroke getKeyStroke(int code, int modifiers) { return new KeyStroke(code, modifiers, false); }
    public static KeyStroke getKeyStroke(int code, int modifiers, boolean release) { return new KeyStroke(code, modifiers, release); }
    public static KeyStroke getKeyStroke(char c) { return new KeyStroke(Character.toUpperCase(c), 0, false); }
    public static KeyStroke getKeyStroke(Character c, int modifiers) { return new KeyStroke(Character.toUpperCase(c), modifiers, false); }
    public static KeyStroke getKeyStroke(String text) {
        boolean release = false;
        int modifiers = 0;
        int code = 0;
        for (String word : text.trim().split("\\s+")) {
            if (word.equals("released")) release = true;
            else if (word.equals("control") || word.equals("ctrl")) modifiers |= 2;
            else if (word.equals("shift")) modifiers |= 1;
            else if (word.equals("alt")) modifiers |= 8;
            else if (!word.equals("pressed") && !word.equals("typed")) {
                try { code = KeyEvent.class.getField("VK_" + word).getInt(null); }
                catch (ReflectiveOperationException e) { return null; }
            }
        }
        return new KeyStroke(code, modifiers, release);
    }
    public int getKeyCode() { return code; }
    public int getModifiers() { return modifiers; }
    @Override public boolean equals(Object o) {
        return o instanceof KeyStroke && ((KeyStroke) o).code == code && ((KeyStroke) o).modifiers == modifiers && ((KeyStroke) o).release == release;
    }
    @Override public int hashCode() { return code * 64 + modifiers * 2 + (release ? 1 : 0); }
}
