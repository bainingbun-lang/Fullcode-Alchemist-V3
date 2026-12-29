package fca.sound.sampled;

final class DefaultMixer implements Mixer {
    private final Mixer.Info info = new Mixer.Info();
    public Mixer.Info getMixerInfo() { return info; }
    public Line getLine(Line.Info wanted) throws LineUnavailableException { return AudioSystem.getLine(wanted); }
    public boolean isLineSupported(Line.Info wanted) { return AudioSystem.isLineSupported(wanted); }
    public Line.Info getLineInfo() { return new Line.Info(Mixer.class); }
    public void open() { }
    public void close() { }
    public boolean isOpen() { return true; }
    public Control[] getControls() { return new Control[0]; }
    public boolean isControlSupported(Control.Type control) { return false; }
    public Control getControl(Control.Type control) { throw new IllegalArgumentException("Unsupported control type: " + control); }
    public void addLineListener(LineListener listener) { }
    public void removeLineListener(LineListener listener) { }
}
