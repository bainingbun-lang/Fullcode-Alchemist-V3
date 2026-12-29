package fca.awt;

import android.graphics.Paint;
import fca.awt.geom.Rectangle2D;

public class FontMetrics {
    private final Font font;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    public FontMetrics(Font font) {
        this.font = font;
        paint.setTypeface(font.typeface());
        paint.setTextSize(font.getSize2D());
    }
    public Font getFont() { return font; }
    public int getAscent() { return (int) Math.ceil(-paint.ascent()); }
    public int getDescent() { return (int) Math.ceil(paint.descent()); }
    public int getLeading() { return 0; }
    public int getMaxAscent() { return getAscent(); }
    public int getMaxDescent() { return getDescent(); }
    public int getHeight() { return getAscent() + getDescent(); }
    public int stringWidth(String text) { return (int) Math.ceil(paint.measureText(text)); }
    public int charWidth(char c) { return stringWidth(String.valueOf(c)); }
    public int charWidth(int c) { return stringWidth(new String(Character.toChars(c))); }
    public Rectangle2D getStringBounds(String text, Graphics g) {
        return new Rectangle2D.Float(0, -getAscent(), paint.measureText(text), getHeight());
    }
}
