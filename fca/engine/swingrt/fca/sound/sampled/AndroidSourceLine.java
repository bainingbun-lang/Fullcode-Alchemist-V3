package fca.sound.sampled;

import android.media.AudioTrack;
import android.util.Log;

final class AndroidSourceLine extends AndroidLine implements SourceDataLine {
    private AudioTrack track;
    private int bufferSize;
    private long written, base;
    private volatile boolean running;
    private volatile int generation;

    AndroidSourceLine(AudioFormat wanted) { format = wanted; }

    public Line.Info getLineInfo() { return new DataLine.Info(SourceDataLine.class, format); }
    public void open() throws LineUnavailableException { open(format); }
    public void open(AudioFormat wanted) throws LineUnavailableException { open(wanted, AudioSystem.NOT_SPECIFIED); }

    public synchronized void open(AudioFormat wanted, int size) throws LineUnavailableException {
        if (track != null) return;
        format = wanted;
        int frames = size > 0 ? size / wanted.getFrameSize() : (int) wanted.getSampleRate() / 5;
        track = track(frames);
        bufferSize = Math.max(1, frames) * wanted.getFrameSize();
        written = base = 0;
        fire(LineEvent.Type.OPEN, 0);
    }

    public synchronized void start() {
        if (track == null || running) return;
        running = true;
        track.play();
        fire(LineEvent.Type.START, getLongFramePosition());
    }

    public synchronized void stop() {
        if (track == null || !running) return;
        running = false;
        generation++;
        track.pause();
        fire(LineEvent.Type.STOP, getLongFramePosition());
    }

    public int write(byte[] data, int offset, int length) {
        if (length % format.getFrameSize() != 0) throw new IllegalArgumentException("illegal request to write non-integral number of frames");
        if (offset < 0 || length < 0 || offset > data.length - length) throw new ArrayIndexOutOfBoundsException();
        short[] samples = Pcm.stereoOrMono(data, offset, length, format);
        amplify(samples, 0, samples.length);
        int channels = channels(), done = 0, started = generation;
        while (done < samples.length) {
            int sent;
            synchronized (this) {
                if (track == null || started != generation) break;
                boolean held = Output.suspended;
                if (running && !held && track.getPlayState() != AudioTrack.PLAYSTATE_PLAYING) track.play();
                if (running && held) track.pause();
                sent = track.write(samples, done, samples.length - done, AudioTrack.WRITE_NON_BLOCKING);
                if (sent < 0) {
                    Log.w("fca", "audio write " + sent);
                    break;
                }
                done += sent;
                written += sent / channels;
            }
            if (sent == 0) AndroidLine.pause(5);
        }
        return done / channels * format.getFrameSize();
    }

    public void drain() {
        long deadline = System.currentTimeMillis() + bufferSize * 1000L / (long) (format.getFrameRate() * format.getFrameSize()) + 2000;
        short[] quiet = null;
        int started = generation;
        while (System.currentTimeMillis() < deadline) {
            synchronized (this) {
                if (track == null || !running || started != generation) return;
                if (head(track) >= written) break;
                if (quiet == null) quiet = new short[256 * channels()];
                track.write(quiet, 0, quiet.length, AudioTrack.WRITE_NON_BLOCKING);
            }
            AndroidLine.pause(5);
        }
        synchronized (this) {
            if (track != null && running && started == generation) restart(written - base);
        }
    }

    private void restart(long position) {
        boolean playing = track.getPlayState() == AudioTrack.PLAYSTATE_PLAYING;
        track.pause();
        track.flush();
        written = 0;
        base = -position;
        if (playing) track.play();
    }

    public synchronized void flush() {
        if (track == null) return;
        generation++;
        restart(getLongFramePosition());
    }

    public synchronized void close() {
        if (track == null) return;
        stop();
        generation++;
        track.release();
        track = null;
        fire(LineEvent.Type.CLOSE, 0);
    }

    public synchronized boolean isOpen() { return track != null; }
    public boolean isRunning() { return running; }
    public boolean isActive() { return running; }
    public int getBufferSize() { return bufferSize; }

    public synchronized int available() {
        if (track == null) return 0;
        long queued = Math.max(0, written - base - getLongFramePosition());
        return (int) Math.max(0, bufferSize - queued * format.getFrameSize());
    }

    public synchronized long getLongFramePosition() {
        if (track == null) return 0;
        return Math.max(0, Math.min(head(track), written) - base);
    }
}
