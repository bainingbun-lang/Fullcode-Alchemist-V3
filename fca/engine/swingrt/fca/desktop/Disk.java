package fca.desktop;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileDescriptor;
import java.io.FileInputStream;
import java.io.FileNotFoundException;
import java.io.FileOutputStream;
import java.io.FileReader;
import java.io.FileWriter;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.io.RandomAccessFile;
import java.net.URI;
import java.nio.charset.Charset;
import java.nio.file.Files;
import java.util.HashMap;
import java.util.Map;

public final class Disk {
    static void unpack(File root) throws IOException {
        ClassLoader loader = Disk.class.getClassLoader();
        byte[] buffer = new byte[65536];
        File record = new File(root, ".fca-unpacked");
        Map<String, String> old = new HashMap<>();
        if (record.isFile()) {
            for (String line : Files.readAllLines(record.toPath())) {
                int tab = line.indexOf('\t');
                if (tab > 0) old.put(line.substring(tab + 1), line.substring(0, tab));
            }
        }
        StringBuilder next = new StringBuilder();
        try (InputStream index = loader.getResourceAsStream("fca-files.txt")) {
            if (index == null) return;
            BufferedReader lines = new BufferedReader(new InputStreamReader(index, "UTF-8"));
            for (String line; (line = lines.readLine()) != null; ) {
                int tab = line.indexOf('\t');
                String crc = line.substring(0, tab), name = line.substring(tab + 1);
                File target = new File(root, name);
                if (target.exists()) {
                    String was = old.get(name);
                    if (was == null || !was.endsWith(stamp(target))) continue;
                    if (was.equals(crc + stamp(target))) {
                        next.append(was).append('\t').append(name).append('\n');
                        continue;
                    }
                }
                target.getParentFile().mkdirs();
                File part = new File(target.getPath() + ".fca-part");
                try (InputStream in = loader.getResourceAsStream(name)) {
                    if (in == null) continue;
                    try (OutputStream out = new FileOutputStream(part)) {
                        for (int n; (n = in.read(buffer)) >= 0; ) out.write(buffer, 0, n);
                    }
                }
                if (!part.renameTo(target)) throw new IOException("cannot unpack " + name);
                next.append(crc).append(stamp(target)).append('\t').append(name).append('\n');
            }
        }
        Files.write(record.toPath(), next.toString().getBytes("UTF-8"));
    }

    private static String stamp(File file) { return ":" + file.length() + ":" + file.lastModified(); }

    public static File file(String path) {
        if (path.isEmpty()) return Env.files();
        File file = new File(path);
        return file.isAbsolute() ? file : new File(Env.files(), path);
    }
    public static File file(String parent, String child) {
        return parent == null ? file(child) : new File(file(parent), child);
    }
    public static File file(File parent, String child) { return parent == null ? file(child) : new File(parent, child); }
    public static File file(URI uri) { return new File(uri); }
    private static File local(File file) { return file.isAbsolute() ? file : file(file.getPath()); }

    public static FileInputStream input(String path) throws FileNotFoundException { return new FileInputStream(file(path)); }
    public static FileInputStream input(File file) throws FileNotFoundException { return new FileInputStream(local(file)); }
    public static FileInputStream input(FileDescriptor descriptor) { return new FileInputStream(descriptor); }

    public static FileOutputStream output(String path) throws FileNotFoundException { return new FileOutputStream(file(path)); }
    public static FileOutputStream output(String path, boolean append) throws FileNotFoundException {
        return new FileOutputStream(file(path), append);
    }
    public static FileOutputStream output(File file) throws FileNotFoundException { return new FileOutputStream(local(file)); }
    public static FileOutputStream output(File file, boolean append) throws FileNotFoundException {
        return new FileOutputStream(local(file), append);
    }
    public static FileOutputStream output(FileDescriptor descriptor) { return new FileOutputStream(descriptor); }

    public static FileReader reader(String path) throws FileNotFoundException { return new FileReader(file(path)); }
    public static FileReader reader(File file) throws FileNotFoundException { return new FileReader(local(file)); }
    public static FileReader reader(FileDescriptor descriptor) { return new FileReader(descriptor); }
    public static FileReader reader(String path, Charset charset) throws IOException { return new FileReader(file(path), charset); }
    public static FileReader reader(File file, Charset charset) throws IOException { return new FileReader(local(file), charset); }

    public static FileWriter writer(String path) throws IOException { return new FileWriter(file(path)); }
    public static FileWriter writer(String path, boolean append) throws IOException { return new FileWriter(file(path), append); }
    public static FileWriter writer(File file) throws IOException { return new FileWriter(local(file)); }
    public static FileWriter writer(File file, boolean append) throws IOException { return new FileWriter(local(file), append); }
    public static FileWriter writer(FileDescriptor descriptor) { return new FileWriter(descriptor); }
    public static FileWriter writer(String path, Charset charset) throws IOException { return new FileWriter(file(path), charset); }
    public static FileWriter writer(File file, Charset charset) throws IOException { return new FileWriter(local(file), charset); }
    public static FileWriter writer(String path, Charset charset, boolean append) throws IOException {
        return new FileWriter(file(path), charset, append);
    }
    public static FileWriter writer(File file, Charset charset, boolean append) throws IOException {
        return new FileWriter(local(file), charset, append);
    }

    public static RandomAccessFile random(String path, String mode) throws FileNotFoundException {
        return new RandomAccessFile(file(path), mode);
    }
    public static RandomAccessFile random(File file, String mode) throws FileNotFoundException {
        return new RandomAccessFile(local(file), mode);
    }
}
