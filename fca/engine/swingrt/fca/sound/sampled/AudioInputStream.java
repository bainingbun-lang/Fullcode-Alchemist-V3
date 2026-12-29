package fca.sound.sampled;

import java.io.IOException;
import java.io.InputStream;

public class AudioInputStream extends InputStream {
    private final InputStream in;
    protected AudioFormat format;
    protected long frameLength, framePos;
    protected int frameSize;
    private long marked;

    public AudioInputStream(InputStream stream, AudioFormat format, long length) {
        this.in = stream;
        this.format = format;
        this.frameLength = length;
        this.frameSize = Math.max(1, format.getFrameSize());
    }
    public AudioInputStream(TargetDataLine line) {
        this(new InputStream() { @Override public int read() { return -1; } }, line.getFormat(), 0);
    }
    public AudioFormat getFormat() { return format; }
    public long getFrameLength() { return frameLength; }
    private long left() { return frameLength < 0 ? Long.MAX_VALUE : (frameLength - framePos) * frameSize; }
    @Override public int read() throws IOException {
        if (frameSize != 1) throw new IOException("cannot read a single byte if frame size > 1");
        byte[] one = new byte[1];
        return read(one, 0, 1) <= 0 ? -1 : one[0] & 0xff;
    }
    @Override public int read(byte[] b) throws IOException { return read(b, 0, b.length); }
    @Override public int read(byte[] b, int off, int len) throws IOException {
        int wanted = (int) Math.min(len - len % frameSize, left());
        if (wanted <= 0) return left() <= 0 ? -1 : 0;
        int got = 0;
        while (got < wanted) {
            int n = in.read(b, off + got, wanted - got);
            if (n < 0) break;
            got += n;
            if (got % frameSize == 0) break;
        }
        got -= got % frameSize;
        if (got == 0) return -1;
        framePos += got / frameSize;
        return got;
    }
    @Override public long skip(long n) throws IOException {
        long wanted = Math.min(n - n % frameSize, left()), done = 0;
        byte[] scratch = new byte[frameSize * 1024];
        while (done < wanted) {
            int got = read(scratch, 0, (int) Math.min(scratch.length, wanted - done));
            if (got <= 0) break;
            done += got;
        }
        return done;
    }
    @Override public int available() throws IOException {
        int n = (int) Math.min(in.available(), Math.min(left(), Integer.MAX_VALUE));
        return n - n % frameSize;
    }
    @Override public boolean markSupported() { return in.markSupported(); }
    @Override public void mark(int limit) { in.mark(limit); marked = framePos; }
    @Override public void reset() throws IOException { in.reset(); framePos = marked; }
    @Override public void close() throws IOException { in.close(); }
}
