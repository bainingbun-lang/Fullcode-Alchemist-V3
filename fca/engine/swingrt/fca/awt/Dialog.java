package fca.awt;

import fca.desktop.Desktop;

public class Dialog extends Window {
    public enum ModalityType { MODELESS, DOCUMENT_MODAL, APPLICATION_MODAL, TOOLKIT_MODAL }
    private boolean modal;
    public Dialog(Window owner, String title, ModalityType type) {
        super(owner);
        this.title = title;
        modal = type != null && type != ModalityType.MODELESS;
    }
    public Dialog(Window owner, String title, boolean modal) { this(owner, title, modal ? ModalityType.APPLICATION_MODAL : ModalityType.MODELESS); }
    public Dialog(Frame owner) { this(owner, "", false); }
    public Dialog(Frame owner, boolean modal) { this(owner, "", modal); }
    public Dialog(Frame owner, String title) { this(owner, title, false); }
    public Dialog(Frame owner, String title, boolean modal) { this((Window) owner, title, modal); }
    public String getTitle() { return title; }
    public void setTitle(String t) { title = t; repaint(); }
    public boolean isModal() { return modal; }
    public void setModal(boolean m) { modal = m; }
    public void setModalityType(ModalityType type) { modal = type != ModalityType.MODELESS; }
    public void setResizable(boolean r) { }
    public void setUndecorated(boolean u) { undecorated = u; }
    @Override public void setVisible(boolean value) {
        super.setVisible(value);
        if (value && modal) Desktop.runModal(this);
    }
}
