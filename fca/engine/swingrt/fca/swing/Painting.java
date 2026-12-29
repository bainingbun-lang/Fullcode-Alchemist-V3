package fca.swing;

import fca.awt.*;

final class Painting {
    static String[] lines(String text) {
        if (text == null || text.isEmpty()) return new String[0];
        if (text.regionMatches(true, 0, "<html>", 0, 6)) {
            text = text.replaceAll("(?i)<br\\s*/?>|</p>|</div>|</li>|</h\\d>", "\n").replaceAll("<[^>]*>", "")
                    .replace("&nbsp;", " ").replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&").trim();
        }
        return text.split("\n");
    }
    static Dimension text(Component c, String text) {
        FontMetrics m = c.getFontMetrics(c.getFont());
        String[] lines = lines(text);
        int w = 0;
        for (String line : lines) w = Math.max(w, m.stringWidth(line));
        return new Dimension(w, lines.length * m.getHeight());
    }
    static Dimension content(Component c, String text, Icon icon, int gap) {
        Dimension d = text(c, text);
        if (icon != null) {
            d.width += Math.max(0, icon.getIconWidth()) + (d.width > 0 ? gap : 0);
            d.height = Math.max(d.height, icon.getIconHeight());
        }
        return d;
    }
    static void label(Component c, Graphics g, String text, Icon icon, int horizontal, int vertical, int gap, Insets i, boolean enabled) {
        Dimension d = content(c, text, icon, gap);
        int w = c.getWidth() - i.left - i.right, h = c.getHeight() - i.top - i.bottom;
        int x = i.left;
        if (horizontal == SwingConstants.CENTER) x += (w - d.width) / 2;
        else if (horizontal == SwingConstants.RIGHT || horizontal == SwingConstants.TRAILING) x += w - d.width;
        int top = i.top;
        if (vertical == SwingConstants.CENTER) top += (h - d.height) / 2;
        else if (vertical == SwingConstants.BOTTOM) top += h - d.height;
        if (icon != null) {
            icon.paintIcon(c, g, x, top + (d.height - icon.getIconHeight()) / 2);
            x += icon.getIconWidth() + gap;
        }
        g.setFont(c.getFont());
        g.setColor(enabled ? c.getForeground() : new Color(140, 140, 140));
        FontMetrics m = g.getFontMetrics();
        String[] lines = lines(text);
        int y = top + (d.height - lines.length * m.getHeight()) / 2 + m.getAscent();
        for (String line : lines) {
            g.drawString(line, x, y);
            y += m.getHeight();
        }
    }
}
