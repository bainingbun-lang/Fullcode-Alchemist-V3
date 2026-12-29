package fca.swing;

public class JCheckBoxMenuItem extends JMenuItem {
    public JCheckBoxMenuItem() { this(""); }
    public JCheckBoxMenuItem(String text) { super(text); }
    public JCheckBoxMenuItem(String text, boolean state) { super(text); selected = state; }
    public boolean getState() { return selected; }
    public void setState(boolean state) { setSelected(state); }
    @Override protected boolean marked() { return true; }
    @Override protected void toggle() { setSelected(!selected); }
}
