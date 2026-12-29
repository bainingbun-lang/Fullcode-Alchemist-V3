package fca.awt;

import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.DashPathEffect;
import android.graphics.LinearGradient;
import android.graphics.Matrix;
import android.graphics.Path;
import android.graphics.PorterDuff;
import android.graphics.PorterDuffXfermode;
import android.graphics.RectF;
import android.graphics.Shader;
import fca.awt.image.ImageObserver;

public class Graphics {
    protected Canvas canvas;
    protected Matrix matrix = new Matrix();
    protected RectF clip;
    protected Color color = Color.black, background = Color.white;
    protected fca.awt.Paint paintSource = Color.black;
    protected Font font = new Font(Font.DIALOG, Font.PLAIN, 12);
    protected Stroke stroke = new BasicStroke(1);
    protected float alpha = 1f;

    protected Graphics() { }

    protected void copyTo(Graphics other) {
        other.canvas = canvas;
        other.matrix = new Matrix(matrix);
        other.clip = clip == null ? null : new RectF(clip);
        other.color = color;
        other.background = background;
        other.paintSource = paintSource;
        other.font = font;
        other.stroke = stroke;
        other.alpha = alpha;
    }

    public Graphics create() { Graphics2D g = new Graphics2D(); copyTo(g); return g; }
    public Graphics create(int x, int y, int width, int height) {
        Graphics g = create();
        g.translate(x, y);
        g.clipRect(0, 0, width, height);
        return g;
    }
    public void dispose() { }

    protected void draw(java.util.function.Consumer<Canvas> action) {
        canvas.save();
        if (clip != null) canvas.clipRect(clip);
        canvas.concat(matrix);
        action.accept(canvas);
        canvas.restore();
    }

