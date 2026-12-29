import tkinter
from tkinter import *


class Style:
    styles = {}

    def __init__(self, master=None):
        pass

    def configure(self, style, **options):
        self.styles.setdefault(style, {}).update(options)

    def map(self, *args, **options):
        pass

    def theme_use(self, name=None):
        return "default"

    def theme_names(self):
        return ("default",)


def _styled(base):
    class Widget(base):
        def __init__(self, master=None, **options):
            style = options.pop("style", "T" + base.__name__)
            options.pop("padding", None)
            found = Style.styles.get(style, {})
            names = {"background": "bg", "foreground": "fg", "font": "font"}
            super().__init__(master, **{**{names[k]: v for k, v in found.items() if k in names}, **options})

    Widget.__name__ = base.__name__
    return Widget


Frame = _styled(tkinter.Frame)
Label = _styled(tkinter.Label)
Button = _styled(tkinter.Button)
Entry = _styled(tkinter.Entry)
Checkbutton = _styled(tkinter.Checkbutton)
Radiobutton = _styled(tkinter.Radiobutton)
Scale = _styled(tkinter.Scale)
Scrollbar = _styled(tkinter.Scrollbar)
LabelFrame = Labelframe = _styled(tkinter.LabelFrame)


class Separator(tkinter.Frame):
    def __init__(self, master=None, orient="horizontal", **options):
        super().__init__(master, height=2, width=2, bg="gray")


class Progressbar(tkinter.Widget):
    def __init__(self, master=None, **options):
        super().__init__(master, **options)

    def _content(self):
        return (tkinter._pixels(self.options.get("length", 100)), 20)

    def _draw(self, surface):
        import pygame
        surface.fill((200, 200, 200), self.rect)
        variable = self.options.get("variable")
        value = float(variable.get() if variable is not None else self.options.get("value", 0))
        part = max(0.0, min(1.0, value / float(self.options.get("maximum", 100))))
        surface.fill((0, 120, 215), pygame.Rect(self.rect.x, self.rect.y, int(self.rect.width * part), self.rect.height))

    def start(self, interval=None):
        pass

    stop = start

    def step(self, amount=1.0):
        self.configure(value=float(self.options.get("value", 0)) + amount)


class Combobox(tkinter.Entry):
    def __init__(self, master=None, values=(), **options):
        options.pop("state", None)
        super().__init__(master, **options)
        self.values = list(values)

    def current(self, index=None):
        if index is None:
            return self.values.index(self.get()) if self.get() in self.values else -1
        self.delete(0, "end")
        self.insert(0, self.values[index])

    def set(self, value):
        self.delete(0, "end")
        self.insert(0, value)

    def _click(self, x, y):
        values = list(self.options.get("values", self.values))
        if values:
            index = values.index(self.get()) + 1 if self.get() in values else 0
            self.set(values[index % len(values)])
            for func in self.bindings.get(("Key", "<ComboboxSelected>"), []):
                func(tkinter.Event(widget=self))
