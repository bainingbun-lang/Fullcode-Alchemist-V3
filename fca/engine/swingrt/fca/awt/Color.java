package fca.awt;

public class Color implements Paint, java.io.Serializable {
    public static final Color white = new Color(255, 255, 255), WHITE = white;
    public static final Color lightGray = new Color(192, 192, 192), LIGHT_GRAY = lightGray;
    public static final Color gray = new Color(128, 128, 128), GRAY = gray;
    public static final Color darkGray = new Color(64, 64, 64), DARK_GRAY = darkGray;
    public static final Color black = new Color(0, 0, 0), BLACK = black;
    public static final Color red = new Color(255, 0, 0), RED = red;
    public static final Color pink = new Color(255, 175, 175), PINK = pink;
    public static final Color orange = new Color(255, 200, 0), ORANGE = orange;
    public static final Color yellow = new Color(255, 255, 0), YELLOW = yellow;
    public static final Color green = new Color(0, 255, 0), GREEN = green;
    public static final Color magenta = new Color(255, 0, 255), MAGENTA = magenta;
    public static final Color cyan = new Color(0, 255, 255), CYAN = cyan;
    public static final Color blue = new Color(0, 0, 255), BLUE = blue;

    private final int value;

    public Color(int rgb) { value = 0xff000000 | rgb; }
    public Color(int rgba, boolean alpha) { value = alpha ? rgba : 0xff000000 | rgba; }
    public Color(int r, int g, int b) { this(r, g, b, 255); }
    public Color(int r, int g, int b, int a) { value = (part(a) << 24) | (part(r) << 16) | (part(g) << 8) | part(b); }
    public Color(float r, float g, float b) { this(r, g, b, 1f); }
    public Color(float r, float g, float b, float a) { this((int) (r * 255 + .5f), (int) (g * 255 + .5f), (int) (b * 255 + .5f), (int) (a * 255 + .5f)); }

    private static int part(int v) { return Math.max(0, Math.min(255, v)); }
    public int getRGB() { return value; }
    public int getRed() { return (value >> 16) & 255; }
    public int getGreen() { return (value >> 8) & 255; }
    public int getBlue() { return value & 255; }
    public int getAlpha() { return value >>> 24; }
    public static Color decode(String text) { return new Color(Integer.decode(text)); }
    public static Color getHSBColor(float h, float s, float b) { return new Color(HSBtoRGB(h, s, b)); }
    public static int HSBtoRGB(float h, float s, float b) {
        return android.graphics.Color.HSVToColor(new float[]{(h - (float) Math.floor(h)) * 360, s, b});
    }
    public Color brighter() {
        int r = getRed(), g = getGreen(), b = getBlue();
        if (r == 0 && g == 0 && b == 0) return new Color(3, 3, 3, getAlpha());
        return new Color(up(r), up(g), up(b), getAlpha());
    }
    private static int up(int v) { return v == 0 ? 0 : Math.min((int) (Math.max(v, 3) / 0.7), 255); }
    public Color darker() { return new Color((int) (getRed() * .7), (int) (getGreen() * .7), (int) (getBlue() * .7), getAlpha()); }
    @Override public boolean equals(Object o) { return o instanceof Color && ((Color) o).value == value; }
    @Override public int hashCode() { return value; }
    @Override public String toString() { return "Color[r=" + getRed() + ",g=" + getGreen() + ",b=" + getBlue() + "]"; }
}
