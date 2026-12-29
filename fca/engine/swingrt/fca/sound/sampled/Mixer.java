package fca.sound.sampled;

public interface Mixer extends Line {
    class Info {
        public String getName() { return "Android"; }
        public String getVendor() { return "Android"; }
        public String getDescription() { return "Android audio output"; }
        public String getVersion() { return "1"; }
        @Override public String toString() { return getName(); }
    }
    Info getMixerInfo();
    Line getLine(Line.Info info) throws LineUnavailableException;
    boolean isLineSupported(Line.Info info);

    Mixer DEFAULT = new DefaultMixer();
}
