package fca.swing;

import fca.awt.*;
import fca.awt.event.WindowAdapter;
import fca.awt.event.WindowEvent;
import fca.desktop.Desktop;

public class JOptionPane extends JComponent {
    public static final int DEFAULT_OPTION = -1, YES_NO_OPTION = 0, YES_NO_CANCEL_OPTION = 1, OK_CANCEL_OPTION = 2,
            YES_OPTION = 0, NO_OPTION = 1, CANCEL_OPTION = 2, OK_OPTION = 0, CLOSED_OPTION = -1,
            ERROR_MESSAGE = 0, INFORMATION_MESSAGE = 1, WARNING_MESSAGE = 2, QUESTION_MESSAGE = 3, PLAIN_MESSAGE = -1;

    private static JComponent body(Object message) {
        JPanel panel = new JPanel();
        panel.setLayout(new BoxLayout(panel, BoxLayout.Y_AXIS));
        Object[] parts = message instanceof Object[] ? (Object[]) message : new Object[]{message};
        for (Object part : parts) {
            if (part instanceof Component) {
                panel.add((Component) part);
            } else {
                String text = String.valueOf(part);
                StringBuilder wrapped = new StringBuilder();
                for (String line : text.split("\n")) {
                    while (line.length() > 60 && line.lastIndexOf(' ', 60) > 0) {
                        int cut = line.lastIndexOf(' ', 60);
                        wrapped.append(line, 0, cut).append('\n');
                        line = line.substring(cut + 1);
                    }
                    wrapped.append(line).append('\n');
                }
                panel.add(new JLabel(wrapped.toString()));
            }
        }
        return panel;
    }

    private static int show(Component parent, Object message, String title, Icon icon, Object[] options) {
        return Desktop.call(() -> {
            Window owner = parent instanceof Window ? (Window) parent : parent == null ? null : SwingUtilities.getWindowAncestor(parent);
            JDialog dialog = new JDialog(owner, title, Dialog.ModalityType.APPLICATION_MODAL);
            int[] chosen = {CLOSED_OPTION};
            JPanel content = new JPanel(new BorderLayout(12, 12));
            content.setBorder(BorderFactory.createEmptyBorder(14, 16, 14, 16));
            content.add(body(message), BorderLayout.CENTER);
            if (icon != null) content.add(new JLabel(icon), BorderLayout.WEST);
            JPanel row = new JPanel(new FlowLayout(FlowLayout.CENTER, 10, 0));
            for (int i = 0; i < options.length; i++) {
                int index = i;
                Component button = options[i] instanceof Component ? (Component) options[i] : new JButton(String.valueOf(options[i]));
                if (button instanceof JButton) {
                    ((JButton) button).addActionListener(e -> {
                        chosen[0] = index;
                        dialog.dispose();
                    });
                }
                row.add(button);
            }
            content.add(row, BorderLayout.SOUTH);
            dialog.add(content);
            dialog.setDefaultCloseOperation(JDialog.DISPOSE_ON_CLOSE);
            dialog.pack();
            dialog.setVisible(true);
            return chosen[0];
        });
    }

    private static Object[] buttons(int type) {
        if (type == YES_NO_OPTION) return new Object[]{"Yes", "No"};
        if (type == YES_NO_CANCEL_OPTION) return new Object[]{"Yes", "No", "Cancel"};
        if (type == OK_CANCEL_OPTION) return new Object[]{"OK", "Cancel"};
        return new Object[]{"OK"};
    }

    public static void showMessageDialog(Component parent, Object message) { show(parent, message, "Message", null, buttons(DEFAULT_OPTION)); }
    public static void showMessageDialog(Component parent, Object message, String title, int type) { show(parent, message, title, null, buttons(DEFAULT_OPTION)); }
    public static void showMessageDialog(Component parent, Object message, String title, int type, Icon icon) { show(parent, message, title, icon, buttons(DEFAULT_OPTION)); }
    public static int showConfirmDialog(Component parent, Object message) { return show(parent, message, "Select an Option", null, buttons(YES_NO_CANCEL_OPTION)); }
    public static int showConfirmDialog(Component parent, Object message, String title, int options) { return show(parent, message, title, null, buttons(options)); }
    public static int showConfirmDialog(Component parent, Object message, String title, int options, int type) { return show(parent, message, title, null, buttons(options)); }
    public static int showConfirmDialog(Component parent, Object message, String title, int options, int type, Icon icon) { return show(parent, message, title, icon, buttons(options)); }
    public static int showOptionDialog(Component parent, Object message, String title, int optionType, int type, Icon icon, Object[] options, Object initial) {
        return show(parent, message, title, icon, options != null ? options : buttons(optionType));
    }
    private static String ask(Component parent, Object message, String title, Object initial) {
        JTextField field = new JTextField(initial == null ? "" : initial.toString(), 16);
        int result = show(parent, new Object[]{message, field}, title, null, buttons(OK_CANCEL_OPTION));
        return result == OK_OPTION ? field.getText() : null;
    }
    public static String showInputDialog(Object message) { return ask(null, message, "Input", null); }
    public static String showInputDialog(Component parent, Object message) { return ask(parent, message, "Input", null); }
    public static String showInputDialog(Component parent, Object message, Object initial) { return ask(parent, message, "Input", initial); }
    public static String showInputDialog(Object message, Object initial) { return ask(null, message, "Input", initial); }
    public static String showInputDialog(Component parent, Object message, String title, int type) { return ask(parent, message, title, null); }
    public static Object showInputDialog(Component parent, Object message, String title, int type, Icon icon, Object[] values, Object initial) {
        if (values == null) return ask(parent, message, title, initial);
        int chosen = show(parent, message, title, icon, values);
        return chosen < 0 ? null : values[chosen];
    }
}
