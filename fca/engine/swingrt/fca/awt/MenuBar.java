package fca.awt;

import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

public class MenuBar extends MenuComponent {
    private final List<Menu> menus = new CopyOnWriteArrayList<>();
    private Menu help;
    private fca.swing.AwtMenuBar view;
    public Menu add(Menu menu) { menus.add(menu); menu.parent = this; refresh(); return menu; }
    public void remove(int index) { menus.remove(index); refresh(); }
    public void remove(MenuComponent menu) { menus.remove(menu); refresh(); }
    public int getMenuCount() { return menus.size(); }
    public Menu getMenu(int index) { return menus.get(index); }
    public Menu getHelpMenu() { return help; }
    public void setHelpMenu(Menu menu) { help = menu; if (!menus.contains(menu)) add(menu); }
    Component fcaView() {
        if (view == null) view = new fca.swing.AwtMenuBar();
        refresh();
        return view;
    }
    private void refresh() {
        if (view != null) view.show(menus);
    }
}