    protected android.graphics.Paint fillPaint() {
        android.graphics.Paint p = new android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG);
        p.setStyle(android.graphics.Paint.Style.FILL);
        if (paintSource instanceof GradientPaint) {
            GradientPaint g = (GradientPaint) paintSource;
            p.setColor(0xff000000);
            p.setShader(new LinearGradient(g.x1, g.y1, g.x2, g.y2, g.first.getRGB(), g.second.getRGB(),
                    g.cyclic ? Shader.TileMode.MIRROR : Shader.TileMode.CLAMP));
        } else {
            p.setColor(color.getRGB());
        }
        if (alpha < 1f) p.setAlpha((int) (p.getAlpha() * alpha));
        return p;
    }

    protected android.graphics.Paint linePaint() {
        android.graphics.Paint p = fillPaint();
        p.setStyle(android.graphics.Paint.Style.STROKE);
        if (stroke instanceof BasicStroke) {
            BasicStroke s = (BasicStroke) stroke;
            p.setStrokeWidth(Math.max(1, s.getLineWidth()));
            p.setStrokeCap(s.getEndCap() == BasicStroke.CAP_ROUND ? android.graphics.Paint.Cap.ROUND
                    : s.getEndCap() == BasicStroke.CAP_BUTT ? android.graphics.Paint.Cap.BUTT : android.graphics.Paint.Cap.SQUARE);
            p.setStrokeJoin(s.getLineJoin() == BasicStroke.JOIN_ROUND ? android.graphics.Paint.Join.ROUND
                    : s.getLineJoin() == BasicStroke.JOIN_BEVEL ? android.graphics.Paint.Join.BEVEL : android.graphics.Paint.Join.MITER);
            float[] dash = s.getDashArray();
            if (dash != null && dash.length > 0) {
                float[] pairs = dash.length % 2 == 0 ? dash : new float[dash.length * 2];
                if (pairs != dash) for (int i = 0; i < pairs.length; i++) pairs[i] = dash[i % dash.length];
                p.setPathEffect(new DashPathEffect(pairs, s.getDashPhase()));
            }
        }
        return p;
    }

    public Color getColor() { return color; }
    public void setColor(Color c) { if (c != null) { color = c; paintSource = c; } }
    public Font getFont() { return font; }
    public void setFont(Font f) { if (f != null) font = f; }
    public FontMetrics getFontMetrics() { return new FontMetrics(font); }
    public FontMetrics getFontMetrics(Font f) { return new FontMetrics(f); }
    public void setPaintMode() { }

    public void translate(int x, int y) { matrix.preTranslate(x, y); }
    public void clipRect(int x, int y, int width, int height) {
        RectF r = new RectF(x, y, x + width, y + height);
        matrix.mapRect(r);
        if (clip == null) clip = r;
        else if (!clip.intersect(r)) clip = new RectF();
    }
    public void setClip(int x, int y, int width, int height) { clip = null; clipRect(x, y, width, height); }
    public Rectangle getClipBounds() {
        RectF r = clip == null ? new RectF(0, 0, canvas.getWidth(), canvas.getHeight()) : new RectF(clip);
        Matrix inverse = new Matrix();
        matrix.invert(inverse);
        inverse.mapRect(r);
        return new Rectangle(Math.round(r.left), Math.round(r.top), Math.round(r.width()), Math.round(r.height()));
    }

    public void fillRect(int x, int y, int w, int h) {
        if (w > 0 && h > 0) draw(c -> c.drawRect(x, y, x + w, y + h, fillPaint()));
    }
    public void drawRect(int x, int y, int w, int h) {
        if (w >= 0 && h >= 0) draw(c -> c.drawRect(x + .5f, y + .5f, x + w + .5f, y + h + .5f, linePaint()));
    }
    public void clearRect(int x, int y, int w, int h) {
        android.graphics.Paint p = new android.graphics.Paint();
        p.setColor(background.getRGB());
        draw(c -> c.drawRect(x, y, x + w, y + h, p));
    }
    public void fill3DRect(int x, int y, int w, int h, boolean raised) { fillRect(x, y, w, h); }
    public void draw3DRect(int x, int y, int w, int h, boolean raised) { drawRect(x, y, w, h); }
    public void fillOval(int x, int y, int w, int h) { draw(c -> c.drawOval(new RectF(x, y, x + w, y + h), fillPaint())); }
    public void drawOval(int x, int y, int w, int h) { draw(c -> c.drawOval(new RectF(x + .5f, y + .5f, x + w + .5f, y + h + .5f), linePaint())); }
    public void fillRoundRect(int x, int y, int w, int h, int aw, int ah) {
        draw(c -> c.drawRoundRect(new RectF(x, y, x + w, y + h), aw / 2f, ah / 2f, fillPaint()));
    }
    public void drawRoundRect(int x, int y, int w, int h, int aw, int ah) {
        draw(c -> c.drawRoundRect(new RectF(x + .5f, y + .5f, x + w + .5f, y + h + .5f), aw / 2f, ah / 2f, linePaint()));
    }
    public void fillArc(int x, int y, int w, int h, int start, int sweep) {
        draw(c -> c.drawArc(new RectF(x, y, x + w, y + h), -start, -sweep, true, fillPaint()));
    }
    public void drawArc(int x, int y, int w, int h, int start, int sweep) {
        draw(c -> c.drawArc(new RectF(x, y, x + w, y + h), -start, -sweep, false, linePaint()));
    }
    public void drawLine(int x1, int y1, int x2, int y2) { draw(c -> c.drawLine(x1 + .5f, y1 + .5f, x2 + .5f, y2 + .5f, linePaint())); }
    public void fillPolygon(int[] x, int[] y, int n) { fillPolygon(new Polygon(x, y, n)); }
    public void fillPolygon(Polygon p) { Path path = p.fcaPath(); draw(c -> c.drawPath(path, fillPaint())); }
    public void drawPolygon(int[] x, int[] y, int n) { drawPolygon(new Polygon(x, y, n)); }
    public void drawPolygon(Polygon p) { Path path = p.fcaPath(); draw(c -> c.drawPath(path, linePaint())); }
    public void drawPolyline(int[] x, int[] y, int n) { for (int i = 1; i < n; i++) drawLine(x[i - 1], y[i - 1], x[i], y[i]); }

    public void drawString(String text, int x, int y) { text(text, x, y); }
    public void drawChars(char[] data, int offset, int length, int x, int y) { text(new String(data, offset, length), x, y); }
    protected void text(String text, float x, float y) {
        android.graphics.Paint p = fillPaint();
        p.setTypeface(font.typeface());
        p.setTextSize(font.getSize2D());
        draw(c -> c.drawText(text, x, y, p));
    }

    private boolean image(Image img, android.graphics.Rect source, RectF target, Color back) {
        if (img == null || img.bitmap == null) return false;
        if (back != null) {
            android.graphics.Paint b = new android.graphics.Paint();
            b.setColor(back.getRGB());
            draw(c -> c.drawRect(target, b));
        }
        android.graphics.Paint p = new android.graphics.Paint(android.graphics.Paint.FILTER_BITMAP_FLAG);
        p.setAlpha((int) (255 * alpha));
        Bitmap bitmap = img.bitmap;
        boolean flipX = target.left > target.right, flipY = target.top > target.bottom;
        RectF sorted = new RectF(target);
        sorted.sort();
        draw(c -> {
            if (flipX || flipY) c.scale(flipX ? -1 : 1, flipY ? -1 : 1, sorted.centerX(), sorted.centerY());
            c.drawBitmap(bitmap, source, sorted, p);
        });
        return true;
    }
    public boolean drawImage(Image img, int x, int y, ImageObserver o) { return drawImage(img, x, y, (Color) null, o); }
    public boolean drawImage(Image img, int x, int y, Color back, ImageObserver o) {
        if (img == null || img.bitmap == null) return false;
        return image(img, null, new RectF(x, y, x + img.bitmap.getWidth(), y + img.bitmap.getHeight()), back);
    }
    public boolean drawImage(Image img, int x, int y, int w, int h, ImageObserver o) { return image(img, null, new RectF(x, y, x + w, y + h), null); }
    public boolean drawImage(Image img, int x, int y, int w, int h, Color back, ImageObserver o) { return image(img, null, new RectF(x, y, x + w, y + h), back); }
    public boolean drawImage(Image img, int dx1, int dy1, int dx2, int dy2, int sx1, int sy1, int sx2, int sy2, ImageObserver o) {
        android.graphics.Rect source = new android.graphics.Rect(Math.min(sx1, sx2), Math.min(sy1, sy2), Math.max(sx1, sx2), Math.max(sy1, sy2));
        boolean flipX = (dx2 - dx1 < 0) != (sx2 - sx1 < 0), flipY = (dy2 - dy1 < 0) != (sy2 - sy1 < 0);
        RectF target = new RectF(Math.min(dx1, dx2), Math.min(dy1, dy2), Math.max(dx1, dx2), Math.max(dy1, dy2));
        if (flipX) { float t = target.left; target.left = target.right; target.right = t; }
        if (flipY) { float t = target.top; target.top = target.bottom; target.bottom = t; }
        return image(img, source, target, null);
    }
}
