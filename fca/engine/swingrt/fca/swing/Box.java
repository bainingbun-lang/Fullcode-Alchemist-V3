package fca.swing;

import fca.awt.*;

public class Box extends JComponent {
    public Box(int axis) { setLayout(new BoxLayout(this, axis)); }
    public static Box createHorizontalBox() { return new Box(BoxLayout.X_AXIS); }
    public static Box createVerticalBox() { return new Box(BoxLayout.Y_AXIS); }
    public static Component createRigidArea(Dimension d) { return new Filler(d, d); }
    public static Component createHorizontalStrut(int w) { return new Filler(new Dimension(w, 0), new Dimension(w, 32767)); }
    public static Component createVerticalStrut(int h) { return new Filler(new Dimension(0, h), new Dimension(32767, h)); }
    public static Component createGlue() { return new Filler(new Dimension(), new Dimension(32767, 32767)); }
    public static Component createHorizontalGlue() { return new Filler(new Dimension(), new Dimension(32767, 0)); }
    public static Component createVerticalGlue() { return new Filler(new Dimension(), new Dimension(0, 32767)); }

    private static final class Filler extends JComponent {
        Filler(Dimension size, Dimension max) {
            setPreferredSize(size);
            setMaximumSize(max);
        }
    }
}
