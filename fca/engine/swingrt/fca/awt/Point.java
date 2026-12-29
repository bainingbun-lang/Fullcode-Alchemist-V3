package fca.awt;

import fca.awt.geom.Point2D;

public class Point extends Point2D implements java.io.Serializable {
    public int x, y;
    public Point() { }
    public Point(int x, int y) { this.x = x; this.y = y; }
    public Point(Point other) { this(other.x, other.y); }
    public double getX() { return x; }
    public double getY() { return y; }
    public void setLocation(double x, double y) { this.x = (int) Math.floor(x + .5); this.y = (int) Math.floor(y + .5); }
    public void setLocation(int x, int y) { this.x = x; this.y = y; }
    public void setLocation(Point p) { setLocation(p.x, p.y); }
    public Point getLocation() { return new Point(x, y); }
    public void move(int x, int y) { setLocation(x, y); }
    public void translate(int dx, int dy) { x += dx; y += dy; }
}
