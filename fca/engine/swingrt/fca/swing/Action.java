package fca.swing;

import fca.awt.event.ActionListener;

public interface Action extends ActionListener {
    String DEFAULT = "Default", NAME = "Name", SHORT_DESCRIPTION = "ShortDescription", SMALL_ICON = "SmallIcon", ACCELERATOR_KEY = "AcceleratorKey", MNEMONIC_KEY = "MnemonicKey";
    Object getValue(String key);
    void putValue(String key, Object value);
    void setEnabled(boolean value);
    boolean isEnabled();
}
