package fca.awt;

public interface Shape {
    Rectangle getBounds();
    boolean contains(double x, double y);
    android.graphics.Path fcaPath();
}
