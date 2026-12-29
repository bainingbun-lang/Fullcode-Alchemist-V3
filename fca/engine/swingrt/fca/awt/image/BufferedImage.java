package fca.awt.image;

import android.graphics.Bitmap;
import fca.awt.Graphics2D;
import fca.awt.Image;

public class BufferedImage extends Image {
    public static final int TYPE_CUSTOM = 0, TYPE_INT_RGB = 1, TYPE_INT_ARGB = 2, TYPE_INT_ARGB_PRE = 3, TYPE_INT_BGR = 4,
            TYPE_3BYTE_BGR = 5, TYPE_4BYTE_ABGR = 6;
    private final int type;
    public BufferedImage(int width, int height, int type) {
        this.type = type;
        bitmap = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888);
        if (type == TYPE_INT_RGB || type == TYPE_3BYTE_BGR || type == TYPE_INT_BGR) bitmap.eraseColor(0xff000000);
    }
    public BufferedImage(Bitmap source) {
        type = TYPE_INT_ARGB;
        bitmap = source.isMutable() && source.getConfig() == Bitmap.Config.ARGB_8888 ? source : source.copy(Bitmap.Config.ARGB_8888, true);
    }
    public int getWidth() { return bitmap.getWidth(); }
    public int getHeight() { return bitmap.getHeight(); }
    public int getType() { return type; }
    public Graphics2D createGraphics() { return new Graphics2D(bitmap); }
    public int getRGB(int x, int y) { return bitmap.getPixel(x, y); }
    public void setRGB(int x, int y, int rgb) { bitmap.setPixel(x, y, type == TYPE_INT_RGB ? rgb | 0xff000000 : rgb); }
    public BufferedImage getSubimage(int x, int y, int w, int h) { return new BufferedImage(Bitmap.createBitmap(bitmap, x, y, w, h)); }
}
