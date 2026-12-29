package fca.sound.sampled;

import java.io.BufferedInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.io.InputStream;

final class Container {
    final AudioFileFormat.Type type;
    final AudioInputStream audio;

    private Container(AudioFileFormat.Type type, InputStream data, AudioFormat format, long bytes) {
        this.type = type;
        this.audio = new AudioInputStream(data, format, bytes < 0 ? -1 : bytes / format.getFrameSize());
    }

    static Container read(InputStream stream) throws IOException, UnsupportedAudioFileException {
        DataInputStream in = new DataInputStream(stream instanceof BufferedInputStream ? stream : new BufferedInputStream(stream));
        try {
            int magic = in.readInt();
            if (magic == 0x52494646) return wave(in);
            if (magic == 0x464f524d) return aiff(in);
            if (magic == 0x2e736e64) return au(in);
        } catch (java.io.EOFException e) {
            throw new UnsupportedAudioFileException("truncated audio file");
        }
        throw new UnsupportedAudioFileException("could not get audio input stream: only WAV, AIFF and AU are read");
    }

    private static void skip(DataInputStream in, long count) throws IOException {
        for (long i = 0; i < count; i++) in.readByte();
    }

    private static int little(DataInputStream in) throws IOException { return Integer.reverseBytes(in.readInt()); }
    private static int littleShort(DataInputStream in) throws IOException { return Short.reverseBytes(in.readShort()) & 0xffff; }

    private static AudioFormat format(AudioFormat.Encoding encoding, float rate, int bits, int channels, boolean big)
            throws UnsupportedAudioFileException {
        if (channels < 1 || bits < 1 || bits > 64 || !(rate > 0)) throw new UnsupportedAudioFileException("bad audio header");
        return new AudioFormat(encoding, rate, bits, channels, (bits + 7) / 8 * channels, rate, big);
    }

    private static Container wave(DataInputStream in) throws IOException, UnsupportedAudioFileException {
        little(in);
        if (in.readInt() != 0x57415645) throw new UnsupportedAudioFileException("not a WAVE file");
        AudioFormat format = null;
        while (true) {
            int chunk = in.readInt();
            long size = little(in) & 0xffffffffL;
            if (chunk == 0x666d7420 && size >= 16) {
                int tag = littleShort(in), channels = littleShort(in), rate = little(in);
                little(in);
                littleShort(in);
                int bits = littleShort(in), used = 16;
                if (tag == 0xfffe && size >= 26) {
                    skip(in, 8);
                    tag = littleShort(in);
                    used = 26;
                }
                AudioFormat.Encoding encoding = tag == 1 ? bits <= 8 ? AudioFormat.Encoding.PCM_UNSIGNED : AudioFormat.Encoding.PCM_SIGNED
                        : tag == 3 ? AudioFormat.Encoding.PCM_FLOAT : tag == 6 ? AudioFormat.Encoding.ALAW
                        : tag == 7 ? AudioFormat.Encoding.ULAW : null;
                if (encoding == null) throw new UnsupportedAudioFileException("unsupported WAVE encoding " + tag);
                format = format(encoding, rate, bits, channels, false);
                skip(in, size - used + (size & 1));
            } else if (chunk == 0x64617461) {
                if (format == null) throw new UnsupportedAudioFileException("WAVE data before its format");
                return new Container(AudioFileFormat.Type.WAVE, in, format, size);
            } else {
                skip(in, size + (size & 1));
            }
        }
    }

    private static Container aiff(DataInputStream in) throws IOException, UnsupportedAudioFileException {
        in.readInt();
        int form = in.readInt();
        boolean compressed = form == 0x41494643;
        if (!compressed && form != 0x41494646) throw new UnsupportedAudioFileException("not an AIFF file");
        AudioFormat format = null;
        while (true) {
            int chunk = in.readInt();
            long size = in.readInt() & 0xffffffffL;
            if (chunk == 0x434f4d4d) {
                int channels = in.readShort();
                in.readInt();
                int bits = in.readShort(), exponent = in.readShort() & 0x7fff;
                double mantissa = in.readInt() & 0xffffffffL;
                in.readInt();
                float rate = (float) (mantissa * Math.pow(2, exponent - 16383 - 31));
                String codec = "NONE";
                long used = 18;
                if (compressed && size >= 22) {
                    byte[] name = new byte[4];
                    in.readFully(name);
                    codec = new String(name, "US-ASCII").toLowerCase();
                    used = 22;
                }
                boolean big = !codec.equals("sowt");
                AudioFormat.Encoding encoding = codec.equals("ulaw") ? AudioFormat.Encoding.ULAW
                        : codec.equals("alaw") ? AudioFormat.Encoding.ALAW
                        : codec.equals("fl32") || codec.equals("fl64") ? AudioFormat.Encoding.PCM_FLOAT
                        : codec.equals("none") || codec.equals("sowt") || codec.equals("twos") ? AudioFormat.Encoding.PCM_SIGNED : null;
                if (encoding == null) throw new UnsupportedAudioFileException("unsupported AIFF codec " + codec);
                if (codec.equals("ulaw") || codec.equals("alaw")) bits = 8;
                format = format(encoding, rate, bits, channels, big);
                skip(in, size - used + (size & 1));
            } else if (chunk == 0x53534e44) {
                if (format == null) throw new UnsupportedAudioFileException("AIFF data before its format");
                int offset = in.readInt();
                in.readInt();
                skip(in, offset);
                return new Container(compressed ? AudioFileFormat.Type.AIFC : AudioFileFormat.Type.AIFF, in, format, size - 8 - offset);
            } else {
                skip(in, size + (size & 1));
            }
        }
    }

    private static Container au(DataInputStream in) throws IOException, UnsupportedAudioFileException {
        int offset = in.readInt();
        long size = in.readInt() & 0xffffffffL;
        int code = in.readInt(), rate = in.readInt(), channels = in.readInt();
        skip(in, offset - 24);
        AudioFormat.Encoding encoding = code == 1 ? AudioFormat.Encoding.ULAW : code == 27 ? AudioFormat.Encoding.ALAW
                : code >= 2 && code <= 5 ? AudioFormat.Encoding.PCM_SIGNED
                : code == 6 || code == 7 ? AudioFormat.Encoding.PCM_FLOAT : null;
        if (encoding == null) throw new UnsupportedAudioFileException("unsupported AU encoding " + code);
        int bits = code == 1 || code == 27 || code == 2 ? 8 : code == 3 ? 16 : code == 4 ? 24 : code == 7 ? 64 : 32;
        return new Container(AudioFileFormat.Type.AU, in, format(encoding, rate, bits, channels, true), size == 0xffffffffL ? -1 : size);
    }

    static byte[] all(InputStream in) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buffer = new byte[65536];
        for (int n; (n = in.read(buffer)) >= 0; ) out.write(buffer, 0, n);
        return out.toByteArray();
    }
}
