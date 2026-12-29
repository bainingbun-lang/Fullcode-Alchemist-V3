package fca.awt;

public class GraphicsEnvironment {
    private static final GraphicsEnvironment LOCAL = new GraphicsEnvironment();
    public static GraphicsEnvironment getLocalGraphicsEnvironment() { return LOCAL; }
    public static boolean isHeadless() { return false; }
    public boolean registerFont(Font font) { return Font.fcaRegister(font); }
    public String[] getAvailableFontFamilyNames() { return Font.fcaFamilies(); }
}
