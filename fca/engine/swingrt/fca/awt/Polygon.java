package fca.awt;

import android.graphics.Path;
import android.graphics.RectF;

public class Polygon implements Shape, java.io.Serializable {
    public int npoints;
    public int[] xpoints, ypoints;
    public Polygon() { xpoints = new int[4]; ypoints = new int[4]; }
    public Polygon(int[] x, int[] y, int n) { xpoints = java.util.Arrays.copyOf(x, n); ypoints = java.util.Arrays.copyOf(y, n); npoints = n; }
    public void addPoint(int x, int y) {
        if (npoints >= xpoints.length) {
            xpoints = java.util.Arrays.copyOf(xpoints, npoints * 2 + 4);
            ypoints = java.util.Arrays.copyOf(ypoints, npoints * 2 + 4);
        }
        xpoints[npoints] = x;
        ypoints[npoints++] = y;
    }
    public void reset() { npoints = 0; }
    public void translate(int dx, int dy) { for (int i = 0; i < npoints; i++) { xpoints[i] += dx; ypoints[i] += dy; } }
    public android.graphics.Path fcaPath() {
        Path path = new Path();
        for (int i = 0; i < npoints; i++) {
            if (i == 0) path.moveTo(xpoints[i], ypoints[i]);
            else path.lineTo(xpoints[i], ypoints[i]);
        }
        path.close();
        return path;
    }
    public Rectangle getBounds() {
        RectF b = new RectF();
        fcaPath().computeBounds(b, true);
        return new Rectangle((int) b.left, (int) b.top, (int) b.width(), (int) b.height());
    }
    public boolean contains(int x, int y) { return contains((double) x, (double) y); }
    public boolean contains(Point p) { return contains(p.x, p.y); }
    public boolean contains(double x, double y) {
        boolean inside = false;
        for (int i = 0, j = npoints - 1; i < npoints; j = i++) {
            if ((ypoints[i] > y) != (ypoints[j] > y)
                    && x < (double) (xpoints[j] - xpoints[i]) * (y - ypoints[i]) / (ypoints[j] - ypoints[i]) + xpoints[i]) inside = !inside;
        }
        return inside;
    }
}
