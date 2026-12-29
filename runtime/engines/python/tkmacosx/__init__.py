import tkinter as tk


class ColorVar(tk.StringVar):
    def __str__(self):
        return self.get()


def _blend(widget, color):
    if not isinstance(color, (tuple, list)):
        return color
    parts = [widget.winfo_rgb(str(part)) for part in color]
    return "#" + "".join(f"{sum(part[i] for part in parts) // len(parts) // 257:02x}" for i in range(3))


class Button(tk.Button):
    def __init__(self, master=None, cnf=None, **options):
        options = {**(cnf or {}), **options}
        super().__init__(master, **{key: options.pop(key) for key in ("name",) if key in options})
        options.setdefault("bd", 0 if options.pop("borderless", 0) else 1)
        self.configure(**options)

    def configure(self, cnf=None, **options):
        if isinstance(cnf, str):
            return super().configure(cnf)
        options = {**(cnf or {}), **options}
        if "activebackground" in options:
            options["activebackground"] = _blend(self, options["activebackground"])
        return super().configure(**options)

    config = configure

    def _content(self):
        options = self.options
        self.options = {key: value for key, value in options.items() if key not in ("width", "height")}
        try:
            width, height = super()._content()
        finally:
            self.options = options
        return (int(float(options.get("width") or width)), int(float(options.get("height") or height)))

    def _background(self):
        if str(self.options.get("state")) == "active" and self.options.get("activebackground"):
            return tuple(part // 257 for part in self.winfo_rgb(str(self.options["activebackground"])))
        return super()._background()


class CircleButton(Button):
    def __init__(self, master=None, cnf=None, **options):
        options = {**(cnf or {}), **options}
        radius = options.pop("radius", None)
        if radius:
            options["width"] = options["height"] = 2 * radius
        super().__init__(master, **options)


class SFrame(tk.Frame):
    pass
