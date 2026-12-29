package fca.desktop;

import java.io.File;
import java.io.FileDescriptor;
import java.io.FileInputStream;
import java.io.FileNotFoundException;
import java.io.FileOutputStream;
import java.io.FileReader;
import java.io.FileWriter;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.RandomAccessFile;
import java.net.URI;
import java.nio.charset.Charset;

public final class Disk {
    static void unpack(File root) throws IOException {
        ClassLoader loader = Disk.class.getClassLoader();
        byte[] buffer = new byte[65536];
        try (InputStream index = loader.getResourceAsStream("fca-files.txt")) {
            if (index == null) return;
            java.io.BufferedReader names = new java.io.BufferedReader(new java.io.InputStreamReader(index, "UTF-8"));
            for (String name; (name = names.readLine()) != null; ) {
                File target = new File(root, name);
                if (target.exists()) continue;
                target.getParentFile().mkdirs();
                File part = new File(target.getPath() + ".fca-part");
                try (InputStream in = loader.getResourceAsStream(name)) {
                    if (in == null) continue;
                    try (OutputStream out = new FileOutputStream(part)) {
                        for (int n; (n = in.read(buffer)) >= 0; ) out.write(buffer, 0, n);
                    }
                }
                if (!part.renameTo(target)) throw new IOException("cannot unpack " + name);
            }
        }
    }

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
