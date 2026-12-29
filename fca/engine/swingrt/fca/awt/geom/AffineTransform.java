package fca.awt.geom;

import android.graphics.Matrix;

public class AffineTransform implements Cloneable {
    public final Matrix matrix;
    public AffineTransform() { matrix = new Matrix(); }
    public AffineTransform(Matrix other) { matrix = new Matrix(other); }
    public AffineTransform(AffineTransform other) { this(other.matrix); }
    public static AffineTransform getTranslateInstance(double x, double y) { AffineTransform t = new AffineTransform(); t.translate(x, y); return t; }
    public static AffineTransform getScaleInstance(double x, double y) { AffineTransform t = new AffineTransform(); t.scale(x, y); return t; }
    public static AffineTransform getRotateInstance(double a) { AffineTransform t = new AffineTransform(); t.rotate(a); return t; }
    public static AffineTransform getRotateInstance(double a, double x, double y) { AffineTransform t = new AffineTransform(); t.rotate(a, x, y); return t; }
    public void translate(double x, double y) { matrix.preTranslate((float) x, (float) y); }
    public void scale(double x, double y) { matrix.preScale((float) x, (float) y); }
    public void rotate(double a) { matrix.preRotate((float) Math.toDegrees(a)); }
    public void rotate(double a, double x, double y) { matrix.preRotate((float) Math.toDegrees(a), (float) x, (float) y); }
    public void setToIdentity() { matrix.reset(); }
    @Override public Object clone() { return new AffineTransform(this); }
}
