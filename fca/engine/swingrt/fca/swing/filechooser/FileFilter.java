package fca.swing.filechooser;

public abstract class FileFilter {
    public abstract boolean accept(java.io.File file);
    public abstract String getDescription();
}
