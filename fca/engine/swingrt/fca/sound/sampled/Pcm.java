package fca.sound.sampled;

final class Pcm {
    static int width(AudioFormat f) { return Math.max(1, (f.getSampleSizeInBits() + 7) / 8); }

    static float[] decode(byte[] data, int offset, int length, AudioFormat f) {
        int width = width(f);
        float[] out = new float[length / width];
        AudioFormat.Encoding e = f.getEncoding();
        for (int i = 0; i < out.length; i++) {
            long raw = 0;
            for (int b = 0; b < width; b++) {
                int at = offset + i * width + (f.isBigEndian() ? b : width - 1 - b);
                raw = raw << 8 | (data[at] & 0xff);
            }
            if (e.equals(AudioFormat.Encoding.ULAW)) out[i] = ulaw((int) raw) / 32768f;
            else if (e.equals(AudioFormat.Encoding.ALAW)) out[i] = alaw((int) raw) / 32768f;
            else if (e.equals(AudioFormat.Encoding.PCM_FLOAT))
                out[i] = width == 8 ? (float) Double.longBitsToDouble(raw) : Float.intBitsToFloat((int) raw);
            else {
                long half = 1L << (width * 8 - 1);
                long value = e.equals(AudioFormat.Encoding.PCM_UNSIGNED) ? raw - half : raw >= half ? raw - 2 * half : raw;
                out[i] = (float) value / half;
            }
        }
        return out;
    }

    static byte[] encode(float[] samples, AudioFormat f) {
        int width = width(f);
        byte[] out = new byte[samples.length * width];
        AudioFormat.Encoding e = f.getEncoding();
        for (int i = 0; i < samples.length; i++) {
            float s = Math.max(-1f, Math.min(1f, samples[i]));
            long raw;
            if (e.equals(AudioFormat.Encoding.PCM_FLOAT)) {
                raw = width == 8 ? Double.doubleToLongBits(s) : Float.floatToIntBits(s);
            } else {
                long half = 1L << (width * 8 - 1);
                raw = Math.min(half - 1, Math.round((double) s * half));
                if (e.equals(AudioFormat.Encoding.PCM_UNSIGNED)) raw += half;
            }
            for (int b = 0; b < width; b++)
                out[i * width + (f.isBigEndian() ? width - 1 - b : b)] = (byte) (raw >> (8 * b));
        }
        return out;
    }

    static short[] stereoOrMono(byte[] data, int offset, int length, AudioFormat f) {
        float[] in = decode(data, offset, length, f);
        int channels = f.getChannels(), kept = Math.min(2, channels);
        short[] out = new short[in.length / channels * kept];
        for (int frame = 0; frame < in.length / channels; frame++)
            for (int c = 0; c < kept; c++)
                out[frame * kept + c] = (short) Math.max(-32768, Math.min(32767, Math.round(in[frame * channels + c] * 32768f)));
        return out;
    }

    private static int ulaw(int u) {
        u = ~u & 0xff;
        int t = (((u & 15) << 3) + 132) << ((u & 0x70) >> 4);
        return (u & 0x80) != 0 ? 132 - t : t - 132;
    }

    private static int alaw(int a) {
        a ^= 0x55;
        int t = (a & 15) << 4, segment = (a & 0x70) >> 4;
        t = segment == 0 ? t + 8 : (t + 0x108) << (segment - 1);
        return (a & 0x80) != 0 ? t : -t;
    }
}
