package fca.swing;

import fca.awt.*;
import fca.awt.event.*;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

public abstract class AbstractButton extends JComponent implements SwingConstants {
    protected String text = "", command;
    protected Icon icon, selectedIcon, disabledIcon;
    protected boolean selected, armed, borderPainted = true, filled = true;
    protected int horizontal = CENTER, gap = 4;
    protected Insets margin;
    ButtonGroup group;
    private Action action;
    private final List<ActionListener> actionListeners = new CopyOnWriteArrayList<>();
    private final List<ItemListener> itemListeners = new CopyOnWriteArrayList<>();

    protected AbstractButton() { setOpaque(true); }
    public String getText() { return text; }
    public void setText(String value) { text = value == null ? "" : value; repaint(); }
    public String getLabel() { return text; }
    public void setLabel(String value) { setText(value); }
    public Icon getIcon() { return icon; }
    public void setIcon(Icon value) { icon = value; repaint(); }
    public void setSelectedIcon(Icon value) { selectedIcon = value; }
    public void setDisabledIcon(Icon value) { disabledIcon = value; }
    public void setRolloverIcon(Icon value) { }
    public void setPressedIcon(Icon value) { }
    public void setActionCommand(String value) { command = value; }
    public String getActionCommand() { return command != null ? command : text; }
    public void setMargin(Insets value) { margin = value; }
    public Insets getMargin() { return margin; }
    public void setFocusPainted(boolean value) { }
    public void setBorderPainted(boolean value) { borderPainted = value; }
    public void setContentAreaFilled(boolean value) { filled = value; }
    public void setRolloverEnabled(boolean value) { }
    public void setMnemonic(int key) { }
    public void setMnemonic(char key) { }
    public void setHorizontalAlignment(int value) { horizontal = value; }
    public void setVerticalAlignment(int value) { }
    public void setHorizontalTextPosition(int value) { }
    public void setVerticalTextPosition(int value) { }
    public void setIconTextGap(int value) { gap = value; }
    public void addActionListener(ActionListener l) { if (l != null) actionListeners.add(l); }
    public void removeActionListener(ActionListener l) { actionListeners.remove(l); }
    public ActionListener[] getActionListeners() { return actionListeners.toArray(new ActionListener[0]); }
    public void addItemListener(ItemListener l) { if (l != null) itemListeners.add(l); }
    public void removeItemListener(ItemListener l) { itemListeners.remove(l); }
    public void setAction(Action value) {
        action = value;
        if (value == null) return;
        Object name = value.getValue(Action.NAME);
        if (name != null) setText(name.toString());
        Object small = value.getValue(Action.SMALL_ICON);
        if (small instanceof Icon) setIcon((Icon) small);
    }
    public Action getAction() { return action; }
    public boolean isSelected() { return selected; }
    public void setSelected(boolean value) {
        if (value == selected || !value && group != null && group.getSelectionModel() == this) return;
        selected = value;
        if (value && group != null) group.select(this);
        fireItem();
        repaint();
    }
    void clearSelection() {
        if (!selected) return;
        selected = false;
        fireItem();
        repaint();
    }
    private void fireItem() {
        ItemEvent e = new ItemEvent(this, ItemEvent.ITEM_STATE_CHANGED, this, selected ? ItemEvent.SELECTED : ItemEvent.DESELECTED);
        for (ItemListener l : itemListeners) l.itemStateChanged(e);
    }
    public void doClick() { click(0); }
    public void doClick(int time) { click(0); }
    protected void click(int modifiers) {
        if (!isEnabled()) return;
        toggle();
        ActionEvent e = new ActionEvent(this, ActionEvent.ACTION_PERFORMED, getActionCommand(), modifiers);
        for (ActionListener l : actionListeners) l.actionPerformed(e);
        if (action != null) action.actionPerformed(e);
    }
    protected void toggle() { }

    @Override public boolean fcaWantsMouse() { return true; }
    @Override protected void processMouse(MouseEvent e) {
        super.processMouse(e);
        if (e.getButton() == MouseEvent.BUTTON1 && e.getID() == MouseEvent.MOUSE_PRESSED) {
            armed = isEnabled();
            repaint();
        } else if (e.getButton() == MouseEvent.BUTTON1 && e.getID() == MouseEvent.MOUSE_RELEASED) {
            boolean fire = armed && contains(e.getX(), e.getY());
            armed = false;
            repaint();
            if (fire) click(0);
        }
    }
    protected Insets padding() {
        Insets b = getBorder() == null ? new Insets(3, 3, 3, 3) : getBorder().getBorderInsets(this);
        Insets m = margin != null ? margin : new Insets(2, 12, 2, 12);
        return new Insets(b.top + m.top, b.left + m.left, b.bottom + m.bottom, b.right + m.right);
    }
    @Override public Insets getInsets() { return padding(); }
    @Override public Font getFont() { return font != null ? font : new Font(Font.DIALOG, Font.BOLD, 12); }
    @Override protected Dimension computeSize() {
        Dimension d = Painting.content(this, text, icon, gap);
        Insets i = padding();
        return new Dimension(d.width + i.left + i.right, Math.max(d.height, getFontMetrics(getFont()).getHeight()) + i.top + i.bottom);
    }
    @Override protected void paintComponent(Graphics g) {
        if (filled && isOpaque()) {
            Color base = isBackgroundSet() ? getBackground() : new Color(222, 229, 238);
            g.setColor(armed || selected && this.getClass() == JToggleButton.class ? base.darker() : base);
            g.fillRect(0, 0, width, height);
        }
        Icon shown = !isEnabled() && disabledIcon != null ? disabledIcon : selected && selectedIcon != null ? selectedIcon : icon;
        boolean squeeze = width < computeSize().width;
        Painting.label(this, g, text, shown, horizontal, CENTER, gap, squeeze ? new Insets(0, 0, 0, 0) : padding(), isEnabled());
    }
    @Override protected void paintBorder(Graphics g) {
        if (!borderPainted) return;
        if (getBorder() != null) {
            super.paintBorder(g);
        } else {
            g.setColor(new Color(122, 138, 153));
            g.drawRect(0, 0, width - 1, height - 1);
        }
    }
}
