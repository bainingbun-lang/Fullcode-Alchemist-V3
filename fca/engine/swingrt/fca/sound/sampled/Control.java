package fca.sound.sampled;

public abstract class Control {
    public static class Type {
        private final String name;
        protected Type(String name) { this.name = name; }
        @Override public final String toString() { return name; }
    }

    private final Type type;
    protected Control(Type type) { this.type = type; }
    public Type getType() { return type; }
    @Override public String toString() { return type + " control"; }
}
