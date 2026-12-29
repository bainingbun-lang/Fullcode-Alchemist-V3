package fca.swing;

import fca.awt.*;
import fca.awt.event.MouseEvent;
import fca.desktop.Desktop;

public abstract class JTextComponent extends JComponent {
    protected String text = "";
    protected boolean editable = true;
    protected int columns;
    protected JTextComponent() { setOpaque(true); setBorder(BorderFactory.createLineBorder(new Color(122, 138, 153))); }
    public String getText() { return text; }
    public void setText(String value) { text = value == null ? "" : value; repaint(); }
    public void setEditable(boolean value) { editable = value; }
    public boolean isEditable() { return editable; }
    public void setCaretPosition(int position) { }
    public void selectAll() { }
    public void setColumns(int value) { columns = value; }
    public void setMargin(Insets margin) { }
    @Override public Color getBackground() { return background != null ? background : Color.white; }
    @Override public boolean fcaWantsMouse() { return true; }
    protected boolean secret() { return false; }
    protected boolean multiline() { return false; }
    protected void accept() { }
    @Override protected void processMouse(MouseEvent e) {
        super.processMouse(e);
        if (e.getID() == MouseEvent.MOUSE_CLICKED && editable && isEnabled()) {
            requestFocus();
            Desktop.prompt(text, secret(), multiline(), value -> {
                setText(value);
                accept();
            });
        }
    }
}
