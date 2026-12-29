package fca.awt;

import android.graphics.BitmapFactory;
import fca.awt.image.BufferedImage;
import java.io.InputStream;
import java.net.URL;

public class Toolkit {
    private static final Toolkit DEFAULT = new Toolkit();
    public static Toolkit getDefaultToolkit() { return DEFAULT; }
    public Dimension getScreenSize() { return new Dimension(fca.desktop.Desktop.screenWidth(), fca.desktop.Desktop.screenHeight()); }
    public int getScreenResolution() { return 96; }
    public void sync() { }
    public void beep() { }
    public int getMenuShortcutKeyMask() { return 2; }
    public int getMenuShortcutKeyMaskEx() { return 128; }
    public Image getImage(URL url) {
        try (InputStream in = url.openStream()) { return fca.imageio.ImageIO.read(in); }
        catch (Exception e) { android.util.Log.w("fca", "image " + url, e); return new BufferedImage(1, 1, 2); }
    }
    public Image getImage(String path) {
        try (InputStream in = fca.desktop.Env.open(path)) { return fca.imageio.ImageIO.read(in); }
        catch (Exception e) { android.util.Log.w("fca", "image " + path, e); return new BufferedImage(1, 1, 2); }
    }
    public Image createImage(URL url) { return getImage(url); }
    public Image createImage(String path) { return getImage(path); }
}
