package fca.swing;

import fca.awt.Component;
import fca.awt.GridLayout;
import fca.desktop.Env;
import fca.swing.filechooser.FileFilter;
import fca.swing.filechooser.FileNameExtensionFilter;
import java.io.File;
import java.util.ArrayList;
import java.util.List;

public class JFileChooser {
    public static final int APPROVE_OPTION = 0, CANCEL_OPTION = 1, ERROR_OPTION = -1,
            FILES_ONLY = 0, DIRECTORIES_ONLY = 1, FILES_AND_DIRECTORIES = 2;
    private File selected;
    private FileFilter filter;
    public JFileChooser() { }
    public JFileChooser(String directory) { }
    public JFileChooser(File directory) { }
    public void setFileFilter(FileFilter value) { filter = value; }
    public void addChoosableFileFilter(FileFilter value) { filter = value; }
    public void setAcceptAllFileFilterUsed(boolean value) { }
    public void setDialogTitle(String value) { }
    public void setFileSelectionMode(int mode) { }
    public void setCurrentDirectory(File directory) { }
    public void setSelectedFile(File file) { selected = file; }
    public File getSelectedFile() { return selected; }
    public int showOpenDialog(Component parent) {
        List<String> names = new ArrayList<>();
        File[] files = Env.files().listFiles();
        if (files != null) for (File f : files) if (f.isFile() && (filter == null || filter.accept(f))) names.add(f.getName());
        if (names.isEmpty()) {
            JOptionPane.showMessageDialog(parent, "No saved files");
            return CANCEL_OPTION;
        }
        JPanel list = new JPanel(new GridLayout(0, 1, 0, 4));
        ButtonGroup group = new ButtonGroup();
        List<JRadioButton> options = new ArrayList<>();
        for (String name : names) {
            JRadioButton option = new JRadioButton(name, options.isEmpty());
            group.add(option);
            options.add(option);
            list.add(option);
        }
        if (JOptionPane.showConfirmDialog(parent, list, "Open", JOptionPane.OK_CANCEL_OPTION) != JOptionPane.OK_OPTION) return CANCEL_OPTION;
        for (JRadioButton option : options) if (option.isSelected()) selected = new File(Env.files(), option.getText());
        return APPROVE_OPTION;
    }
    public int showSaveDialog(Component parent) {
        String suggested = selected != null ? selected.getName()
                : filter instanceof FileNameExtensionFilter ? "game." + ((FileNameExtensionFilter) filter).getExtensions()[0] : "game.dat";
        String name = JOptionPane.showInputDialog(parent, "Save as", suggested);
        if (name == null || name.trim().isEmpty()) {
            selected = new File(Env.files(), suggested);
            return CANCEL_OPTION;
        }
        selected = new File(Env.files(), new File(name.trim()).getName());
        return APPROVE_OPTION;
    }
}
