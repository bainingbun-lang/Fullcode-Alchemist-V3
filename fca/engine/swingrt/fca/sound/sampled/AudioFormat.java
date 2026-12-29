package fca.sound.sampled;

import java.util.HashMap;
import java.util.Map;

public class AudioFormat {
    public static class Encoding {
        public static final Encoding PCM_SIGNED = new Encoding("PCM_SIGNED");
        public static final Encoding PCM_UNSIGNED = new Encoding("PCM_UNSIGNED");
        public static final Encoding PCM_FLOAT = new Encoding("PCM_FLOAT");
        public static final Encoding ULAW = new Encoding("ULAW");
        public static final Encoding ALAW = new Encoding("ALAW");
        private final String name;
        public Encoding(String name) { this.name = name; }
        @Override public final boolean equals(Object o) { return o instanceof Encoding && ((Encoding) o).name.equals(name); }
        @Override public final int hashCode() { return name.hashCode(); }
        @Override public final String toString() { return name; }
    }

    protected Encoding encoding;
    protected float sampleRate, frameRate;
    protected int sampleSizeInBits, channels, frameSize;
    protected boolean bigEndian;
    private Map<String, Object> properties = new HashMap<>();

    public AudioFormat(Encoding encoding, float sampleRate, int bits, int channels, int frameSize, float frameRate, boolean bigEndian) {
        this.encoding = encoding;
        this.sampleRate = sampleRate;
        this.sampleSizeInBits = bits;
        this.channels = channels;
        this.frameSize = frameSize;
        this.frameRate = frameRate;
        this.bigEndian = bigEndian;
    }
    public AudioFormat(Encoding encoding, float sampleRate, int bits, int channels, int frameSize, float frameRate,
                       boolean bigEndian, Map<String, Object> properties) {
        this(encoding, sampleRate, bits, channels, frameSize, frameRate, bigEndian);
        if (properties != null) this.properties = new HashMap<>(properties);
    }
    public AudioFormat(float sampleRate, int bits, int channels, boolean signed, boolean bigEndian) {
        this(signed ? Encoding.PCM_SIGNED : Encoding.PCM_UNSIGNED, sampleRate, bits, channels,
                channels == -1 || bits == -1 ? -1 : (bits + 7) / 8 * channels, sampleRate, bigEndian);
    }
    public Encoding getEncoding() { return encoding; }
    public float getSampleRate() { return sampleRate; }
    public int getSampleSizeInBits() { return sampleSizeInBits; }
    public int getChannels() { return channels; }
    public int getFrameSize() { return frameSize; }
    public float getFrameRate() { return frameRate; }
    public boolean isBigEndian() { return bigEndian; }
    public Map<String, Object> properties() { return new HashMap<>(properties); }
    public Object getProperty(String key) { return properties.get(key); }
    public boolean matches(AudioFormat other) {
        return other.encoding.equals(encoding) && other.channels == channels && other.sampleSizeInBits == sampleSizeInBits
                && (sampleRate == -1 || other.sampleRate == sampleRate) && (sampleSizeInBits <= 8 || other.bigEndian == bigEndian);
    }
    @Override public String toString() {
        return encoding + " " + sampleRate + " Hz, " + sampleSizeInBits + " bit, " + channels + " channels" + (bigEndian ? ", big-endian" : "");
    }
}
