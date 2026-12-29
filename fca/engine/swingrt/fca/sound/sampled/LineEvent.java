package fca.sound.sampled;

public class LineEvent extends java.util.EventObject {
    public static class Type {
        public static final Type OPEN = new Type("Open");
        public static final Type CLOSE = new Type("Close");
        public static final Type START = new Type("Start");
        public static final Type STOP = new Type("Stop");
        private final String name;
        protected Type(String name) { this.name = name; }
        @Override public String toString() { return name; }
    }

    private final Type type;
    private final long position;

    public LineEvent(Line line, Type type, long position) {
        super(line);
        this.type = type;
        this.position = position;
    }
    public final Line getLine() { return (Line) getSource(); }
    public final Type getType() { return type; }
    public final long getFramePosition() { return position; }
}
