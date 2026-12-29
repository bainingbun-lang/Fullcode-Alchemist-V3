package fca.awt;

import android.graphics.Typeface;

public class Font implements java.io.Serializable {
    public static final int PLAIN = 0, BOLD = 1, ITALIC = 2;
    public static final String DIALOG = "Dialog", DIALOG_INPUT = "DialogInput", SANS_SERIF = "SansSerif", SERIF = "Serif", MONOSPACED = "Monospaced";
    private final String name;
    private final int style;
    private final float size;
    public Font(String name, int style, int size) { this(name, style, (float) size); }
    private Font(String name, int style, float size) { this.name = name == null ? DIALOG : name; this.style = style; this.size = size; }
    public String getName() { return name; }
    public String getFontName() { return name; }
    public String getFamily() { return name; }
    public int getStyle() { return style; }
    public int getSize() { return (int) size; }
    public float getSize2D() { return size; }
    public boolean isBold() { return (style & BOLD) != 0; }
    public boolean isItalic() { return (style & ITALIC) != 0; }
    public Font deriveFont(float size) { return new Font(name, style, size); }
    public Font deriveFont(int style) { return new Font(name, style, size); }
    public Font deriveFont(int style, float size) { return new Font(name, style, size); }
    public Typeface typeface() {
        String n = name.toLowerCase();
        Typeface base = n.contains("mono") || n.contains("courier") || n.contains("consol") || n.equals("dialoginput") ? Typeface.MONOSPACE
                : n.equals("serif") || n.contains("times") || n.contains("georgia") ? Typeface.SERIF : Typeface.SANS_SERIF;
        return Typeface.create(base, style & 3);
    }
    @Override public boolean equals(Object o) {
        return o instanceof Font && ((Font) o).name.equals(name) && ((Font) o).style == style && ((Font) o).size == size;
    }
    @Override public int hashCode() { return name.hashCode() + style * 31 + (int) size; }
}
