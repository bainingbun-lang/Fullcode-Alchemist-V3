package fca.awt.geom;

import android.graphics.Path;
import android.graphics.RectF;

public abstract class Ellipse2D extends Rectangle2D {
    public static class Double extends Ellipse2D {
        public double x, y, width, height;
        public Double() { }
        public Double(double x, double y, double w, double h) { this.x = x; this.y = y; width = w; height = h; }
        public double getX() { return x; }
        public double getY() { return y; }
        public double getWidth() { return width; }
        public double getHeight() { return height; }
    }
    public static class Float extends Ellipse2D {
        public float x, y, width, height;
        public Float() { }
        public Float(float x, float y, float w, float h) { this.x = x; this.y = y; width = w; height = h; }
        public double getX() { return x; }
        public double getY() { return y; }
        public double getWidth() { return width; }
        public double getHeight() { return height; }
    }
    @Override public boolean contains(double px, double py) {
        double a = (px - getCenterX()) / (getWidth() / 2), b = (py - getCenterY()) / (getHeight() / 2);
        return a * a + b * b <= 1;
    }
    @Override public Path fcaPath() {
        Path path = new Path();
        path.addOval(new RectF((float) getX(), (float) getY(), (float) getMaxX(), (float) getMaxY()), Path.Direction.CW);
        return path;
    }
}
