package fca.sound.sampled;

import android.media.AudioAttributes;
import android.media.AudioTrack;
import android.util.Log;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

abstract class AndroidLine implements DataLine {
    private static final ExecutorService EVENTS = Executors.newSingleThreadExecutor(task -> {
        Thread thread = new Thread(task, "fca-line-events");
        thread.setDaemon(true);
        return thread;
    });
    private final List<LineListener> listeners = new CopyOnWriteArrayList<>();
    protected volatile AudioFormat format;
    private final FloatControl gain = new FloatControl(FloatControl.Type.MASTER_GAIN, -80f, 6.0206f, 0.0625f, -1, 0f, "dB") { };
    private final FloatControl volume = new FloatControl(FloatControl.Type.VOLUME, 0f, 1f, 1f / 128, -1, 1f, "") { };
    private final FloatControl balance = new FloatControl(FloatControl.Type.BALANCE, -1f, 1f, 1f / 128, -1, 0f, "") { };
    private final FloatControl pan = new FloatControl(FloatControl.Type.PAN, -1f, 1f, 1f / 128, -1, 0f, "") { };
    private final BooleanControl mute = new BooleanControl(BooleanControl.Type.MUTE, false) { };

    public Control[] getControls() { return isOpen() ? new Control[]{gain, volume, balance, pan, mute} : new Control[0]; }
    public boolean isControlSupported(Control.Type type) {
        for (Control c : getControls()) if (c.getType() == type) return true;
        return false;
    }
    public Control getControl(Control.Type type) {
        for (Control c : getControls()) if (c.getType() == type) return c;
        throw new IllegalArgumentException("Unsupported control type: " + type);
    }
    public void addLineListener(LineListener listener) { if (listener != null) listeners.add(listener); }
    public void removeLineListener(LineListener listener) { listeners.remove(listener); }
    protected void fire(LineEvent.Type type, long position) {
        if (listeners.isEmpty()) return;
        LineEvent event = new LineEvent(this, type, position);
        EVENTS.execute(() -> {
            for (LineListener listener : listeners) {
                try { listener.update(event); }
                catch (RuntimeException e) { Log.e("fca", "line listener", e); }
            }
        });
    }

    protected int channels() { return Math.min(2, format.getChannels()); }

    protected void amplify(short[] samples, int offset, int count) {
        float level = mute.getValue() ? 0f : (float) Math.pow(10, gain.getValue() / 20) * volume.getValue();
        float side = balance.getValue() != 0 ? balance.getValue() : pan.getValue();
        boolean stereo = channels() == 2;
        if (level == 1f && (!stereo || side == 0)) return;
        float left = level * Math.min(1f, 1f - side), right = level * Math.min(1f, 1f + side);
        for (int i = offset; i < offset + count; i++) {
            float factor = !stereo ? level : (i & 1) == 0 ? left : right;
            samples[i] = (short) Math.max(-32768, Math.min(32767, Math.round(samples[i] * factor)));
        }
    }

    protected AudioTrack track(int wantedFrames) throws LineUnavailableException {
        int rate = Math.round(format.getSampleRate());
        int mask = channels() == 2 ? android.media.AudioFormat.CHANNEL_OUT_STEREO : android.media.AudioFormat.CHANNEL_OUT_MONO;
        try {
            int minimum = AudioTrack.getMinBufferSize(rate, mask, android.media.AudioFormat.ENCODING_PCM_16BIT);
            AudioTrack created = new AudioTrack.Builder()
                    .setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_GAME).build())
                    .setAudioFormat(new android.media.AudioFormat.Builder()
                            .setEncoding(android.media.AudioFormat.ENCODING_PCM_16BIT).setSampleRate(rate).setChannelMask(mask).build())
                    .setTransferMode(AudioTrack.MODE_STREAM)
                    .setBufferSizeInBytes(Math.max(minimum, wantedFrames * channels() * 2))
                    .build();
            if (created.getState() != AudioTrack.STATE_INITIALIZED) {
                created.release();
                throw new LineUnavailableException("audio output unavailable");
            }
            return created;
        } catch (IllegalArgumentException | UnsupportedOperationException e) {
            throw new LineUnavailableException("unsupported audio format: " + format);
        }
    }

    protected static long head(AudioTrack track) { return track.getPlaybackHeadPosition() & 0xffffffffL; }

    protected static void pause(long millis) {
        try { Thread.sleep(millis); }
        catch (InterruptedException e) { Thread.currentThread().interrupt(); }
    }

    public AudioFormat getFormat() { return format; }
    public float getLevel() { return AudioSystem.NOT_SPECIFIED; }
    public int getFramePosition() { return (int) getLongFramePosition(); }
    public long getMicrosecondPosition() {
        return format == null ? 0 : (long) (getLongFramePosition() * 1_000_000.0 / format.getFrameRate());
    }
}
