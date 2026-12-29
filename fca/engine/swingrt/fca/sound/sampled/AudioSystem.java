package fca.sound.sampled;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URL;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public class AudioSystem {
    public static final int NOT_SPECIFIED = -1;

    public static AudioInputStream getAudioInputStream(InputStream stream) throws UnsupportedAudioFileException, IOException {
        if (stream instanceof AudioInputStream) return (AudioInputStream) stream;
        return Container.read(stream).audio;
    }
    public static AudioInputStream getAudioInputStream(File file) throws UnsupportedAudioFileException, IOException {
        return opened(fca.desktop.Env.open(file.getPath()));
    }
    public static AudioInputStream getAudioInputStream(URL url) throws UnsupportedAudioFileException, IOException {
        return opened(open(url));
    }
    private static AudioInputStream opened(InputStream in) throws UnsupportedAudioFileException, IOException {
        try { return Container.read(in).audio; }
        catch (UnsupportedAudioFileException | IOException e) {
            in.close();
            throw e;
        }
    }
    private static InputStream open(URL url) throws IOException {
        if (!"file".equals(url.getProtocol())) return url.openStream();
        String path = url.getPath();
        try { path = url.toURI().getPath(); }
        catch (java.net.URISyntaxException e) { android.util.Log.w("fca", "url " + url, e); }
        return fca.desktop.Env.open(path);
    }

    public static AudioFileFormat getAudioFileFormat(InputStream stream) throws UnsupportedAudioFileException, IOException {
        Container found = Container.read(stream);
        return new AudioFileFormat(found.type, found.audio.getFormat(), (int) found.audio.getFrameLength());
    }
    public static AudioFileFormat getAudioFileFormat(File file) throws UnsupportedAudioFileException, IOException {
        try (InputStream in = fca.desktop.Env.open(file.getPath())) { return getAudioFileFormat(in); }
    }
    public static AudioFileFormat getAudioFileFormat(URL url) throws UnsupportedAudioFileException, IOException {
        try (InputStream in = open(url)) { return getAudioFileFormat(in); }
    }

    public static boolean isConversionSupported(AudioFormat target, AudioFormat source) {
        return target.getChannels() != 0 && source.getChannels() > 0 && source.getSampleSizeInBits() > 0;
    }
    public static boolean isConversionSupported(AudioFormat.Encoding target, AudioFormat source) {
        return source.getChannels() > 0;
    }
    public static AudioInputStream getAudioInputStream(AudioFormat.Encoding target, AudioInputStream source) {
        AudioFormat f = source.getFormat();
        int bits = target.equals(AudioFormat.Encoding.PCM_FLOAT) ? 32 : f.getSampleSizeInBits() <= 8 ? 16 : f.getSampleSizeInBits();
        return getAudioInputStream(new AudioFormat(target, f.getSampleRate(), bits, f.getChannels(),
                (bits + 7) / 8 * f.getChannels(), f.getFrameRate(), false), source);
    }
    public static AudioInputStream getAudioInputStream(AudioFormat target, AudioInputStream source) {
        AudioFormat from = source.getFormat();
        float rate = target.getSampleRate() > 0 ? target.getSampleRate() : from.getSampleRate();
        int channels = target.getChannels() > 0 ? target.getChannels() : from.getChannels();
        int bits = target.getSampleSizeInBits() > 0 ? target.getSampleSizeInBits() : from.getSampleSizeInBits();
        AudioFormat to = new AudioFormat(target.getEncoding(), rate, bits, channels, (bits + 7) / 8 * channels, rate, target.isBigEndian());
        if (to.getEncoding().equals(AudioFormat.Encoding.ULAW) || to.getEncoding().equals(AudioFormat.Encoding.ALAW))
            throw new IllegalArgumentException("Unsupported conversion to " + to);
        try {
            byte[] data = Container.all(source);
            float[] in = Pcm.decode(data, 0, data.length - data.length % from.getFrameSize(), from);
            int inChannels = from.getChannels(), frames = in.length / inChannels;
            double step = from.getSampleRate() / rate;
            int count = (int) Math.floor(frames / step);
            float[] out = new float[count * channels];
            for (int i = 0; i < count; i++) {
                double at = i * step;
                int a = (int) at, b = Math.min(frames - 1, a + 1);
                float part = (float) (at - a);
                for (int c = 0; c < channels; c++) {
                    float value;
                    if (channels == 1 && inChannels > 1) {
                        value = 0;
                        for (int k = 0; k < inChannels; k++) value += in[a * inChannels + k] * (1 - part) + in[b * inChannels + k] * part;
                        value /= inChannels;
                    } else {
                        int k = Math.min(c, inChannels - 1);
                        value = in[a * inChannels + k] * (1 - part) + in[b * inChannels + k] * part;
                    }
                    out[i * channels + c] = value;
                }
            }
            return new AudioInputStream(new ByteArrayInputStream(Pcm.encode(out, to)), to, count);
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    public static int write(AudioInputStream stream, AudioFileFormat.Type type, OutputStream out) throws IOException {
        if (!AudioFileFormat.Type.WAVE.equals(type)) throw new IllegalArgumentException("only WAVE files are written");
        AudioFormat f = stream.getFormat();
        int bits = f.getSampleSizeInBits(), channels = f.getChannels(), rate = (int) f.getSampleRate();
        AudioFormat.Encoding encoding = bits <= 8 ? AudioFormat.Encoding.PCM_UNSIGNED : AudioFormat.Encoding.PCM_SIGNED;
        AudioFormat to = new AudioFormat(encoding, rate, bits, channels, (bits + 7) / 8 * channels, rate, false);
        byte[] data = Container.all(getAudioInputStream(to, stream));
        ByteBuffer head = ByteBuffer.allocate(44).order(ByteOrder.LITTLE_ENDIAN);
        head.putInt(0x46464952).putInt(36 + data.length).putInt(0x45564157).putInt(0x20746d66).putInt(16)
                .putShort((short) 1).putShort((short) channels).putInt(rate).putInt(rate * to.getFrameSize())
                .putShort((short) to.getFrameSize()).putShort((short) bits).putInt(0x61746164).putInt(data.length);
        out.write(head.array());
        out.write(data);
        out.flush();
        return 44 + data.length;
    }
    public static int write(AudioInputStream stream, AudioFileFormat.Type type, File file) throws IOException {
        File target = file.isAbsolute() ? file : new File(fca.desktop.Env.files(), file.getPath());
        try (OutputStream out = new FileOutputStream(target)) { return write(stream, type, out); }
    }

    public static Clip getClip() throws LineUnavailableException { return new AndroidClip(); }
    public static Clip getClip(Mixer.Info mixer) throws LineUnavailableException { return new AndroidClip(); }
    public static SourceDataLine getSourceDataLine(AudioFormat format) throws LineUnavailableException { return new AndroidSourceLine(format); }
    public static SourceDataLine getSourceDataLine(AudioFormat format, Mixer.Info mixer) throws LineUnavailableException {
        return new AndroidSourceLine(format);
    }
    public static TargetDataLine getTargetDataLine(AudioFormat format) throws LineUnavailableException {
        throw new LineUnavailableException("recording is not available");
    }
    public static boolean isLineSupported(Line.Info info) {
        Class<?> kind = info.getLineClass();
        return kind == Clip.class || kind == SourceDataLine.class;
    }
    public static Line getLine(Line.Info info) throws LineUnavailableException {
        if (info.getLineClass() == Clip.class) return new AndroidClip();
        if (info.getLineClass() == SourceDataLine.class) {
            AudioFormat[] formats = info instanceof DataLine.Info ? ((DataLine.Info) info).getFormats() : new AudioFormat[0];
            return new AndroidSourceLine(formats.length > 0 ? formats[0] : new AudioFormat(44100, 16, 2, true, false));
        }
        if (info.getLineClass() == TargetDataLine.class) throw new LineUnavailableException("recording is not available");
        throw new IllegalArgumentException("No line matching " + info);
    }
    public static Mixer.Info[] getMixerInfo() { return new Mixer.Info[]{Mixer.DEFAULT.getMixerInfo()}; }
    public static Mixer getMixer(Mixer.Info info) { return Mixer.DEFAULT; }
}
