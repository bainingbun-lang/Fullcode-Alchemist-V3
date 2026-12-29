package fca.awt;

public abstract class MenuComponent implements java.io.Serializable {
    private Font font;
    private String name;
    Object parent;
    public Font getFont() { return font; }
    public void setFont(Font value) { font = value; }
    public String getName() { return name; }
    public void setName(String value) { name = value; }
    public Object getParent() { return parent; }
}
