package fca.sound.sampled;

public abstract class FloatControl extends Control {
    public static class Type extends Control.Type {
        public static final Type MASTER_GAIN = new Type("Master Gain");
        public static final Type AUX_SEND = new Type("AUX Send");
        public static final Type AUX_RETURN = new Type("AUX Return");
        public static final Type REVERB_SEND = new Type("Reverb Send");
        public static final Type REVERB_RETURN = new Type("Reverb Return");
        public static final Type VOLUME = new Type("Volume");
        public static final Type PAN = new Type("Pan");
        public static final Type BALANCE = new Type("Balance");
        public static final Type SAMPLE_RATE = new Type("Sample Rate");
        protected Type(String name) { super(name); }
    }

    private final float minimum, maximum, precision;
    private final int period;
    private final String units;
    private volatile float value;

    protected FloatControl(Type type, float minimum, float maximum, float precision, int period, float value, String units) {
        super(type);
        this.minimum = minimum;
        this.maximum = maximum;
        this.precision = precision;
        this.period = period;
        this.value = value;
        this.units = units;
    }
    public void setValue(float newValue) {
        if (!(newValue >= minimum && newValue <= maximum))
            throw new IllegalArgumentException("Requested value " + newValue + " is outside " + minimum + ".." + maximum);
        value = newValue;
    }
    public float getValue() { return value; }
    public float getMaximum() { return maximum; }
    public float getMinimum() { return minimum; }
    public String getUnits() { return units; }
    public String getMinLabel() { return ""; }
    public String getMidLabel() { return ""; }
    public String getMaxLabel() { return ""; }
    public float getPrecision() { return precision; }
    public int getUpdatePeriod() { return period; }
    public void shift(float from, float to, int microseconds) { setValue(to); }
}
