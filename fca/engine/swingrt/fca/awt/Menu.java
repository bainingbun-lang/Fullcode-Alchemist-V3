package fca.awt;

import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

public class Menu extends MenuItem {
    private final List<MenuItem> items = new CopyOnWriteArrayList<>();
    public Menu() { this(""); }
    public Menu(String label) { super(label); }
    public Menu(String label, boolean tearOff) { super(label); }
    public MenuItem add(MenuItem item) { items.add(item); item.parent = this; return item; }
    public void add(String label) { add(new MenuItem(label)); }
    public void insert(MenuItem item, int index) { items.add(index, item); item.parent = this; }
    public void insert(String label, int index) { insert(new MenuItem(label), index); }
    public void addSeparator() { add("-"); }
    public void insertSeparator(int index) { insert("-", index); }
    public void remove(int index) { items.remove(index); }
    public void remove(MenuComponent item) { items.remove(item); }
    public void removeAll() { items.clear(); }
    public int getItemCount() { return items.size(); }
    public MenuItem getItem(int index) { return items.get(index); }
}
