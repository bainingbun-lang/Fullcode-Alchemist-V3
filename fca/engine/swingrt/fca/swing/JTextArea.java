package fca.swing;

import fca.awt.*;

public class JTextArea extends JTextComponent {
    private int rows;
    private boolean wrap;
    public JTextArea() { }
    public JTextArea(String text) { setText(text); }
    public JTextArea(int rows, int columns) { this.rows = rows; this.columns = columns; }
    public JTextArea(String text, int rows, int columns) { this(rows, columns); setText(text); }
    public void append(String value) { setText(text + value); }
    public void setRows(int value) { rows = value; }
    public void setLineWrap(boolean value) { wrap = value; }
    public void setWrapStyleWord(boolean value) { }
    @Override protected boolean multiline() { return true; }
    @Override protected Dimension computeSize() {
        FontMetrics m = getFontMetrics(getFont());
        Dimension d = Painting.text(this, text);
        return new Dimension(Math.max(columns * m.charWidth('m'), wrap ? 0 : d.width) + 8, Math.max(rows * m.getHeight(), d.height) + 8);
    }
    @Override protected void paintComponent(Graphics g) {
        super.paintComponent(g);
        g.setFont(getFont());
        g.setColor(getForeground());
        FontMetrics m = g.getFontMetrics();
        int y = 4 + m.getAscent();
        for (String line : text.split("\n", -1)) {
            while (wrap && m.stringWidth(line) > width - 8 && line.length() > 1) {
                int cut = line.length() - 1;
                while (cut > 1 && m.stringWidth(line.substring(0, cut)) > width - 8) cut--;
                int space = line.lastIndexOf(' ', cut);
                if (space > 0) cut = space + 1;
                g.drawString(line.substring(0, cut), 4, y);
                line = line.substring(cut);
                y += m.getHeight();
            }
            g.drawString(line, 4, y);
            y += m.getHeight();
        }
    }
}
