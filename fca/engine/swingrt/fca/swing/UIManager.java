package fca.swing;

public class UIManager {
    public static class LookAndFeelInfo {
        private final String name, className;
        public LookAndFeelInfo(String name, String className) { this.name = name; this.className = className; }
        public String getName() { return name; }
        public String getClassName() { return className; }
    }
    public static LookAndFeelInfo[] getInstalledLookAndFeels() { return new LookAndFeelInfo[0]; }
    public static void setLookAndFeel(String name) throws ClassNotFoundException, InstantiationException, IllegalAccessException, UnsupportedLookAndFeelException { }
    public static void setLookAndFeel(LookAndFeel look) throws UnsupportedLookAndFeelException { }
    public static String getSystemLookAndFeelClassName() { return "system"; }
    public static String getCrossPlatformLookAndFeelClassName() { return "metal"; }
    public static Object put(Object key, Object value) { return null; }
    public static Object get(Object key) { return null; }
}
