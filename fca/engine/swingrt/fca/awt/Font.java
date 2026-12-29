package fca.awt;

import android.graphics.Typeface;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public class Font implements java.io.Serializable {
    public static final int PLAIN = 0, BOLD = 1, ITALIC = 2;
    public static final String DIALOG = "Dialog", DIALOG_INPUT = "DialogInput", SANS_SERIF = "SansSerif", SERIF = "Serif", MONOSPACED = "Monospaced";
    private final String name;
    private final int style;
    private final float size;
    public static final int TRUETYPE_FONT = 0, TYPE1_FONT = 1;
    private static final Map<String, Typeface> REGISTERED = new ConcurrentHashMap<>();
    private Typeface face;

    public static Font createFont(int format, File file) throws FontFormatException, IOException {
        try (InputStream in = fca.desktop.Env.open(file.getPath())) { return createFont(format, in); }
    }
    public static Font createFont(int format, InputStream in) throws FontFormatException, IOException {
        if (in == null) throw new IOException("Can't read font stream");
        File copy = File.createTempFile("font", ".ttf", fca.desktop.Env.files().getParentFile());
        try {
            try (OutputStream out = new FileOutputStream(copy)) {
                byte[] buffer = new byte[65536];
                for (int n; (n = in.read(buffer)) >= 0; ) out.write(buffer, 0, n);
            }
            Typeface loaded = new Typeface.Builder(copy).build();
            if (loaded == null) throw new FontFormatException("Unsupported font data");
            Font font = new Font(family(copy), PLAIN, 1f);
            font.face = loaded;
            return font;
        } finally {
            copy.delete();
        }
    }
    private static String family(File file) throws IOException {
        try (java.io.RandomAccessFile f = new java.io.RandomAccessFile(file, "r")) {
            f.seek(4);
            int tables = f.readUnsignedShort();
            for (int i = 0; i < tables; i++) {
                f.seek(12 + 16L * i);
                if (f.readInt() != 0x6e616d65) continue;
                f.readInt();
                long start = f.readInt() & 0xffffffffL;
                f.seek(start + 2);
                int count = f.readUnsignedShort(), strings = f.readUnsignedShort();
                for (int k = 0; k < count; k++) {
                    f.seek(start + 6 + 12L * k);
                    int platform = f.readUnsignedShort();
                    f.readInt();
                    int id = f.readUnsignedShort(), length = f.readUnsignedShort(), offset = f.readUnsignedShort();
                    if (id != 1) continue;
                    byte[] text = new byte[length];
                    f.seek(start + strings + offset);
                    f.readFully(text);
                    return new String(text, platform == 1 ? "ISO-8859-1" : "UTF-16BE");
                }
            }
        } catch (java.io.EOFException e) {
            android.util.Log.w("fca", "font name", e);
        }
        return DIALOG;
    }
    static boolean fcaRegister(Font font) {
        if (font == null || font.face == null) return false;
        REGISTERED.put(font.name.toLowerCase(), font.face);
        return true;
    }
    static String[] fcaFamilies() {
        java.util.TreeSet<String> names = new java.util.TreeSet<>(REGISTERED.keySet());
        java.util.Collections.addAll(names, DIALOG, DIALOG_INPUT, SANS_SERIF, SERIF, MONOSPACED);
        return names.toArray(new String[0]);
    }
    private Font derived(int style, float size) {
        Font font = new Font(name, style, size);
        font.face = face;
        return font;
    }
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
    public Font deriveFont(float size) { return derived(style, size); }
    public Font deriveFont(int style) { return derived(style, size); }
    public Font deriveFont(int style, float size) { return derived(style, size); }
    public Typeface typeface() {
        String n = name.toLowerCase();
        Typeface own = face != null ? face : REGISTERED.get(n);
        if (own != null) return Typeface.create(own, style & 3);
        Typeface base = n.contains("mono") || n.contains("courier") || n.contains("consol") || n.equals("dialoginput") ? Typeface.MONOSPACE
                : n.equals("serif") || n.contains("times") || n.contains("georgia") ? Typeface.SERIF : Typeface.SANS_SERIF;
        return Typeface.create(base, style & 3);
    }
    @Override public boolean equals(Object o) {
        return o instanceof Font && ((Font) o).name.equals(name) && ((Font) o).style == style && ((Font) o).size == size;
    }
    @Override public int hashCode() { return name.hashCode() + style * 31 + (int) size; }
}
