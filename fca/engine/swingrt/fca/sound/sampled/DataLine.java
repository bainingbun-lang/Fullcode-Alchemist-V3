package fca.sound.sampled;

public interface DataLine extends Line {
    void drain();
    void flush();
    void start();
    void stop();
    boolean isRunning();
    boolean isActive();
    AudioFormat getFormat();
    int getBufferSize();
    int available();
    int getFramePosition();
    long getLongFramePosition();
    long getMicrosecondPosition();
    float getLevel();

    class Info extends Line.Info {
        private final AudioFormat[] formats;
        private final int min, max;
        public Info(Class<?> lineClass, AudioFormat[] formats, int min, int max) {
            super(lineClass);
            this.formats = formats == null ? new AudioFormat[0] : formats.clone();
            this.min = min;
            this.max = max;
        }
        public Info(Class<?> lineClass, AudioFormat format) {
            this(lineClass, format == null ? null : new AudioFormat[]{format}, AudioSystem.NOT_SPECIFIED, AudioSystem.NOT_SPECIFIED);
        }
        public Info(Class<?> lineClass, AudioFormat format, int size) {
            this(lineClass, format == null ? null : new AudioFormat[]{format}, size, size);
        }
        public AudioFormat[] getFormats() { return formats.clone(); }
        public int getMinBufferSize() { return min; }
        public int getMaxBufferSize() { return max; }
        public boolean isFormatSupported(AudioFormat format) {
            for (AudioFormat f : formats) if (format.matches(f)) return true;
            return false;
        }
    }
}
