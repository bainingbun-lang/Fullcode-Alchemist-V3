package fca.awt;

import android.graphics.Bitmap;
import fca.awt.image.BufferedImage;
import fca.awt.image.ImageObserver;

public abstract class Image {
    public static final int SCALE_DEFAULT = 1, SCALE_FAST = 2, SCALE_SMOOTH = 4, SCALE_REPLICATE = 8, SCALE_AREA_AVERAGING = 16;
    public static final Object UndefinedProperty = new Object();
    public Bitmap bitmap;
    public int getWidth(ImageObserver observer) { return bitmap == null ? -1 : bitmap.getWidth(); }
    public int getHeight(ImageObserver observer) { return bitmap == null ? -1 : bitmap.getHeight(); }
    public Graphics getGraphics() { return new Graphics2D(bitmap); }
    public Image getScaledInstance(int width, int height, int hints) {
        if (bitmap == null) return this;
        if (width < 0) width = Math.max(1, bitmap.getWidth() * height / bitmap.getHeight());
        if (height < 0) height = Math.max(1, bitmap.getHeight() * width / bitmap.getWidth());
        return new BufferedImage(Bitmap.createScaledBitmap(bitmap, Math.max(1, width), Math.max(1, height), (hints & SCALE_FAST) == 0));
    }
    public void flush() { }
}
