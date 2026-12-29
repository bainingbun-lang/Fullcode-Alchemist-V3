package fca.awt;

public class RenderingHints {
    public static class Key {
    }
    public static final Key KEY_ANTIALIASING = new Key(), KEY_TEXT_ANTIALIASING = new Key(), KEY_RENDERING = new Key(),
            KEY_INTERPOLATION = new Key(), KEY_STROKE_CONTROL = new Key(), KEY_FRACTIONALMETRICS = new Key(),
            KEY_COLOR_RENDERING = new Key(), KEY_ALPHA_INTERPOLATION = new Key(), KEY_DITHERING = new Key();
    public static final Object VALUE_ANTIALIAS_ON = "on", VALUE_ANTIALIAS_OFF = "off", VALUE_TEXT_ANTIALIAS_ON = "ton",
            VALUE_TEXT_ANTIALIAS_LCD_HRGB = "lcd", VALUE_TEXT_ANTIALIAS_GASP = "gasp", VALUE_RENDER_QUALITY = "quality",
            VALUE_RENDER_SPEED = "speed", VALUE_INTERPOLATION_BILINEAR = "bilinear", VALUE_INTERPOLATION_BICUBIC = "bicubic",
            VALUE_INTERPOLATION_NEAREST_NEIGHBOR = "nearest", VALUE_STROKE_PURE = "pure", VALUE_STROKE_NORMALIZE = "normalize",
            VALUE_FRACTIONALMETRICS_ON = "fon", VALUE_COLOR_RENDER_QUALITY = "cq", VALUE_ALPHA_INTERPOLATION_QUALITY = "aq",
            VALUE_DITHER_ENABLE = "dither";
    private final java.util.Map<Key, Object> values = new java.util.HashMap<>();
    public RenderingHints(Key key, Object value) { if (key != null) values.put(key, value); }
    public Object put(Object key, Object value) { return values.put((Key) key, value); }
}
