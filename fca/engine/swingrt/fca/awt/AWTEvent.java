package fca.awt;

public class AWTEvent extends java.util.EventObject {
    protected final int id;
    private boolean consumed;
    public AWTEvent(Object source, int id) { super(source); this.id = id; }
    public int getID() { return id; }
    public void consume() { consumed = true; }
    public boolean isConsumed() { return consumed; }
}
