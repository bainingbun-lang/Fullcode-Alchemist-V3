package fca.swing;

import fca.awt.CheckboxMenuItem;
import fca.awt.Menu;
import fca.awt.MenuItem;
import fca.desktop.Desktop;
import java.util.List;

public final class AwtMenuBar extends JMenuBar {
    public void show(List<Menu> menus) {
        removeAll();
        for (Menu menu : menus) add(mirror(menu));
        revalidate();
    }

    private static JMenu mirror(Menu source) {
        return new JMenu(source.getLabel()) {
            @Override public String getText() { return source.getLabel(); }
            @Override protected void click(int modifiers) {
                if (!source.isEnabled()) return;
                removeItems();
                for (int i = 0; i < source.getItemCount(); i++) {
                    MenuItem item = source.getItem(i);
                    if (item instanceof Menu) add(mirror((Menu) item));
                    else if ("-".equals(item.getLabel())) addSeparator();
                    else add(entry(item));
                }
                super.click(modifiers);
            }
        };
    }

    private static JMenuItem entry(MenuItem source) {
        boolean check = source instanceof CheckboxMenuItem;
        JMenuItem item = check ? new JCheckBoxMenuItem(source.getLabel(), ((CheckboxMenuItem) source).getState())
                : new JMenuItem(source.getLabel()) {
                    @Override protected void click(int modifiers) {
                        if (!isEnabled()) return;
                        Desktop.closePopup();
                        source.fcaFire();
                    }
                };
        if (check) item.addActionListener(e -> ((CheckboxMenuItem) source).fcaToggle());
        item.setEnabled(source.isEnabled());
        return item;
    }
}
