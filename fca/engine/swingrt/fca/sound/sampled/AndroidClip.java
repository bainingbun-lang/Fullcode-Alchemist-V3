package fca.sound.sampled;

import android.media.AudioTrack;
import android.util.Log;
import java.io.IOException;

final class AndroidClip extends AndroidLine implements Clip {
    private short[] samples;
    private int frames, position, loopStart, loopEnd = -1, loops;
    private volatile Playback playing;

    private final class Playback extends Thread {
        private final int from = position, count = loops, start = loopStart, end = end();
        private final AudioTrack track;
        private final short[] data = samples;
        private final int size = frames;
        private volatile boolean cancelled;
        private long played;

        Playback(AudioTrack track) {
            super("fca-clip");
            this.track = track;
            setDaemon(true);
        }

        int at(long done) {
            long first = end - from, span = end - start;
            if (count != 0 && from < end && done >= first && span > 0) {
                long after = done - first;
                long turns = after / span + 1;
                if (count < 0 || turns <= count) return (int) (start + after % span);
                return (int) Math.min(size, end + after - (long) count * span);
            }
            return (int) Math.min(size, from + done);
        }

        @Override public void run() {
            int channels = channels(), cursor = from, remaining = count;
            short[] chunk = new short[Math.max(1, (int) format.getSampleRate() / 50) * channels];
            long total = count < 0 ? Long.MAX_VALUE
                    : size - from + (from < end ? (long) count * (end - start) : 0);
            boolean paused = false;
            long written = 0;
            int pending = 0, offset = 0;
            try {
                track.play();
                while (!cancelled) {
                    if (Output.suspended != paused) {
                        paused = Output.suspended;
                        if (paused) track.pause();
                        else track.play();
                    }
                    if (paused) {
                        AndroidLine.pause(50);
                        continue;
                    }
                    if (pending == 0) {
                        int stop = remaining != 0 && cursor < end ? end : size;
                        int take = Math.min(chunk.length / channels, stop - cursor);
                        if (take > 0) {
                            System.arraycopy(data, cursor * channels, chunk, 0, take * channels);
                            amplify(chunk, 0, take * channels);
                            cursor += take;
                            if (remaining != 0 && cursor == end) {
                                cursor = start;
                                if (remaining > 0) remaining--;
                            }
                        } else {
                            java.util.Arrays.fill(chunk, (short) 0);
                            take = chunk.length / channels;
                        }
                        pending = take * channels;
                        offset = 0;
                    }
                    int sent = track.write(chunk, offset, pending, AudioTrack.WRITE_NON_BLOCKING);
                    if (sent < 0) break;
                    offset += sent;
                    pending -= sent;
                    written += sent / channels;
                    played = Math.min(total, head(track));
                    if (played >= total) break;
                    if (sent == 0) AndroidLine.pause(5);
                }
            } catch (IllegalStateException e) {
                Log.w("fca", "clip", e);
            }
            finished(this);
        }
    }

    private int end() { return loopEnd < 0 || loopEnd >= frames ? frames : loopEnd + 1; }

    private synchronized void finished(Playback done) {
        if (playing == done) {
            position = done.at(done.played);
            playing = null;
            fire(LineEvent.Type.STOP, position);
            notifyAll();
        }
        done.track.release();
    }

    private synchronized void halt() {
        Playback now = playing;
        if (now == null) return;
        now.cancelled = true;
        try { position = now.at(Math.max(now.played, head(now.track))); }
        catch (IllegalStateException e) { Log.w("fca", "clip", e); }
        try {
            now.track.pause();
            now.track.flush();
        } catch (IllegalStateException e) { Log.w("fca", "clip", e); }
        playing = null;
        notifyAll();
    }

    public Line.Info getLineInfo() { return new DataLine.Info(Clip.class, format); }
    public void open() { throw new IllegalArgumentException("Clip is opened with audio data"); }

    public synchronized void open(AudioFormat source, byte[] data, int offset, int size) throws LineUnavailableException {
        if (samples != null) throw new IllegalStateException("Clip is already open");
        if (size % source.getFrameSize() != 0) throw new IllegalArgumentException("size does not hold whole frames");
        format = source;
        samples = Pcm.stereoOrMono(data, offset, size, source);
        frames = samples.length / channels();
        position = 0;
        loopStart = 0;
        loopEnd = -1;
        fire(LineEvent.Type.OPEN, 0);
    }

    public void open(AudioInputStream stream) throws LineUnavailableException, IOException {
        AudioFormat source = stream.getFormat();
        byte[] data = Container.all(stream);
        open(source, data, 0, data.length - data.length % source.getFrameSize());
    }

    private synchronized void play(int count) {
        if (samples == null) return;
        boolean running = playing != null;
        halt();
        loops = count;
        if (position < frames || count != 0 && loopStart < end()) {
            if (position >= frames) position = loopStart;
            try {
                playing = new Playback(track((int) format.getSampleRate() / 10));
                playing.start();
            } catch (LineUnavailableException e) {
                Log.w("fca", "clip", e);
                return;
            }
            if (!running) fire(LineEvent.Type.START, position);
        }
    }

    public synchronized void start() { if (playing == null) play(0); }
    public synchronized void loop(int count) { play(count < 0 ? LOOP_CONTINUOUSLY : count); }

    public synchronized void stop() {
        if (playing == null) return;
        halt();
        fire(LineEvent.Type.STOP, position);
    }

    public synchronized void close() {
        if (samples == null) return;
        stop();
        samples = null;
        frames = position = 0;
        fire(LineEvent.Type.CLOSE, 0);
    }

    public synchronized void drain() {
        while (playing != null && playing.count >= 0) {
            try { wait(100); }
            catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return;
            }
        }
    }

    public void flush() { }
    public synchronized boolean isOpen() { return samples != null; }
    public boolean isRunning() { return playing != null; }
    public boolean isActive() { return playing != null; }
    public synchronized int getBufferSize() { return samples == null ? 0 : frames * format.getFrameSize(); }
    public int available() { return 0; }
    public synchronized int getFrameLength() { return samples == null ? AudioSystem.NOT_SPECIFIED : frames; }
    public synchronized long getMicrosecondLength() {
        return samples == null ? AudioSystem.NOT_SPECIFIED : (long) (frames * 1_000_000.0 / format.getFrameRate());
    }

    public synchronized long getLongFramePosition() {
        Playback now = playing;
        if (now == null) return position;
        try { return now.at(head(now.track)); }
        catch (IllegalStateException e) { return position; }
    }

    public synchronized void setFramePosition(int value) {
        boolean running = playing != null;
        int count = loops;
        halt();
        position = Math.max(0, Math.min(value, frames));
        if (running) play(count);
    }

    public void setMicrosecondPosition(long value) {
        if (format != null) setFramePosition((int) (value * (double) format.getFrameRate() / 1_000_000));
    }

    public synchronized void setLoopPoints(int start, int end) {
        if (start < 0 || start >= frames || end != -1 && (end < start || end >= frames))
            throw new IllegalArgumentException("illegal loop points " + start + ".." + end);
        loopStart = start;
        loopEnd = end;
    }
}
