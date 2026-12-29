package fca.awt.geom;

import android.graphics.Path;
import android.graphics.RectF;

public abstract class RoundRectangle2D extends Rectangle2D {
    public static class Double extends RoundRectangle2D {
        public double x, y, width, height, arcwidth, archeight;
        public Double() { }
        public Double(double x, double y, double w, double h, double aw, double ah) { this.x = x; this.y = y; width = w; height = h; arcwidth = aw; archeight = ah; }
        public double getX() { return x; }
        public double getY() { return y; }
        public double getWidth() { return width; }
        public double getHeight() { return height; }
        public double getArcWidth() { return arcwidth; }
        public double getArcHeight() { return archeight; }
    }
    public static class Float extends RoundRectangle2D {
        public float x, y, width, height, arcwidth, archeight;
        public Float() { }
        public Float(float x, float y, float w, float h, float aw, float ah) { this.x = x; this.y = y; width = w; height = h; arcwidth = aw; archeight = ah; }
        public double getX() { return x; }
        public double getY() { return y; }
        public double getWidth() { return width; }
        public double getHeight() { return height; }
        public double getArcWidth() { return arcwidth; }
        public double getArcHeight() { return archeight; }
    }
    public abstract double getArcWidth();
    public abstract double getArcHeight();
    @Override public Path fcaPath() {
        Path path = new Path();
        path.addRoundRect(new RectF((float) getX(), (float) getY(), (float) getMaxX(), (float) getMaxY()),
                (float) getArcWidth() / 2, (float) getArcHeight() / 2, Path.Direction.CW);
        return path;
    }
}
