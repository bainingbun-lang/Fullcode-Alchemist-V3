package fca.swing;

import fca.awt.*;

public class JDialog extends Dialog implements WindowConstants {
    private Container content;
    private JMenuBar bar;
    private int closing = HIDE_ON_CLOSE;
    public JDialog() { this((Window) null, "", ModalityType.MODELESS); }
    public JDialog(Frame owner) { this(owner, "", false); }
    public JDialog(Frame owner, boolean modal) { this(owner, "", modal); }
    public JDialog(Frame owner, String title) { this(owner, title, false); }
    public JDialog(Frame owner, String title, boolean modal) { this((Window) owner, title, modal ? ModalityType.APPLICATION_MODAL : ModalityType.MODELESS); }
    public JDialog(Dialog owner, String title, boolean modal) { this((Window) owner, title, modal ? ModalityType.APPLICATION_MODAL : ModalityType.MODELESS); }
    public JDialog(Window owner) { this(owner, "", ModalityType.MODELESS); }
    public JDialog(Window owner, ModalityType type) { this(owner, "", type); }
    public JDialog(Window owner, String title) { this(owner, title, ModalityType.MODELESS); }
    public JDialog(Window owner, String title, ModalityType type) {
        super(owner, title, type);
        JPanel panel = new JPanel(new BorderLayout());
        content = panel;
        super.addImpl(panel, null, -1);
    }
    public Container getContentPane() { return content; }
    public void setContentPane(Container value) {
        super.remove(content);
        content = value;
        super.addImpl(value, null, -1);
    }
    public void setJMenuBar(JMenuBar value) {
        bar = value;
        if (value != null) super.addImpl(value, null, 0);
    }
    @Override protected void addImpl(Component c, Object constraints, int index) { content.add(c, constraints, index); }
    @Override public void remove(Component c) {
        if (c == content || c == bar) super.remove(c);
        else content.remove(c);
    }
    @Override public void removeAll() { content.removeAll(); }
    @Override public void setLayout(LayoutManager manager) {
        if (content == null) super.setLayout(manager);
        else content.setLayout(manager);
    }
    @Override public void doLayout() { RootContent.layout(this, bar, content); }
    @Override protected Dimension computeSize() { return RootContent.size(this, bar, content); }
    public void setDefaultCloseOperation(int operation) { closing = operation; }
    @Override protected void fcaDefaultClose() {
        if (closing == HIDE_ON_CLOSE) setVisible(false);
        else if (closing == DISPOSE_ON_CLOSE) dispose();
        else if (closing == EXIT_ON_CLOSE) fca.desktop.Desktop.exit();
    }
}
