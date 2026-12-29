package fca.desktop;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.net.MalformedURLException;
import java.net.URL;

public final class Env {
    private static File files;

    static void init(File directory) { files = directory; }
    public static File files() { return files; }

    public static URL codeLocation() {
        try { return new File(files, "app.jar").toURI().toURL(); }
        catch (MalformedURLException e) { throw new IllegalStateException(e); }
    }

    public static InputStream open(String path) throws IOException {
        String name = path.replace('\\', '/');
        File file = name.startsWith("/") ? new File(name) : new File(files, name);
        if (file.isFile()) return new FileInputStream(file);
        String root = files.getPath().replace('\\', '/') + "/";
        if (name.startsWith(root)) name = name.substring(root.length());
        while (name.startsWith("./") || name.startsWith("/")) name = name.substring(name.indexOf('/') + 1);
        InputStream in = Env.class.getClassLoader().getResourceAsStream(name);
        if (in == null) throw new FileNotFoundException(path);
        return in;
    }
}
