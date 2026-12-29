package fca.swing;

public class JToggleButton extends AbstractButton {
    public JToggleButton() { }
    public JToggleButton(String text) { setText(text); }
    public JToggleButton(String text, boolean selected) { setText(text); this.selected = selected; }
    public JToggleButton(Icon icon) { setIcon(icon); }
    @Override protected void toggle() { setSelected(!selected); }
}
