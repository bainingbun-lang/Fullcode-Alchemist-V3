package fca.swing;

public class JRadioButtonMenuItem extends JMenuItem {
    public JRadioButtonMenuItem() { this(""); }
    public JRadioButtonMenuItem(String text) { super(text); }
    public JRadioButtonMenuItem(String text, boolean state) { super(text); selected = state; }
    @Override protected boolean marked() { return true; }
    @Override protected void toggle() { setSelected(true); }
}
