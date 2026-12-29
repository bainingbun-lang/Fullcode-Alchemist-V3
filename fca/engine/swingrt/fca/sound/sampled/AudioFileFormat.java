package fca.sound.sampled;

public class AudioFileFormat {
    public static class Type {
        public static final Type WAVE = new Type("WAVE", "wav");
        public static final Type AU = new Type("AU", "au");
        public static final Type AIFF = new Type("AIFF", "aif");
        public static final Type AIFC = new Type("AIFF-C", "aifc");
        private final String name, extension;
        public Type(String name, String extension) { this.name = name; this.extension = extension; }
        public String getExtension() { return extension; }
        @Override public final boolean equals(Object o) { return o instanceof Type && ((Type) o).name.equals(name); }
        @Override public final int hashCode() { return name.hashCode(); }
        @Override public final String toString() { return name; }
    }

    private final Type type;
    private final AudioFormat format;
    private final int frames;

    public AudioFileFormat(Type type, AudioFormat format, int frames) { this.type = type; this.format = format; this.frames = frames; }
    public Type getType() { return type; }
    public AudioFormat getFormat() { return format; }
    public int getFrameLength() { return frames; }
    public int getByteLength() { return AudioSystem.NOT_SPECIFIED; }
}
