package fca.awt;

public class GradientPaint implements Paint {
    public final float x1, y1, x2, y2;
    public final Color first, second;
    public final boolean cyclic;
    public GradientPaint(float x1, float y1, Color first, float x2, float y2, Color second) { this(x1, y1, first, x2, y2, second, false); }
    public GradientPaint(float x1, float y1, Color first, float x2, float y2, Color second, boolean cyclic) {
        this.x1 = x1; this.y1 = y1; this.x2 = x2; this.y2 = y2; this.first = first; this.second = second; this.cyclic = cyclic;
    }
}
