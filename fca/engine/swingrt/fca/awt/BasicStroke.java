package fca.awt;

public class BasicStroke implements Stroke {
    public static final int CAP_BUTT = 0, CAP_ROUND = 1, CAP_SQUARE = 2, JOIN_MITER = 0, JOIN_ROUND = 1, JOIN_BEVEL = 2;
    private final float width;
    private final int cap, join;
    private final float[] dash;
    private final float phase;
    public BasicStroke() { this(1); }
    public BasicStroke(float width) { this(width, CAP_SQUARE, JOIN_MITER); }
    public BasicStroke(float width, int cap, int join) { this(width, cap, join, 10, null, 0); }
    public BasicStroke(float width, int cap, int join, float miter) { this(width, cap, join, miter, null, 0); }
    public BasicStroke(float width, int cap, int join, float miter, float[] dash, float phase) {
        this.width = width; this.cap = cap; this.join = join; this.dash = dash; this.phase = phase;
    }
    public float getLineWidth() { return width; }
    public int getEndCap() { return cap; }
    public int getLineJoin() { return join; }
    public float[] getDashArray() { return dash; }
    public float getDashPhase() { return phase; }
}
