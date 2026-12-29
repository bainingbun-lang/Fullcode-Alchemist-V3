package fca.awt;

public class Canvas extends Component {
    public Canvas() { }
    @Override public void paint(Graphics g) {
        g.setColor(getBackground());
        g.fillRect(0, 0, width, height);
        g.setColor(getForeground());
    }
}
