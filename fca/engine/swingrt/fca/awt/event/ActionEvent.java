package fca.awt.event;

import fca.awt.AWTEvent;

public class ActionEvent extends AWTEvent {
    public static final int SHIFT_MASK = 1, CTRL_MASK = 2, META_MASK = 4, ALT_MASK = 8, ACTION_PERFORMED = 1001;
    private final String command;
    private final int modifiers;
    private final long when = System.currentTimeMillis();
    public ActionEvent(Object source, int id, String command) { this(source, id, command, 0); }
    public ActionEvent(Object source, int id, String command, int modifiers) { super(source, id); this.command = command; this.modifiers = modifiers; }
    public String getActionCommand() { return command; }
    public int getModifiers() { return modifiers; }
    public long getWhen() { return when; }
}
