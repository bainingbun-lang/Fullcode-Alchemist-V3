package fca.swing;

import fca.awt.Color;
import fca.awt.Font;
import fca.swing.border.*;

public class BorderFactory {
    public static Border createEmptyBorder() { return new EmptyBorder(0, 0, 0, 0); }
    public static Border createEmptyBorder(int top, int left, int bottom, int right) { return new EmptyBorder(top, left, bottom, right); }
    public static Border createLineBorder(Color color) { return new LineBorder(color); }
    public static Border createLineBorder(Color color, int thickness) { return new LineBorder(color, thickness); }
    public static Border createLineBorder(Color color, int thickness, boolean rounded) { return new LineBorder(color, thickness, rounded); }
    public static Border createEtchedBorder() { return new EtchedBorder(); }
    public static Border createEtchedBorder(int type) { return new EtchedBorder(type); }
    public static Border createBevelBorder(int type) { return new EtchedBorder(type); }
    public static Border createRaisedBevelBorder() { return new EtchedBorder(0); }
    public static Border createLoweredBevelBorder() { return new EtchedBorder(1); }
    public static TitledBorder createTitledBorder(String title) { return new TitledBorder(title); }
    public static TitledBorder createTitledBorder(Border border, String title) { return new TitledBorder(border, title); }
    public static TitledBorder createTitledBorder(Border border, String title, int justification, int position, Font font, Color color) {
        TitledBorder b = new TitledBorder(border, title);
        b.setTitleFont(font);
        b.setTitleColor(color);
        return b;
    }
    public static Border createCompoundBorder(Border outside, Border inside) { return new CompoundBorder(outside, inside); }
}
