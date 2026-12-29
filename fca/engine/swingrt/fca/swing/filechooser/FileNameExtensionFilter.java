package fca.swing.filechooser;

import java.io.File;

public final class FileNameExtensionFilter extends FileFilter {
    private final String description;
    private final String[] extensions;
    public FileNameExtensionFilter(String description, String... extensions) { this.description = description; this.extensions = extensions.clone(); }
    public String[] getExtensions() { return extensions.clone(); }
    public String getDescription() { return description; }
    public boolean accept(File file) {
        if (file.isDirectory()) return true;
        String name = file.getName().toLowerCase();
        for (String e : extensions) if (name.endsWith("." + e.toLowerCase())) return true;
        return false;
    }
}
