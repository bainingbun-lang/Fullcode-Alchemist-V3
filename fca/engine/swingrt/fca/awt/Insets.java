package fca.awt;

public class Insets implements Cloneable, java.io.Serializable {
    public int top, left, bottom, right;
    public Insets(int top, int left, int bottom, int right) { set(top, left, bottom, right); }
    public void set(int top, int left, int bottom, int right) { this.top = top; this.left = left; this.bottom = bottom; this.right = right; }
    @Override public Object clone() { return new Insets(top, left, bottom, right); }
}
