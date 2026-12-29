package fca.imageio;

import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import fca.awt.image.BufferedImage;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URL;

public final class ImageIO {
    public static BufferedImage read(URL url) throws IOException {
        if (url == null) throw new IllegalArgumentException("input == null!");
        try (InputStream in = url.openStream()) { return read(in); }
    }
    public static BufferedImage read(File file) throws IOException {
        try (InputStream in = fca.desktop.Env.open(file.getPath())) { return read(in); }
    }
    public static BufferedImage read(InputStream in) throws IOException {
        if (in == null) throw new IllegalArgumentException("input == null!");
        BitmapFactory.Options options = new BitmapFactory.Options();
        options.inScaled = false;
        options.inMutable = true;
        Bitmap bitmap = BitmapFactory.decodeStream(in, null, options);
        return bitmap == null ? null : new BufferedImage(bitmap);
    }
    public static boolean write(BufferedImage image, String format, File file) throws IOException {
        try (OutputStream out = new java.io.FileOutputStream(file)) {
            return image.bitmap.compress(format.equalsIgnoreCase("png") ? Bitmap.CompressFormat.PNG : Bitmap.CompressFormat.JPEG, 90, out);
        }
    }
}
