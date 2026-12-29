package fca.awt;

import fca.awt.geom.Rectangle2D;

public class Rectangle extends Rectangle2D implements java.io.Serializable {
    public int x, y, width, height;
    public Rectangle() { }
    public Rectangle(int x, int y, int width, int height) { setBounds(x, y, width, height); }
    public Rectangle(int width, int height) { this(0, 0, width, height); }
    public Rectangle(Point p, Dimension d) { this(p.x, p.y, d.width, d.height); }
    public Rectangle(Dimension d) { this(0, 0, d.width, d.height); }
    public Rectangle(Rectangle r) { this(r.x, r.y, r.width, r.height); }
    public double getX() { return x; }
    public double getY() { return y; }
    public double getWidth() { return width; }
    public double getHeight() { return height; }
    public void setBounds(int x, int y, int width, int height) { this.x = x; this.y = y; this.width = width; this.height = height; }
    public void setBounds(Rectangle r) { setBounds(r.x, r.y, r.width, r.height); }
    public void setLocation(int x, int y) { this.x = x; this.y = y; }
    public void setSize(int width, int height) { this.width = width; this.height = height; }
    public Point getLocation() { return new Point(x, y); }
    public Dimension getSize() { return new Dimension(width, height); }
    public void translate(int dx, int dy) { x += dx; y += dy; }
    public boolean contains(int px, int py) { return px >= x && py >= y && px < x + width && py < y + height; }
    public boolean contains(Point p) { return contains(p.x, p.y); }
    public boolean contains(Rectangle r) { return r.x >= x && r.y >= y && r.x + r.width <= x + width && r.y + r.height <= y + height; }
    public boolean intersects(Rectangle r) { return intersects(r.x, r.y, r.width, r.height); }
    public Rectangle intersection(Rectangle r) {
        int a = Math.max(x, r.x), b = Math.max(y, r.y);
        return new Rectangle(a, b, Math.min(x + width, r.x + r.width) - a, Math.min(y + height, r.y + r.height) - b);
    }
    public Rectangle union(Rectangle r) {
        int a = Math.min(x, r.x), b = Math.min(y, r.y);
        return new Rectangle(a, b, Math.max(x + width, r.x + r.width) - a, Math.max(y + height, r.y + r.height) - b);
    }
    @Override public boolean equals(Object o) {
        if (!(o instanceof Rectangle)) return false;
        Rectangle r = (Rectangle) o;
        return r.x == x && r.y == y && r.width == width && r.height == height;
    }
    @Override public int hashCode() { return ((x * 31 + y) * 31 + width) * 31 + height; }
}
