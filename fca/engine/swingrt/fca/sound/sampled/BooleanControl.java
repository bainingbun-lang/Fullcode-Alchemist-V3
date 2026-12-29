package fca.sound.sampled;

public abstract class BooleanControl extends Control {
    public static class Type extends Control.Type {
        public static final Type MUTE = new Type("Mute");
        public static final Type APPLY_REVERB = new Type("Apply Reverb");
        protected Type(String name) { super(name); }
    }

    private volatile boolean value;
    protected BooleanControl(Type type, boolean initial) {
        super(type);
        value = initial;
    }
    public void setValue(boolean newValue) { value = newValue; }
    public boolean getValue() { return value; }
    public String getStateLabel(boolean state) { return Boolean.toString(state); }
}
