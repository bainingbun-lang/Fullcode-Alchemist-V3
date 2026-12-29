package fca.awt.geom;

import android.graphics.Path;
import fca.awt.Rectangle;
import fca.awt.Shape;

public abstract class Rectangle2D implements Shape {
    public static class Double extends Rectangle2D {
        public double x, y, width, height;
        public Double() { }
        public Double(double x, double y, double w, double h) { this.x = x; this.y = y; width = w; height = h; }
        public double getX() { return x; }
        public double getY() { return y; }
        public double getWidth() { return width; }
        public double getHeight() { return height; }
    }
    public static class Float extends Rectangle2D {
        public float x, y, width, height;
        public Float() { }
        public Float(float x, float y, float w, float h) { this.x = x; this.y = y; width = w; height = h; }
        public double getX() { return x; }
        public double getY() { return y; }
        public double getWidth() { return width; }
        public double getHeight() { return height; }
    }
    public abstract double getX();
    public abstract double getY();
    public abstract double getWidth();
    public abstract double getHeight();
    public double getMinX() { return getX(); }
    public double getMinY() { return getY(); }
    public double getMaxX() { return getX() + getWidth(); }
    public double getMaxY() { return getY() + getHeight(); }
    public double getCenterX() { return getX() + getWidth() / 2; }
    public double getCenterY() { return getY() + getHeight() / 2; }
    public boolean contains(double px, double py) { return px >= getX() && py >= getY() && px < getMaxX() && py < getMaxY(); }
    public boolean intersects(double x, double y, double w, double h) {
        return getWidth() > 0 && getHeight() > 0 && w > 0 && h > 0 && x + w > getX() && y + h > getY() && x < getMaxX() && y < getMaxY();
    }
    public boolean intersects(Rectangle2D r) { return intersects(r.getX(), r.getY(), r.getWidth(), r.getHeight()); }
    public Rectangle getBounds() {
        return new Rectangle((int) Math.floor(getX()), (int) Math.floor(getY()), (int) Math.ceil(getWidth()), (int) Math.ceil(getHeight()));
    }
    public Path fcaPath() {
        Path path = new Path();
        path.addRect((float) getX(), (float) getY(), (float) getMaxX(), (float) getMaxY(), Path.Direction.CW);
        return path;
    }
}
