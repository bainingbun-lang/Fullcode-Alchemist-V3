package fca.awt.geom;

public abstract class Point2D implements Cloneable {
    public static class Double extends Point2D {
        public double x, y;
        public Double() { }
        public Double(double x, double y) { this.x = x; this.y = y; }
        public double getX() { return x; }
        public double getY() { return y; }
        public void setLocation(double x, double y) { this.x = x; this.y = y; }
    }
    public static class Float extends Point2D {
        public float x, y;
        public Float() { }
        public Float(float x, float y) { this.x = x; this.y = y; }
        public double getX() { return x; }
        public double getY() { return y; }
        public void setLocation(double x, double y) { this.x = (float) x; this.y = (float) y; }
    }
    public abstract double getX();
    public abstract double getY();
    public abstract void setLocation(double x, double y);
    public static double distance(double x1, double y1, double x2, double y2) { return Math.hypot(x2 - x1, y2 - y1); }
    public double distance(double x, double y) { return distance(getX(), getY(), x, y); }
    public double distance(Point2D p) { return distance(p.getX(), p.getY()); }
    @Override public boolean equals(Object o) { return o instanceof Point2D && ((Point2D) o).getX() == getX() && ((Point2D) o).getY() == getY(); }
    @Override public int hashCode() { return java.lang.Double.hashCode(getX()) * 31 + java.lang.Double.hashCode(getY()); }
    @Override public String toString() { return "Point[" + getX() + "," + getY() + "]"; }
}
