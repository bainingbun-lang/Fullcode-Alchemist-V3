package fca.awt;

public final class AlphaComposite implements Composite {
    public static final int CLEAR = 1, SRC = 2, SRC_OVER = 3;
    public static final AlphaComposite SrcOver = new AlphaComposite(SRC_OVER, 1f);
    private final int rule;
    private final float alpha;
    private AlphaComposite(int rule, float alpha) { this.rule = rule; this.alpha = alpha; }
    public static AlphaComposite getInstance(int rule) { return new AlphaComposite(rule, 1f); }
    public static AlphaComposite getInstance(int rule, float alpha) { return new AlphaComposite(rule, alpha); }
    public float getAlpha() { return alpha; }
    public int getRule() { return rule; }
}
