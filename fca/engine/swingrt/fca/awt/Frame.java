package fca.awt;

import java.util.ArrayList;
import java.util.List;

public class Frame extends Window {
    public static final int NORMAL = 0, ICONIFIED = 1, MAXIMIZED_HORIZ = 2, MAXIMIZED_VERT = 4, MAXIMIZED_BOTH = 6;
    private boolean resizable = true;
    private int state;
    private MenuBar menuBar;
    public MenuBar getMenuBar() { return menuBar; }
    public void setMenuBar(MenuBar bar) {
        menuBar = bar;
        menuView = bar == null ? null : bar.fcaView();
        if (menuView != null) menuView.fcaSetParent(this);
        revalidate();
        repaint();
    }
    public Frame() { this(""); }
    public Frame(String title) { super(null); this.title = title; }
    public static Frame[] getFrames() {
        List<Frame> frames = new ArrayList<>();
        for (Window w : ALL) if (w instanceof Frame) frames.add((Frame) w);
        return frames.toArray(new Frame[0]);
    }
    public String getTitle() { return title; }
    public void setTitle(String t) { title = t; repaint(); }
    public void setResizable(boolean r) { resizable = r; }
    public boolean isResizable() { return resizable; }
    public void setUndecorated(boolean u) { undecorated = u; }
    public void setExtendedState(int s) { state = s; }
    public int getExtendedState() { return state; }
}
