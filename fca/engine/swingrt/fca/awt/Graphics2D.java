package fca.awt;

import android.graphics.Bitmap;
import android.graphics.Matrix;
import android.graphics.Path;
import android.graphics.PorterDuff;
import android.graphics.PorterDuffXfermode;
import fca.awt.geom.AffineTransform;
import fca.awt.image.BufferedImage;

public class Graphics2D extends Graphics {
    public Graphics2D() { }
    public Graphics2D(Bitmap bitmap) { canvas = new android.graphics.Canvas(bitmap); }
    public void setRenderingHint(RenderingHints.Key key, Object value) { }
    public void setRenderingHints(java.util.Map<?, ?> hints) { }
    public void addRenderingHints(java.util.Map<?, ?> hints) { }
    public void setStroke(Stroke s) { stroke = s; }
    public Stroke getStroke() { return stroke; }
    public void setPaint(fca.awt.Paint p) {
        if (p instanceof Color) setColor((Color) p);
        else if (p != null) paintSource = p;
    }
    public fca.awt.Paint getPaint() { return paintSource; }
    public void setBackground(Color c) { background = c; }
    public Color getBackground() { return background; }
    public void setComposite(Composite c) { alpha = c instanceof AlphaComposite ? ((AlphaComposite) c).getAlpha() : 1f; }
    public Composite getComposite() { return AlphaComposite.getInstance(AlphaComposite.SRC_OVER, alpha); }
    public void translate(double x, double y) { matrix.preTranslate((float) x, (float) y); }
    public void rotate(double a) { matrix.preRotate((float) Math.toDegrees(a)); }
    public void rotate(double a, double x, double y) { matrix.preRotate((float) Math.toDegrees(a), (float) x, (float) y); }
    public void scale(double x, double y) { matrix.preScale((float) x, (float) y); }
    public void shear(double x, double y) { matrix.preSkew((float) x, (float) y); }
    public AffineTransform getTransform() { return new AffineTransform(matrix); }
    public void setTransform(AffineTransform t) { matrix = new Matrix(t.matrix); }
    public void transform(AffineTransform t) { matrix.preConcat(t.matrix); }
    public void clip(Shape s) { Rectangle r = s.getBounds(); clipRect(r.x, r.y, r.width, r.height); }
    public void draw(Shape s) { Path path = s.fcaPath(); draw(c -> c.drawPath(path, linePaint())); }
    public void fill(Shape s) { Path path = s.fcaPath(); draw(c -> c.drawPath(path, fillPaint())); }
    public void drawString(String text, float x, float y) { text(text, x, y); }
    public boolean drawImage(Image img, AffineTransform t, fca.awt.image.ImageObserver o) {
        if (img == null || img.bitmap == null) return false;
        android.graphics.Paint p = new android.graphics.Paint(android.graphics.Paint.FILTER_BITMAP_FLAG);
        p.setAlpha((int) (255 * alpha));
        draw(c -> c.drawBitmap(img.bitmap, t == null ? new Matrix() : t.matrix, p));
        return true;
    }
}
