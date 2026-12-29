package fca.swing;

import fca.awt.*;
import fca.desktop.Desktop;

public class JFrame extends Frame implements WindowConstants {
    private Container content;
    private JMenuBar bar;
    private int closing = HIDE_ON_CLOSE;
    public JFrame() { this(""); }
    public JFrame(String title) {
        super(title);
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
    public JMenuBar getJMenuBar() { return bar; }
    public void setJMenuBar(JMenuBar value) {
        if (bar != null) super.remove(bar);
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
    @Override public void setBackground(Color c) {
        super.setBackground(c);
        if (content != null) content.setBackground(c);
    }
    @Override public void doLayout() { RootContent.layout(this, bar, content); }
    @Override protected Dimension computeSize() { return RootContent.size(this, bar, content); }
    public void setDefaultCloseOperation(int operation) { closing = operation; }
    public int getDefaultCloseOperation() { return closing; }
    public static void setDefaultLookAndFeelDecorated(boolean value) { }
    @Override protected void fcaDefaultClose() {
        if (closing == EXIT_ON_CLOSE) Desktop.exit();
        else if (closing == HIDE_ON_CLOSE) { setVisible(false); Desktop.checkExit(); }
        else if (closing == DISPOSE_ON_CLOSE) dispose();
    }
}
