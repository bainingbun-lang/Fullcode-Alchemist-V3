package fca.swing;

public class JPasswordField extends JTextField {
    public JPasswordField() { }
    public JPasswordField(int columns) { super(columns); }
    public JPasswordField(String text) { super(text); }
    public char[] getPassword() { return text.toCharArray(); }
    @Override protected boolean secret() { return true; }
    @Override protected String shown() { return text.replaceAll(".", "•"); }
}
