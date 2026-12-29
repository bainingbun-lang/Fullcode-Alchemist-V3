import tkinter

NORMAL, ROMAN, BOLD, ITALIC = "normal", "roman", "bold", "italic"


class Font:
    def __init__(self, root=None, font=None, name=None, exists=False, **options):
        self.options = {"family": "sans", "size": 10, "weight": "normal", "slant": "roman", **options}
        if isinstance(font, (tuple, list)):
            self.options.update(zip(("family", "size", "weight", "slant"), font))

    def actual(self, option=None, displayof=None):
        return self.options[option] if option else dict(self.options)

    def configure(self, **options):
        self.options.update(options)

    config = configure

    def measure(self, text, displayof=None):
        return tkinter._font(self).size(str(text))[0]

    def metrics(self, *names, **options):
        font = tkinter._font(self)
        values = {"ascent": font.get_ascent(), "descent": -font.get_descent(), "linespace": font.get_linesize()}
        return values[names[0]] if names else values


def families(root=None, displayof=None):
    return ("sans",)


def nametofont(name, root=None):
    return Font()
