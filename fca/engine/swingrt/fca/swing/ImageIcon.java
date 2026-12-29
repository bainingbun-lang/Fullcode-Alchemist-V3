package fca.swing;

import fca.awt.Component;
import fca.awt.Graphics;
import fca.awt.Image;
import fca.awt.Toolkit;

public class ImageIcon implements Icon {
    private Image image;
    private String description;
    public ImageIcon() { }
    public ImageIcon(Image image) { this.image = image; }
    public ImageIcon(java.net.URL url) { image = Toolkit.getDefaultToolkit().getImage(url); }
    public ImageIcon(String path) { image = Toolkit.getDefaultToolkit().getImage(path); description = path; }
    public ImageIcon(String path, String description) { this(path); this.description = description; }
    public ImageIcon(java.net.URL url, String description) { this(url); this.description = description; }
    public Image getImage() { return image; }
    public void setImage(Image value) { image = value; }
    public String getDescription() { return description; }
    public int getIconWidth() { return image == null ? -1 : image.getWidth(null); }
    public int getIconHeight() { return image == null ? -1 : image.getHeight(null); }
    public void paintIcon(Component c, Graphics g, int x, int y) { g.drawImage(image, x, y, null); }
}
