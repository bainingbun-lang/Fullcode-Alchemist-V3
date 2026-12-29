import base64
import io
import math
import sys
import time
import heapq
import itertools
import weakref

import pygame

import fca_screen
from tkinter.constants import *
from tkinter import constants as _constants

wantobjects = 1
TkVersion = TclVersion = 8.6


class TclError(Exception):
    pass


_screen = None
_root = None
_default_root = None


def _display():
    global _screen
    if _screen is None:
        _screen = fca_screen.Screen()
    return _screen


_NAMED = {"systembuttonface": (217, 217, 217), "systemwindow": (255, 255, 255), "systemwindowtext": (0, 0, 0),
          "systembuttontext": (0, 0, 0), "systemhighlight": (0, 120, 215), "green": (0, 128, 0), "purple": (128, 0, 128),
          "maroon": (128, 0, 0), "gray": (128, 128, 128), "grey": (128, 128, 128)}


def _color(value, default=None):
    if value is None:
        return default
    if isinstance(value, (tuple, list)):
        return tuple(value)
    text = str(value).replace(" ", "").lower()
    if not text:
        return None
    if text in _NAMED:
        return _NAMED[text]
    if text.startswith("#"):
        digits = text[1:]
        step = len(digits) // 3
        if step and len(digits) % 3 == 0:
            try:
                return tuple(int(digits[i * step:(i + 1) * step], 16) * 255 // (16 ** step - 1) for i in range(3))
            except ValueError:
                pass
    elif text in pygame.color.THECOLORS:
        return pygame.color.THECOLORS[text][:3]
    raise TclError(f'unknown color name "{value}"')


def _font(spec):
    family, size, styles = "", 10, ""
    if spec is not None and hasattr(spec, "actual"):
        spec = (spec.options["family"], spec.options["size"], spec.options["weight"], spec.options["slant"])
    if isinstance(spec, str):
        words = spec.split()
        numbers = [i for i, word in enumerate(words) if word.lstrip("-").isdigit()]
        if numbers:
            size, styles = int(words[numbers[0]]), " ".join(words[numbers[0] + 1:])
    elif spec:
        if len(spec) > 1:
            size = int(spec[1])
        styles = " ".join(map(str, spec[2:]))
    pixels = -size if size < 0 else (size or 10) * 4 / 3
    return fca_screen.font(pixels, "bold" in styles, "italic" in styles)


def _text_surface(text, font, color, width=0, justify="center"):
    lines = []
    for paragraph in str(text).split("\n"):
        if width and font.size(paragraph)[0] > width:
            line = ""
            for word in paragraph.split(" "):
                candidate = f"{line} {word}" if line else word
                if line and font.size(candidate)[0] > width:
                    lines.append(line)
                    line = word
                else:
                    line = candidate
            lines.append(line)
        else:
            lines.append(paragraph)
    rendered = [font.render(line.replace("\x00", ""), True, color) for line in lines]
    height = font.get_linesize()
    result = pygame.Surface((max(s.get_width() for s in rendered) or 1, height * len(rendered)), pygame.SRCALPHA)
    for index, surface in enumerate(rendered):
        free = result.get_width() - surface.get_width()
        x = {"left": 0, "right": free}.get(justify, free // 2)
        result.blit(surface, (x, index * height))
    return result


def _anchored(x, y, size, anchor):
    width, height = size
    anchor = "" if anchor in (None, "center") else str(anchor)
    left = x if "w" in anchor else x - width if "e" in anchor else x - width / 2
    top = y if "n" in anchor else y - height if "s" in anchor else y - height / 2
    return pygame.Rect(round(left), round(top), width, height)


def _pixels(value):
    if isinstance(value, (tuple, list)):
        return _pixels(value[0]) if value else 0
    try:
        return int(float(str(value).rstrip("cmip") or 0))
    except ValueError:
        return 0


def _pair(value):
    if isinstance(value, (tuple, list)):
        return _pixels(value[0]), _pixels(value[-1])
    words = str(value).split()
    if len(words) == 2:
        return _pixels(words[0]), _pixels(words[1])
    return _pixels(value), _pixels(value)


class Event:
    def __init__(self, **values):
        self.x = self.y = self.x_root = self.y_root = self.num = self.delta = 0
        self.keysym, self.char, self.keycode, self.keysym_num = "??", "", 0, 0
        self.widget = self.type = None
        self.__dict__.update(values)


_KEYSYMS = {"up": "Up", "down": "Down", "left": "Left", "right": "Right", "return": "Return", "escape": "Escape",
            "space": "space", "backspace": "BackSpace", "tab": "Tab", "left shift": "Shift_L",
            "right shift": "Shift_R", "left ctrl": "Control_L", "right ctrl": "Control_R", "left alt": "Alt_L",
            "right alt": "Alt_R", "delete": "Delete", "home": "Home", "end": "End", "page up": "Prior",
            "page down": "Next", "-": "minus", "+": "plus", "=": "equal", ".": "period", ",": "comma",
            "enter": "KP_Enter", "insert": "Insert", **{f"f{n}": f"F{n}" for n in range(1, 13)}}


def _sequence(text):
    body = text[1:-1] if text.startswith("<") and text.endswith(">") and len(text) > 1 else text
    parts = [part for part in body.split("-") if part] or ["minus"]
    modifiers = {"Double", "Triple", "Control", "Shift", "Alt", "Any"}
    held = set()
    while len(parts) > 1 and parts[0] in modifiers:
        held.add(parts.pop(0))
    motion = next((p for p in parts if p in ("B1", "B2", "B3")), None)
    if "Motion" in parts:
        return ("Motion", int(motion[1]) if motion else None)
    head = parts[0]
    detail = parts[1] if len(parts) > 1 else None
    if head in ("Button", "ButtonPress"):
        return ("Double" if "Double" in held else "Button", int(detail) if detail else None)
    if head == "ButtonRelease":
        return ("Release", int(detail) if detail else None)
    if head in ("1", "2", "3") and text.startswith("<"):
        return ("Button", int(head))
    if head in ("Key", "KeyPress"):
        return ("Key", detail)
    if head == "KeyRelease":
        return ("KeyRelease", detail)
    if head in ("Enter", "Leave", "Configure", "FocusIn", "FocusOut", "Destroy", "MouseWheel", "Map", "Unmap", "Expose"):
        return (head, None)
    return ("Key", "space" if head == " " else head)


class Misc:
    def __init__(self):
        self.children = {}
        self.options = {}
        self.bindings = {}
        self.manager = None
        self.info = {}
        self.rect = pygame.Rect(0, 0, 0, 0)
        self.grid_rows, self.grid_columns = {}, {}
        self.propagate = True

    def _changed(self):
        if _root:
            _root.dirty = True

    def configure(self, cnf=None, **options):
        if isinstance(cnf, str):
            return (cnf, cnf, cnf, "", self.cget(cnf))
        options = {**(cnf or {}), **options}
        if not options:
            return {key: (key, key, key, "", value) for key, value in self.options.items()}
        self.options.update({_canonical(key): value for key, value in options.items()})
        self._changed()

    config = configure

    def cget(self, key):
        key = _canonical(key)
        if key in self.options:
            return self.options[key]
        return self._defaults().get(key, "")

    def _defaults(self):
        return {"text": "", "bg": "#d9d9d9", "fg": "black", "state": "normal", "width": 0, "height": 0}

    __getitem__ = cget

    def __setitem__(self, key, value):
        self.configure(**{key: value})

    def keys(self):
        return list(self.options)

    def __str__(self):
        return getattr(self, "path", ".")

    tk = property(lambda self: self)

    def call(self, *args):
        return ""

    eval = call

    def winfo_children(self):
        return list(self.children.values())

    def winfo_toplevel(self):
        widget = self
        while not isinstance(widget, (Tk, Toplevel)) and widget.master:
            widget = widget.master
        return widget

    def _root(self):
        return _root

    def nametowidget(self, name):
        widget = _root
        for part in str(name).split("."):
            if part:
                widget = widget.children[part]
        return widget

    def winfo_width(self):
        _root._layout()
        return self.rect.width or 1

    def winfo_height(self):
        _root._layout()
        return self.rect.height or 1

    def winfo_reqwidth(self):
        return self._natural()[0]

    def winfo_reqheight(self):
        return self._natural()[1]

    def winfo_x(self):
        _root._layout()
        return self.rect.x - (self.master.rect.x if self.master else 0)

    def winfo_y(self):
        _root._layout()
        return self.rect.y - (self.master.rect.y if self.master else 0)

    def winfo_rootx(self):
        _root._layout()
        return self.rect.x

    def winfo_rooty(self):
        _root._layout()
        return self.rect.y

    def winfo_screenwidth(self):
        return _display().window.get_width()

    def winfo_screenheight(self):
        return _display().window.get_height()

    def winfo_pointerx(self):
        return _root.pointer[0]

    def winfo_pointery(self):
        return _root.pointer[1]

    def winfo_exists(self):
        return int(not getattr(self, "destroyed", False))

    def winfo_ismapped(self):
        return int(self.manager is not None)

    def winfo_id(self):
        return id(self)

    def winfo_pathname(self, identifier, displayof=0):
        return str(self)

    def winfo_name(self):
        return self.name

    def winfo_class(self):
        return type(self).__name__

    def winfo_parent(self):
        return str(self.master) if self.master else ""

    def winfo_viewable(self):
        return 1

    def winfo_vrootwidth(self):
        return self.winfo_screenwidth()

    def winfo_vrootheight(self):
        return self.winfo_screenheight()

    def winfo_rgb(self, color):
        value = _color(color) or (0, 0, 0)
        return tuple(channel * 257 for channel in value[:3])

    def winfo_fpixels(self, value):
        return float(_pixels(value))

    def after(self, ms, func=None, *args):
        if func is None:
            end = time.monotonic() + ms / 1000
            while time.monotonic() < end:
                time.sleep(0.005)
            return
        return _root._schedule(ms, func, args)

    def after_idle(self, func, *args):
        return _root._schedule(0, func, args)

    def after_cancel(self, identifier):
        _root.cancelled.add(identifier)

    def update(self):
        _root._step()

    def update_idletasks(self):
        _root._layout()
        _root._render()

    def mainloop(self, n=0):
        _root._run()

    def quit(self):
        _root.running = False

    def destroy(self):
        for child in list(self.children.values()):
            child.destroy()
        self.destroyed = True
        if self.master:
            self.master.children.pop(self.name, None)
        self._changed()

    def bind(self, sequence=None, func=None, add=None):
        if func is None:
            return ""
        key = _sequence(sequence)
        if not add or add == "":
            self.bindings[key] = []
        self.bindings.setdefault(key, []).append(func)
        self._changed()
        return f"{sequence}{id(func)}"

    def bind_all(self, sequence=None, func=None, add=None):
        if func is not None:
            _root.all_bindings.setdefault(_sequence(sequence), []).append(func)

    def bind_class(self, name, sequence=None, func=None, add=None):
        self.bind_all(sequence, func, add)

    def unbind(self, sequence, funcid=None):
        self.bindings.pop(_sequence(sequence), None)

    def unbind_all(self, sequence):
        _root.all_bindings.pop(_sequence(sequence), None)

    def event_generate(self, sequence, **values):
        kind, detail = _sequence(sequence)
        for func in self.bindings.get((kind, detail), []):
            func(Event(widget=self, **values))

    def focus_set(self):
        _root.focus = self
        self._changed()

    focus = focus_force = focus_set

    def focus_get(self):
        return _root.focus

    def grab_set(self):
        _root.grab = self

    def grab_release(self):
        _root.grab = None

    def wait_window(self, window=None):
        window = window or self
        while _root.running and not getattr(window, "destroyed", False):
            _root._step()
            time.sleep(0.01)

    def bell(self):
        pass

    def lift(self, above=None):
        if self.master and self.name in self.master.children:
            self.master.children[self.name] = self.master.children.pop(self.name)
            self._changed()

    tkraise = lift

    def lower(self, below=None):
        if self.master and self.name in self.master.children:
            others = {key: value for key, value in self.master.children.items() if key != self.name}
            self.master.children.clear()
            self.master.children.update({self.name: self, **others})
            self._changed()

    def option_add(self, *args):
        pass

    def clipboard_clear(self):
        pass

    def clipboard_append(self, text):
        pygame.scrap.put_text(str(text))

    def register(self, func):
        return func

    def tk_setPalette(self, *args, **options):
        pass

    def grid_rowconfigure(self, index, cnf=None, **options):
        for i in (index if isinstance(index, (tuple, list)) else [index]):
            self.grid_rows.setdefault(i, {}).update(cnf or {}, **options)

    def grid_columnconfigure(self, index, cnf=None, **options):
        for i in (index if isinstance(index, (tuple, list)) else [index]):
            self.grid_columns.setdefault(i, {}).update(cnf or {}, **options)

    rowconfigure = grid_rowconfigure
    columnconfigure = grid_columnconfigure

    def pack_propagate(self, flag=None):
        self.propagate = bool(flag)

    grid_propagate = pack_propagate

    def _managed(self, manager):
        return [child for child in self.children.values() if child.manager == manager]

    def pack_slaves(self):
        return self._managed("pack")

    def grid_slaves(self, row=None, column=None):
        return [child for child in self._managed("grid")
                if (row is None or child.info["row"] == row) and (column is None or child.info["column"] == column)]

    def place_slaves(self):
        return self._managed("place")

    def _content(self):
        return (0, 0)

    def _natural(self):
        packed, gridded = self._managed("pack"), self._managed("grid")
        width, height = self._content()
        if (packed or gridded) and self.propagate:
            border = _pixels(self.options.get("bd", self.options.get("borderwidth", 0)))
            extra_x = 2 * (_pixels(self.options.get("padx", 0)) + border)
            extra_y = 2 * (_pixels(self.options.get("pady", 0)) + border)
            if packed:
                width = height = 0
                for child in reversed(packed):
                    w, h = child._natural()
                    w += sum(_pair(child.info.get("padx", 0))) + 2 * _pixels(child.info.get("ipadx", 0))
                    h += sum(_pair(child.info.get("pady", 0))) + 2 * _pixels(child.info.get("ipady", 0))
                    if child.info.get("side", "top") in ("left", "right"):
                        width, height = width + w, max(height, h)
                    else:
                        width, height = max(width, w), height + h
            else:
                columns, rows = self._tracks()
                width, height = sum(columns.values()), sum(rows.values())
            width, height = width + extra_x, height + extra_y
        return width, height

    def _tracks(self):
        columns, rows = {}, {}
        for axis, sizes, key, span, pad, index, config in (
                (0, columns, "column", "columnspan", "padx", "ipadx", self.grid_columns),
                (1, rows, "row", "rowspan", "pady", "ipady", self.grid_rows)):
            for number, options in config.items():
                if options.get("minsize"):
                    sizes[number] = _pixels(options["minsize"])
            children = sorted(self._managed("grid"), key=lambda c: c.info.get(span, 1))
            for child in children:
                need = child._natural()[axis] + sum(_pair(child.info.get(pad, 0))) + 2 * _pixels(child.info.get(index, 0))
                first, count = child.info[key], child.info.get(span, 1)
                have = sum(sizes.get(i, 0) for i in range(first, first + count))
                for i in range(first, first + count):
                    sizes[i] = sizes.get(i, 0) + max(0, need - have + i - first) // count if need > have else sizes.get(i, 0)
        return columns, rows

    def _arrange(self):
        border = _pixels(self.options.get("bd", self.options.get("borderwidth", 0)))
        inner = self.rect.inflate(-2 * (_pixels(self.options.get("padx", 0)) + border) if self.children else 0,
                                  -2 * (_pixels(self.options.get("pady", 0)) + border) if self.children else 0)
        packed = self._managed("pack")
        cavity = inner.copy()
        for position, child in enumerate(packed):
            info = child.info
            side = info.get("side", "top")
            padx, pady = _pair(info.get("padx", 0)), _pair(info.get("pady", 0))
            width, height = child._natural()
            width += 2 * _pixels(info.get("ipadx", 0))
            height += 2 * _pixels(info.get("ipady", 0))
            horizontal = side in ("left", "right")
            extra = 0
            if info.get("expand"):
                used, expanding = 0, 0
                for other in packed[position:]:
                    w, h = other._natural()
                    across = other.info.get("side", "top") in ("left", "right")
                    if across == horizontal:
                        used += w + sum(_pair(other.info.get("padx", 0))) if horizontal else h + sum(_pair(other.info.get("pady", 0)))
                        expanding += bool(other.info.get("expand"))
                extra = max(0, (cavity.width if horizontal else cavity.height) - used) // max(1, expanding)
            if horizontal:
                taken = max(0, min(cavity.width, width + sum(padx) + extra))
                parcel = pygame.Rect(cavity.x if side == "left" else cavity.right - taken, cavity.y, taken, cavity.height)
                cavity.width -= taken
                if side == "left":
                    cavity.x += taken
            else:
                taken = max(0, min(cavity.height, height + sum(pady) + extra))
                parcel = pygame.Rect(cavity.x, cavity.y if side == "top" else cavity.bottom - taken, cavity.width, taken)
                cavity.height -= taken
                if side == "top":
                    cavity.y += taken
            room = pygame.Rect(parcel.x + padx[0], parcel.y + pady[0],
                               max(0, parcel.width - sum(padx)), max(0, parcel.height - sum(pady)))
            fill = info.get("fill", "none")
            width = room.width if fill in ("x", "both") else min(width, room.width)
            height = room.height if fill in ("y", "both") else min(height, room.height)
            anchor = info.get("anchor", "center")
            x = room.x if "w" in anchor and anchor != "center" else room.right - width if "e" in anchor and anchor != "center" else room.centerx - width // 2
            y = room.y if "n" in anchor and anchor != "center" else room.bottom - height if "s" in anchor else room.centery - height // 2
            child.rect = pygame.Rect(x, y, width, height)
        gridded = self._managed("grid")
        if gridded:
            columns, rows = self._tracks()
            for sizes, config, space in ((columns, self.grid_columns, inner.width), (rows, self.grid_rows, inner.height)):
                weights = {i: options.get("weight", 0) for i, options in config.items() if options.get("weight")}
                free = space - sum(sizes.values())
                if weights and free > 0:
                    for i, weight in weights.items():
                        sizes[i] = sizes.get(i, 0) + free * weight // sum(weights.values())
            for child in gridded:
                info = child.info
                padx, pady = _pair(info.get("padx", 0)), _pair(info.get("pady", 0))
                x = inner.x + sum(v for i, v in columns.items() if i < info["column"])
                y = inner.y + sum(v for i, v in rows.items() if i < info["row"])
                w = sum(columns.get(i, 0) for i in range(info["column"], info["column"] + info.get("columnspan", 1)))
                h = sum(rows.get(i, 0) for i in range(info["row"], info["row"] + info.get("rowspan", 1)))
                room = pygame.Rect(x + padx[0], y + pady[0], max(0, w - sum(padx)), max(0, h - sum(pady)))
                width, height = child._natural()
                sticky = str(info.get("sticky", ""))
                width = room.width if "e" in sticky and "w" in sticky else min(width, room.width)
                height = room.height if "n" in sticky and "s" in sticky else min(height, room.height)
                left = room.x if "w" in sticky else room.right - width if "e" in sticky else room.centerx - width // 2
                top = room.y if "n" in sticky else room.bottom - height if "s" in sticky else room.centery - height // 2
                child.rect = pygame.Rect(left, top, width, height)
        for child in self._managed("place"):
            info = child.info
            width, height = child._natural()
            if "width" in info or "relwidth" in info:
                width = _pixels(info.get("width", 0)) + int(float(info.get("relwidth", 0)) * self.rect.width)
            if "height" in info or "relheight" in info:
                height = _pixels(info.get("height", 0)) + int(float(info.get("relheight", 0)) * self.rect.height)
            x = self.rect.x + _pixels(info.get("x", 0)) + float(info.get("relx", 0)) * self.rect.width
            y = self.rect.y + _pixels(info.get("y", 0)) + float(info.get("rely", 0)) * self.rect.height
            anchor = info.get("anchor", "nw")
            child.rect = _anchored(x, y, (width, height), anchor)
        for child in self.children.values():
            if child.manager:
                child._arrange()

    def _draw(self, surface):
        pass

    def _paint(self, surface):
        self._draw(surface)
        for child in list(self.children.values()):
            if child.manager:
                previous = surface.get_clip()
                surface.set_clip(child.rect.clip(previous))
                child._paint(surface)
                surface.set_clip(previous)

    def _at(self, position):
        for child in reversed(list(self.children.values())):
            if child.manager and child.rect.collidepoint(position):
                return child._at(position)
        return self

    def _click(self, x, y):
        pass


def _canonical(key):
    key = key.rstrip("_")
    return {"background": "bg", "foreground": "fg", "borderwidth": "bd"}.get(key, key)


_counter = itertools.count(1)


class Widget(Misc):
    def __init__(self, master=None, cnf=None, **options):
        super().__init__()
        self.master = master if master is not None else _ensure_root()
        options = {**(cnf or {}), **options}
        self.name = str(options.pop("name", f"!{type(self).__name__.lower()}{next(_counter)}"))
        self.path = f"{'' if self.master.path == '.' else self.master.path}.{self.name}"
        self.master.children[self.name] = self
        self.options = {_canonical(key): value for key, value in options.items()}
        self._changed()

    def pack(self, cnf=None, **options):
        self._manage("pack", {**(cnf or {}), **options})

    pack_configure = pack

    def grid(self, cnf=None, **options):
        info = {**(cnf or {}), **options}
        others = [c for c in self.master._managed("grid") if c is not self]
        info.setdefault("row", self.info.get("row", max((c.info["row"] + 1 for c in others), default=0)))
        info.setdefault("column", self.info.get("column", 0))
        self._manage("grid", info)

    grid_configure = grid

    def place(self, cnf=None, **options):
        self._manage("place", {**(cnf or {}), **options})

    place_configure = place

    def _manage(self, manager, info):
        container = info.pop("in_", None)
        if container is not None and container is not self.master:
            self.master.children.pop(self.name, None)
            self.master = container
            container.children[self.name] = self
        self.info = {**(self.info if self.manager == manager else {}), **info}
        self.manager = manager
        self._changed()

    def pack_forget(self):
        self.manager = None
        self._changed()

    grid_forget = grid_remove = place_forget = forget = pack_forget

    def pack_info(self):
        return dict(self.info)

    grid_info = place_info = pack_info

    def _background(self):
        widget = self
        while widget:
            value = widget.options.get("bg") or widget.options.get("style_bg")
            if value:
                return _color(value)
            if not widget.options.get("themed"):
                return (217, 217, 217)
            widget = widget.master
        return (217, 217, 217)

    def _draw(self, surface):
        color = self._background()
        if color:
            surface.fill(color, self.rect)


Pack = Place = Widget


class Grid:
    columnconfigure = grid_columnconfigure = Misc.grid_columnconfigure
    rowconfigure = grid_rowconfigure = Misc.grid_rowconfigure
    grid = grid_configure = Widget.grid


class Frame(Widget):
    def _content(self):
        return (_pixels(self.options.get("width", 0)), _pixels(self.options.get("height", 0)))


class LabelFrame(Frame):
    pass


class PanedWindow(Frame):
    def add(self, child, **options):
        child.pack(side="left")


class Label(Widget):
    button = False

    def _value(self):
        variable = self.options.get("textvariable")
        return variable.get() if variable is not None else self.options.get("text", "")

    def _surface(self):
        font = _font(self.options.get("font"))
        disabled = str(self.options.get("state")) == "disabled"
        color = (150, 150, 150) if disabled else _color(self.options.get("fg"), (0, 0, 0)) or (0, 0, 0)
        return _text_surface(self._value(), font, color, _pixels(self.options.get("wraplength", 0)),
                             self.options.get("justify", "center"))

    def _content(self):
        font = _font(self.options.get("font"))
        border = 2 * _pixels(self.options.get("bd", 2))
        padx = 2 * _pixels(self.options.get("padx", 9 if self.button else 1))
        pady = 2 * _pixels(self.options.get("pady", 3 if self.button else 1))
        width, height = _pixels(self.options.get("width", 0)), _pixels(self.options.get("height", 0))
        image = _image(self.options.get("image"))
        if image:
            w, h = image.width(), image.height()
            return (max(width, w) + border, max(height, h) + border)
        surface = self._surface()
        w = width * font.size("0")[0] if width else surface.get_width()
        h = height * font.get_linesize() if height else surface.get_height()
        return (w + padx + border, h + pady + border)

    def _draw(self, surface):
        color = self._background()
        if self.button and _root.pressed is self:
            color = _color(self.options.get("activebackground"), tuple(c * 3 // 4 for c in color))
        surface.fill(color, self.rect)
        image = _image(self.options.get("image"))
        content = image.surface if image else self._surface()
        anchor = self.options.get("anchor", "center")
        x = self.rect.x + 3 if "w" in anchor else self.rect.right - 3 - content.get_width() if "e" in anchor and anchor != "center" else self.rect.centerx - content.get_width() // 2
        surface.blit(content, (x, self.rect.centery - content.get_height() // 2))
        relief = self.options.get("relief", "raised" if self.button else "flat")
        thickness = _pixels(self.options.get("bd", 2))
        if relief != "flat" and thickness:
            light, dark = (245, 245, 245), (110, 110, 110)
            if relief == "sunken" or (self.button and _root.pressed is self):
                light, dark = dark, light
            r = self.rect
            pygame.draw.lines(surface, light, False, [(r.left, r.bottom - 1), r.topleft, (r.right - 1, r.top)], thickness)
            pygame.draw.lines(surface, dark, False, [(r.left, r.bottom - 1), (r.right - 1, r.bottom - 1), (r.right - 1, r.top)], thickness)


class Message(Label):
    pass


class Button(Label):
    button = True

    def invoke(self):
        command = self.options.get("command")
        if command and str(self.options.get("state", "normal")) != "disabled":
            return command()

    def _click(self, x, y):
        self.invoke()

    def flash(self):
        pass


class Checkbutton(Button):
    def _value(self):
        variable = self.options.get("variable")
        mark = "[x] " if variable is not None and variable.get() == self.options.get("onvalue", 1) else "[  ] "
        return mark + str(self.options.get("text", ""))

    def invoke(self):
        variable = self.options.get("variable")
        if variable is not None:
            on = self.options.get("onvalue", 1)
            variable.set(self.options.get("offvalue", 0) if variable.get() == on else on)
        return super().invoke()


class Radiobutton(Button):
    def _value(self):
        variable = self.options.get("variable")
        mark = "(o) " if variable is not None and variable.get() == self.options.get("value") else "(  ) "
        return mark + str(self.options.get("text", ""))

    def invoke(self):
        variable = self.options.get("variable")
        if variable is not None:
            variable.set(self.options.get("value"))
        return super().invoke()


class Entry(Widget):
    def __init__(self, master=None, cnf=None, **options):
        super().__init__(master, cnf, **options)
        self.text = ""

    def get(self):
        variable = self.options.get("textvariable")
        return str(variable.get()) if variable is not None else self.text

    def _set(self, text):
        self.text = text
        variable = self.options.get("textvariable")
        if variable is not None:
            variable.set(text)
        self._changed()

    def _index(self, index):
        return len(self.get()) if str(index) in ("end", "insert") else int(index)

    def insert(self, index, value):
        text, at = self.get(), self._index(index)
        self._set(text[:at] + str(value) + text[at:])

    def delete(self, first, last=None):
        text, start = self.get(), self._index(first)
        end = start + 1 if last is None else self._index(last)
        self._set(text[:start] + text[end:])

    def icursor(self, index):
        pass

    def select_range(self, start, end):
        pass

    def _content(self):
        font = _font(self.options.get("font"))
        return (_pixels(self.options.get("width", 20)) * font.size("0")[0] + 8, font.get_linesize() + 6)

    def _draw(self, surface):
        surface.fill(_color(self.options.get("bg"), (255, 255, 255)) or (255, 255, 255), self.rect)
        show = self.options.get("show")
        value = str(show) * len(self.get()) if show else self.get()
        content = _text_surface(value, _font(self.options.get("font")), _color(self.options.get("fg"), (0, 0, 0)))
        surface.blit(content, (self.rect.x + 4, self.rect.centery - content.get_height() // 2))
        pygame.draw.rect(surface, (0, 120, 215) if _root.focus is self else (120, 120, 120), self.rect, 1)

    def _click(self, x, y):
        self.focus_set()


class Spinbox(Entry):
    pass


class Text(Entry):
    def _index(self, index):
        index = str(index)
        if index.startswith("end") or index == "insert":
            return len(self.get())
        line, _, column = index.partition(".")
        lines = self.get().split("\n")
        return sum(len(l) + 1 for l in lines[:int(line) - 1]) + (int(column) if column.isdigit() else 0)

    def get(self, first="1.0", last="end"):
        return self.text[self._index(first):self._index(last)] if self.text else ""

    def insert(self, index, value, *tags):
        at = self._index(index)
        self.text = self.text[:at] + str(value) + self.text[at:]
        self._changed()

    def delete(self, first, last=None):
        start = self._index(first)
        end = start + 1 if last is None else self._index(last)
        self.text = self.text[:start] + self.text[end:]
        self._changed()

    def see(self, index):
        pass

    def tag_config(self, *args, **options):
        pass

    tag_configure = tag_add = tag_config

    def _content(self):
        font = _font(self.options.get("font"))
        return (_pixels(self.options.get("width", 80)) * font.size("0")[0], _pixels(self.options.get("height", 24)) * font.get_linesize())

    def _draw(self, surface):
        surface.fill(_color(self.options.get("bg"), (255, 255, 255)) or (255, 255, 255), self.rect)
        content = _text_surface(self.text, _font(self.options.get("font")), _color(self.options.get("fg"), (0, 0, 0)),
                                self.rect.width, "left")
        area = pygame.Rect(0, max(0, content.get_height() - self.rect.height), self.rect.width, self.rect.height)
        surface.blit(content, self.rect.topleft, area)


class Listbox(Widget):
    def __init__(self, master=None, cnf=None, **options):
        super().__init__(master, cnf, **options)
        self.items, self.selected = [], ()

    def insert(self, index, *values):
        at = len(self.items) if str(index) == "end" else int(index)
        self.items[at:at] = values
        self._changed()

    def delete(self, first, last=None):
        start = len(self.items) - 1 if str(first) == "end" else int(first)
        end = start + 1 if last is None else len(self.items) if str(last) == "end" else int(last) + 1
        del self.items[start:end]
        self.selected = ()

    def get(self, first, last=None):
        if last is None:
            return self.items[int(first)]
        return tuple(self.items[int(first):len(self.items) if str(last) == "end" else int(last) + 1])

    def size(self):
        return len(self.items)

    def curselection(self):
        return self.selected

    def _line(self):
        return _font(self.options.get("font")).get_linesize()

    def _content(self):
        font = _font(self.options.get("font"))
        return (_pixels(self.options.get("width", 20)) * font.size("0")[0], _pixels(self.options.get("height", 10)) * self._line())

    def _draw(self, surface):
        surface.fill(_color(self.options.get("bg"), (255, 255, 255)) or (255, 255, 255), self.rect)
        for i, item in enumerate(self.items):
            row = pygame.Rect(self.rect.x, self.rect.y + i * self._line(), self.rect.width, self._line())
            if i in self.selected:
                surface.fill((0, 120, 215), row)
            surface.blit(_text_surface(item, _font(self.options.get("font")), (0, 0, 0)), row.topleft)

    def _click(self, x, y):
        index = y // self._line()
        if 0 <= index < len(self.items):
            self.selected = (index,)
            for func in self.bindings.get(("<<ListboxSelect>>", None), []) + self.bindings.get(("Key", "<ListboxSelect>"), []):
                func(Event(widget=self))


class Scale(Widget):
    def __init__(self, master=None, cnf=None, **options):
        super().__init__(master, cnf, **options)
        self.value = self.options.get("from", self.options.get("from_", 0))

    def get(self):
        variable = self.options.get("variable")
        return variable.get() if variable is not None else self.value

    def set(self, value):
        self.value = value
        if self.options.get("variable") is not None:
            self.options["variable"].set(value)
        self._changed()

    def _content(self):
        length = _pixels(self.options.get("length", 100))
        return (length, 30) if self.options.get("orient") == "horizontal" else (30, length)

    def _draw(self, surface):
        surface.fill(self._background(), self.rect)
        low, high = float(self.options.get("from", 0)), float(self.options.get("to", 100))
        part = (float(self.get()) - low) / ((high - low) or 1)
        across = self.options.get("orient") == "horizontal"
        pygame.draw.line(surface, (110, 110, 110), (self.rect.x, self.rect.centery) if across else (self.rect.centerx, self.rect.y),
                         (self.rect.right, self.rect.centery) if across else (self.rect.centerx, self.rect.bottom), 6)
        center = (self.rect.x + int(part * self.rect.width), self.rect.centery) if across else (self.rect.centerx, self.rect.y + int(part * self.rect.height))
        pygame.draw.circle(surface, (0, 120, 215), center, 11)

    def _click(self, x, y):
        low, high = float(self.options.get("from", 0)), float(self.options.get("to", 100))
        part = x / max(1, self.rect.width) if self.options.get("orient") == "horizontal" else y / max(1, self.rect.height)
        value = low + max(0, min(1, part)) * (high - low)
        self.set(round(value) if float(self.options.get("resolution", 1)) >= 1 else value)
        if self.options.get("command"):
            self.options["command"](str(self.get()))


class Scrollbar(Widget):
    def set(self, *args):
        pass

    def get(self):
        return (0.0, 1.0)

    def _draw(self, surface):
        pass


class Menu(Widget):
    def add_command(self, **options):
        pass

    add_cascade = add_separator = add_checkbutton = add_radiobutton = add = add_command

    def delete(self, *args):
        pass

    def entryconfig(self, *args, **options):
        pass

    entryconfigure = entryconfig


class Menubutton(Button):
    pass


class OptionMenu(Button):
    def __init__(self, master, variable, value, *values, command=None):
        self.values, self.chosen = (value, *values), command
        super().__init__(master, textvariable=variable)

    def invoke(self):
        variable = self.options["textvariable"]
        current = variable.get()
        index = self.values.index(current) + 1 if current in self.values else 0
        variable.set(self.values[index % len(self.values)])
        if self.chosen:
            self.chosen(variable.get())


class _Item:
    def __init__(self, kind, coords, options):
        self.kind, self.coords, self.options = kind, coords, options
        self.cache = None

    def tags(self):
        value = self.options.get("tags", self.options.get("tag", ()))
        if isinstance(value, str):
            return tuple(value.split())
        return tuple(value)


def _flat(args):
    result = []
    for value in args:
        if isinstance(value, (tuple, list)):
            result.extend(_flat(value))
        else:
            result.append(float(value))
    return result


class Canvas(Widget):
    def __init__(self, master=None, cnf=None, **options):
        super().__init__(master, cnf, **options)
        self.items = {}
        self.order = []
        self.tag_bindings = {}
        self.next_item = 1
        self.view = [0.0, 0.0]

    def _defaults(self):
        return {**super()._defaults(), "width": 380, "height": 265}

    def _content(self):
        return (_pixels(self.options.get("width", 380)), _pixels(self.options.get("height", 265)))

    def _create(self, kind, args, options):
        if args and isinstance(args[-1], dict):
            args, options = args[:-1], {**args[-1], **options}
        identifier = self.next_item
        self.next_item += 1
        self.items[identifier] = _Item(kind, _flat(args), dict(options))
        self.order.append(identifier)
        self._changed()
        return identifier

    def create_rectangle(self, *args, **options):
        return self._create("rectangle", args, options)

    def create_oval(self, *args, **options):
        return self._create("oval", args, options)

    def create_line(self, *args, **options):
        return self._create("line", args, options)

    def create_polygon(self, *args, **options):
        return self._create("polygon", args, options)

    def create_text(self, *args, **options):
        return self._create("text", args, options)

    def create_image(self, *args, **options):
        return self._create("image", args, options)

    def create_arc(self, *args, **options):
        return self._create("arc", args, options)

    def create_window(self, *args, **options):
        identifier = self._create("window", args, options)
        widget = options.get("window")
        if widget:
            widget.manager = "place"
            widget.info = {"x": self.items[identifier].coords[0] - self.view[0], "y": self.items[identifier].coords[1] - self.view[1],
                           "anchor": options.get("anchor", "center"),
                           **{k: options[k] for k in ("width", "height") if k in options}}
        return identifier

    def find_withtag(self, tag):
        if isinstance(tag, int):
            return (tag,) if tag in self.items else ()
        if tag == "all":
            return tuple(self.order)
        if str(tag).isdigit():
            return (int(tag),) if int(tag) in self.items else ()
        if tag == "current":
            current = self._item_at(_root.pointer[0] - self.rect.x, _root.pointer[1] - self.rect.y)
            return (current,) if current else ()
        return tuple(i for i in self.order if tag in self.items[i].tags())

    def find_all(self):
        return tuple(self.order)

    def delete(self, *tags):
        for tag in tags:
            for identifier in self.find_withtag(tag):
                del self.items[identifier]
                self.order.remove(identifier)
        self._changed()

    def coords(self, tag, *args):
        found = self.find_withtag(tag)
        if not args:
            return list(self.items[found[0]].coords) if found else []
        if found:
            self.items[found[0]].coords = _flat(args)
            self._changed()

    def move(self, tag, dx, dy):
        for identifier in self.find_withtag(tag):
            coords = self.items[identifier].coords
            coords[0::2] = [x + float(dx) for x in coords[0::2]]
            coords[1::2] = [y + float(dy) for y in coords[1::2]]
        self._changed()

    def moveto(self, tag, x="", y=""):
        box = self.bbox(tag)
        if box:
            self.move(tag, 0 if x == "" else float(x) - box[0], 0 if y == "" else float(y) - box[1])

    def scale(self, tag, ox, oy, sx, sy):
        for identifier in self.find_withtag(tag):
            coords = self.items[identifier].coords
            coords[0::2] = [ox + (x - ox) * sx for x in coords[0::2]]
            coords[1::2] = [oy + (y - oy) * sy for y in coords[1::2]]
        self._changed()

    def itemconfigure(self, tag, cnf=None, **options):
        found = self.find_withtag(tag)
        if isinstance(cnf, str):
            return (cnf, cnf, cnf, "", self.itemcget(tag, cnf))
        options = {**(cnf or {}), **options}
        for identifier in found:
            self.items[identifier].options.update(options)
            self.items[identifier].cache = None
        self._changed()

    itemconfig = itemconfigure

    def itemcget(self, tag, key):
        found = self.find_withtag(tag)
        return self.items[found[0]].options.get(key, "") if found else ""

    def type(self, tag):
        found = self.find_withtag(tag)
        return self.items[found[0]].kind if found else None

    def gettags(self, tag):
        found = self.find_withtag(tag)
        return self.items[found[0]].tags() if found else ()

    def addtag_withtag(self, newtag, tag):
        for identifier in self.find_withtag(tag):
            item = self.items[identifier]
            item.options["tags"] = item.tags() + (newtag,)

    def dtag(self, tag, delete=None):
        delete = delete or tag
        for identifier in self.find_withtag(tag):
            item = self.items[identifier]
            item.options["tags"] = tuple(t for t in item.tags() if t != delete)
            item.options.pop("tag", None)

    def tag_raise(self, tag, above=None):
        moved = self.find_withtag(tag)
        rest = [i for i in self.order if i not in moved]
        reference = self.find_withtag(above) if above is not None else ()
        at = rest.index(reference[-1]) + 1 if reference and reference[-1] in rest else len(rest)
        self.order = rest[:at] + list(moved) + rest[at:]
        self._changed()

    def tag_lower(self, tag, below=None):
        moved = self.find_withtag(tag)
        rest = [i for i in self.order if i not in moved]
        reference = self.find_withtag(below) if below is not None else ()
        at = rest.index(reference[0]) if reference and reference[0] in rest else 0
        self.order = rest[:at] + list(moved) + rest[at:]
        self._changed()

    lift = tkraise = tag_raise
    lower = tag_lower

    def tag_bind(self, tag, sequence=None, func=None, add=None):
        if func is None:
            return ""
        key = (tag, _sequence(sequence))
        if not add:
            self.tag_bindings[key] = []
        self.tag_bindings.setdefault(key, []).append(func)
        return str(id(func))

    def tag_unbind(self, tag, sequence, funcid=None):
        self.tag_bindings.pop((tag, _sequence(sequence)), None)

    def _box(self, item):
        if not item.coords:
            return None
        xs, ys = item.coords[0::2], item.coords[1::2]
        if item.kind in ("text", "image", "window"):
            content = self._picture(item)
            size = content.get_size() if content else (_pixels(item.options.get("width", 0)), _pixels(item.options.get("height", 0)))
            r = _anchored(xs[0], ys[0], size, item.options.get("anchor"))
            return (r.left, r.top, r.right, r.bottom)
        return (int(min(xs)), int(min(ys)), int(math.ceil(max(xs))), int(math.ceil(max(ys))))

    def bbox(self, *tags):
        boxes = [box for tag in tags for i in self.find_withtag(tag) if (box := self._box(self.items[i]))]
        if not boxes:
            return None
        return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))

    def find_overlapping(self, x1, y1, x2, y2):
        result = []
        for identifier in self.order:
            box = self._box(self.items[identifier])
            if box and box[0] <= max(x1, x2) and box[2] >= min(x1, x2) and box[1] <= max(y1, y2) and box[3] >= min(y1, y2):
                result.append(identifier)
        return tuple(result)

    def find_enclosed(self, x1, y1, x2, y2):
        return tuple(i for i in self.order if (b := self._box(self.items[i])) and b[0] > x1 and b[1] > y1 and b[2] < x2 and b[3] < y2)

    def find_closest(self, x, y, halo=None, start=None):
        def distance(identifier):
            box = self._box(self.items[identifier])
            if not box:
                return float("inf")
            return math.hypot(max(box[0] - x, 0, x - box[2]), max(box[1] - y, 0, y - box[3]))
        if not self.order:
            return ()
        return (min(reversed(self.order), key=distance),)

    def canvasx(self, screenx, gridspacing=None):
        return self.view[0] + float(screenx)

    def canvasy(self, screeny, gridspacing=None):
        return self.view[1] + float(screeny)

    def _region(self):
        value = self.options.get("scrollregion")
        if isinstance(value, str):
            value = value.split()
        return [float(v) for v in value] if value else None

    def xview_moveto(self, fraction):
        region = self._region()
        if region:
            self.view[0] = region[0] + float(fraction) * (region[2] - region[0])
            self._changed()

    def yview_moveto(self, fraction):
        region = self._region()
        if region:
            self.view[1] = region[1] + float(fraction) * (region[3] - region[1])
            self._changed()

    def xview(self, *args):
        return (0.0, 1.0)

    yview = xview

    def _picture(self, item):
        options = item.options
        if item.kind == "image":
            image = _image(options.get("image"))
            return image.surface if image else None
        if item.kind == "text":
            color = _color(options.get("fill"), (0, 0, 0))
            key = (str(options.get("text", "")), str(options.get("font")), color, options.get("width"))
            if not item.cache or item.cache[0] != key:
                item.cache = (key, _text_surface(key[0], _font(options.get("font")), color or (0, 0, 0),
                                                 _pixels(options.get("width", 0)), options.get("justify", "left")))
            return item.cache[1] if color else None
        return None

    def _draw(self, surface):
        background = _color(self.options.get("bg"), (217, 217, 217))
        if background:
            surface.fill(background, self.rect)
        dx, dy = self.rect.x - self.view[0], self.rect.y - self.view[1]
        for identifier in self.order:
            item = self.items.get(identifier)
            if item is None or item.options.get("state") == "hidden" or not item.coords:
                continue
            points = [(item.coords[i] + dx, item.coords[i + 1] + dy) for i in range(0, len(item.coords) - 1, 2)]
            options = item.options
            width = float(options.get("width", 1) or 0) if item.kind not in ("text", "image", "window") else 0
            thickness = max(1, round(width)) if width else 0
            if item.kind in ("image", "text"):
                content = self._picture(item)
                if content:
                    surface.blit(content, _anchored(*points[0], content.get_size(), options.get("anchor")))
            elif item.kind in ("rectangle", "oval") and len(points) >= 2:
                (x1, y1), (x2, y2) = points[:2]
                rect = pygame.Rect(round(min(x1, x2)), round(min(y1, y2)), round(abs(x2 - x1)) + 1, round(abs(y2 - y1)) + 1)
                draw = pygame.draw.rect if item.kind == "rectangle" else pygame.draw.ellipse
                fill, outline = _color(options.get("fill", "")), _color(options.get("outline", "black"))
                if fill:
                    draw(surface, fill, rect)
                if outline and thickness:
                    draw(surface, outline, rect, thickness)
            elif item.kind == "line" and len(points) >= 2:
                color = _color(options.get("fill", "black"))
                if color and thickness:
                    pygame.draw.lines(surface, color, False, points, thickness)
                    if thickness > 2:
                        for point in points:
                            pygame.draw.circle(surface, color, point, thickness / 2)
                    if options.get("arrow") in ("last", "both", "first"):
                        ends = []
                        if options["arrow"] != "first":
                            ends.append((points[-2], points[-1]))
                        if options["arrow"] != "last":
                            ends.append((points[1], points[0]))
                        for (ax, ay), (bx, by) in ends:
                            angle = math.atan2(by - ay, bx - ax)
                            size = 8 + thickness
                            pygame.draw.polygon(surface, color, [(bx, by)] + [
                                (bx - size * math.cos(angle + turn), by - size * math.sin(angle + turn)) for turn in (0.4, -0.4)])
            elif item.kind == "polygon" and len(points) >= 3:
                fill, outline = _color(options.get("fill", "black")), _color(options.get("outline", ""))
                if fill:
                    pygame.draw.polygon(surface, fill, points)
                if outline and thickness:
                    pygame.draw.polygon(surface, outline, points, thickness)
            elif item.kind == "arc" and len(points) >= 2:
                (x1, y1), (x2, y2) = points[:2]
                cx, cy, rx, ry = (x1 + x2) / 2, (y1 + y2) / 2, abs(x2 - x1) / 2, abs(y2 - y1) / 2
                start, extent = math.radians(float(options.get("start", 0))), math.radians(float(options.get("extent", 90)))
                arc = [(cx + rx * math.cos(start + extent * i / 40), cy - ry * math.sin(start + extent * i / 40)) for i in range(41)]
                style = options.get("style", "pieslice")
                shape = [(cx, cy)] + arc if style == "pieslice" else arc
                fill, outline = _color(options.get("fill", "")), _color(options.get("outline", "black"))
                if fill and style != "arc":
                    pygame.draw.polygon(surface, fill, shape)
                if outline and thickness:
                    pygame.draw.lines(surface, outline, style != "arc", shape, thickness)
        border = _pixels(self.options.get("highlightthickness", 0))
        if border:
            pygame.draw.rect(surface, _color(self.options.get("highlightbackground"), (217, 217, 217)), self.rect, border)

    def _item_at(self, x, y):
        cx, cy = self.canvasx(x), self.canvasy(y)
        found = self.find_overlapping(cx - 1, cy - 1, cx + 1, cy + 1)
        return found[-1] if found else None

    def _tag_event(self, key, event):
        item = self._item_at(event.x, event.y)
        if not item:
            return
        for tag in (item, *self.items[item].tags(), "all"):
            for func in list(self.tag_bindings.get((tag, key), [])):
                func(event)


class Wm:
    def title(self, string=None):
        if string is None:
            return self.caption
        self.caption = string

    wm_title = title

    def geometry(self, new=None):
        if new is None:
            _root._layout()
            return f"{self.rect.width}x{self.rect.height}+0+0"
        size = str(new).split("+")[0].split("-")[0]
        if "x" in size:
            self.wanted = tuple(int(float(v)) for v in size.split("x"))
            self._changed()

    wm_geometry = geometry

    def resizable(self, width=None, height=None):
        pass

    wm_resizable = resizable

    def minsize(self, width=None, height=None):
        if width is not None:
            self.minimum = (width, height)

    def maxsize(self, width=None, height=None):
        pass

    def protocol(self, name=None, func=None):
        if name == "WM_DELETE_WINDOW":
            self.on_close = func

    def iconbitmap(self, *args, **options):
        pass

    wm_iconbitmap = iconphoto = wm_iconphoto = iconify = deiconify = withdraw = overrideredirect = iconbitmap
    wm_iconify = wm_deiconify = wm_withdraw = wm_overrideredirect = iconbitmap
    transient = group = positionfrom = sizefrom = iconbitmap

    def attributes(self, *args, **options):
        pass

    wm_attributes = attributes

    def state(self, newstate=None):
        return "normal"

    wm_state = state
    wm_protocol = protocol
    wm_minsize = minsize
    wm_maxsize = maxsize


class Tk(Misc, Wm):
    def __init__(self, screenName=None, baseName=None, className="Tk", useTk=True, sync=False, use=None):
        global _root, _default_root
        super().__init__()
        self.master, self.name, self.path = None, "", "."
        self.wanted, self.minimum, self.on_close, self.caption = None, (0, 0), None, "tk"
        if _root is not None and not getattr(_root, "destroyed", False):
            self.__dict__ = _root.__dict__
            return
        _display()
        self.running, self.destroyed, self.dirty = True, False, True
        self.timers, self.cancelled, self.timer_ids = [], set(), itertools.count(1)
        self.focus, self.grab, self.pressed, self.pointer = None, None, None, (0, 0)
        self.all_bindings = {}
        self.dialog = None
        self.compared = None
        self.surface = None
        _root = _default_root = self

    def _content(self):
        return (_pixels(self.options.get("width", 0)) or 200, _pixels(self.options.get("height", 0)) or 200)

    def _background(self):
        return _color(self.options.get("bg"), (217, 217, 217))

    def _layout(self):
        size = self.wanted
        if not size:
            size = self._natural()
            size = (max(size[0], self.minimum[0]), max(size[1], self.minimum[1]))
        self.rect = pygame.Rect(0, 0, max(1, size[0]), max(1, size[1]))
        self._arrange()

    def _keys(self):
        names = {v: k for k, v in _KEYSYMS.items()}
        sources = [self.bindings, self.all_bindings]
        stack = list(self.children.values())
        while stack:
            widget = stack.pop()
            sources.append(widget.bindings)
            stack.extend(widget.children.values())
        keys, anything = [], False
        for source in sources:
            for kind, detail in source:
                if kind not in ("Key", "KeyRelease"):
                    continue
                if detail is None:
                    anything = True
                elif detail in names:
                    keys.append(names[detail])
                elif len(detail) == 1:
                    keys.append(detail.lower())
        if anything:
            if self.compared is None:
                self.compared = fca_screen.compared_keys()
            keys += self.compared or ["left", "up", "down", "right", "space", "return"]
        return keys

    def _render(self):
        if not self.dirty:
            return
        screen = _display()
        self._layout()
        if self.surface is None or self.surface.get_size() != self.rect.size:
            self.surface = pygame.Surface(self.rect.size)
        screen.fit(self.rect.size)
        focus = self.focus
        editing = isinstance(focus, Entry) and not getattr(focus, "destroyed", False) and self.dialog is None
        screen.type_at(focus.rect.bottom if editing else None)
        screen.set_keys(self._keys())
        self.surface.set_clip(None)
        self.surface.fill(self._background() or (217, 217, 217))
        self._paint(self.surface)
        if self.dialog:
            self.dialog.draw(self.surface)
        if screen.present(self.surface):
            self.dirty = False

    def _schedule(self, ms, func, args):
        number = next(self.timer_ids)
        identifier = f"after#{number}"
        heapq.heappush(self.timers, (time.monotonic() + max(0, int(ms)) / 1000, number, identifier, func, args))
        return identifier

    def _call(self, func, *args):
        try:
            return func(*args)
        except SystemExit:
            raise
        except Exception:
            self.report_callback_exception(*sys.exc_info())

    def report_callback_exception(self, kind, value, trace):
        import traceback
        traceback.print_exception(kind, value, trace)

    def _step(self):
        if self.destroyed:
            return
        for event in list(_display().events()):
            self._call(self._dispatch, *event)
            if self.destroyed:
                return
        now = time.monotonic()
        due = []
        while self.timers and self.timers[0][0] <= now:
            due.append(heapq.heappop(self.timers))
        for _, _, identifier, func, args in due:
            if identifier in self.cancelled:
                self.cancelled.discard(identifier)
            elif not self.destroyed and self.dialog is None:
                self._call(func, *args)
            elif not self.destroyed:
                heapq.heappush(self.timers, (now + 0.05, next(self.timer_ids), identifier, func, args))
        if not self.destroyed:
            self._configure_events()
        if not self.destroyed:
            self._render()

    def _configure_events(self):
        if not self.dirty:
            return
        self._layout()
        stack = [self]
        while stack:
            widget = stack.pop()
            stack.extend(widget.children.values())
            handlers = widget.bindings.get(("Configure", None))
            if handlers and widget.__dict__.get("configured") != widget.rect.size:
                widget.configured = widget.rect.size
                event = Event(widget=widget)
                event.width, event.height = widget.rect.size
                for func in list(handlers):
                    self._call(func, event)

    def _run(self):
        self.running = True
        while self.running and not self.destroyed:
            self._step()
            time.sleep(0.004)

    def _close(self):
        if self.on_close:
            self.on_close()
        else:
            self.destroy()

    def _key(self, kind, name, char):
        keysym = _KEYSYMS.get(name, char if len(name) == 1 and char else name)
        event = Event(keysym=keysym, char=char, keycode=ord(char) if len(char) == 1 else 0, widget=self.focus or self)
        target = self.focus or self
        chain = []
        while target:
            chain.append(target.bindings)
            target = target.master
        if self.focus is None:
            stack = list(self.children.values())
            while stack:
                widget = stack.pop(0)
                chain.append(widget.bindings)
                stack.extend(widget.children.values())
        chain.append(self.all_bindings)
        for bindings in chain:
            found = bindings.get((kind, keysym)) or bindings.get((kind, None)) or []
            for func in list(found):
                self._call(func, event)

    def _dispatch(self, kind, *values):
        if kind == "quit":
            self._close()
            return
        if self.dialog:
            if kind == "up":
                self.dialog.click((values[0], values[1]))
                self.dirty = True
            return
        if kind == "text" and isinstance(self.focus, Entry):
            self.focus.insert("insert", values[0])
        elif kind in ("keydown", "keyup"):
            name, char = values
            if kind == "keydown" and name == "backspace" and isinstance(self.focus, Entry):
                text = self.focus.get()
                if text:
                    self.focus.delete(len(text) - 1)
            self._key("Key" if kind == "keydown" else "KeyRelease", name, char)
            if kind == "keydown" and name == "return" and isinstance(self.focus, Entry):
                self.focus = None
                self.dirty = True
        elif kind in ("down", "up", "motion"):
            x, y = values[0], values[1]
            self.pointer = (x, y)
            if kind == "down":
                self._layout()
                self.pressed = self._at((x, y))
                if isinstance(self.focus, Entry) and not isinstance(self.pressed, Entry):
                    self.focus = None
                self.dirty = True
            widget = self.pressed or self._at((x, y))
            if self.grab and not str(widget).startswith(str(self.grab)):
                return
            local = Event(x=x - widget.rect.x, y=y - widget.rect.y, x_root=x, y_root=y, widget=widget,
                          num=values[2] if kind != "motion" else "??")
            if kind == "motion":
                keys = [("Motion", None)] + ([("Motion", 1)] if values[2] else [])
            else:
                head = "Button" if kind == "down" else "Release"
                keys = [(head, local.num), (head, None)]
            sources = [widget.bindings]
            if widget.winfo_toplevel() is not widget:
                sources.append(widget.winfo_toplevel().bindings)
            sources.append(self.all_bindings)
            for bindings in sources:
                for key in keys:
                    for func in list(bindings.get(key, [])):
                        self._call(func, local)
            if isinstance(widget, Canvas) and not widget.__dict__.get("destroyed"):
                for key in keys:
                    widget._tag_event(key, local)
            if kind == "up":
                pressed, self.pressed = self.pressed, None
                self.dirty = True
                if pressed and pressed.rect.collidepoint((x, y)) and not getattr(pressed, "destroyed", False):
                    pressed._click(x - pressed.rect.x, y - pressed.rect.y)

    def destroy(self):
        super().destroy()
        self.running = False
        self.timers.clear()


class Toplevel(Widget, Wm):
    def __init__(self, master=None, cnf=None, **options):
        super().__init__(master, cnf, **options)
        self.wanted, self.minimum, self.on_close, self.caption = None, (0, 0), None, "tk"
        self.manager, self.info = "place", {"relx": 0.5, "rely": 0.5, "anchor": "center"}

    def _content(self):
        return (_pixels(self.options.get("width", 0)) or 200, _pixels(self.options.get("height", 0)) or 200)

    def withdraw(self):
        self.manager = None
        self._changed()

    def deiconify(self):
        self.manager = "place"
        self._changed()

    wm_withdraw = iconify = wm_iconify = withdraw
    wm_deiconify = deiconify

    def _natural(self):
        return self.wanted or super()._natural()

    def _draw(self, surface):
        surface.set_clip(None)
        surface.fill(_color(self.options.get("bg"), (217, 217, 217)), self.rect)
        pygame.draw.rect(surface, (60, 60, 60), self.rect.inflate(2, 2), 1)
        close = pygame.Rect(self.rect.right - 26, self.rect.top, 26, 22)
        surface.fill((200, 60, 60), close)
        label = fca_screen.font(18, True).render("x", True, (255, 255, 255))
        surface.blit(label, label.get_rect(center=close.center))

    def _paint(self, surface):
        super()._paint(surface)

    def _at(self, position):
        if pygame.Rect(self.rect.right - 26, self.rect.top, 26, 22).collidepoint(position):
            return _Closer(self)
        return super()._at(position)


class _Closer:
    bindings = {}
    master = None

    def __init__(self, window):
        self.window = window
        self.rect = pygame.Rect(window.rect.right - 26, window.rect.top, 26, 22)

    def winfo_toplevel(self):
        return self

    def _click(self, x, y):
        (self.window.on_close or self.window.destroy)()


def _ensure_root():
    if _root is None or _root.destroyed:
        Tk()
    return _root


class Variable:
    _default = ""

    def __init__(self, master=None, value=None, name=None):
        self._value = self._default if value is None else value
        self._traces = []

    def get(self):
        return self._value

    def set(self, value):
        self._value = value
        if _root:
            _root.dirty = True
        for func in list(self._traces):
            func("", "", "write")

    initialize = set

    def trace_add(self, mode, callback):
        self._traces.append(callback)
        return str(id(callback))

    def trace(self, mode, callback):
        return self.trace_add(mode, callback)

    trace_variable = trace


class StringVar(Variable):
    def get(self):
        return str(self._value)


class IntVar(Variable):
    _default = 0

    def get(self):
        return int(float(self._value))


class DoubleVar(Variable):
    _default = 0.0

    def get(self):
        return float(self._value)


class BooleanVar(Variable):
    _default = False

    def get(self):
        return bool(self._value)


_images = weakref.WeakValueDictionary()
_image_ids = itertools.count(1)


def _image(value):
    if not isinstance(value, str) or not value:
        return value
    try:
        return _images[value]
    except KeyError:
        raise TclError(f'image "{value}" does not exist') from None


class PhotoImage:
    def __init__(self, name=None, cnf=None, master=None, **options):
        _display()
        options = {**(cnf or {}), **options}
        if "surface" in options:
            self.surface = options["surface"]
        elif options.get("file"):
            self.surface = pygame.image.load(str(options["file"])).convert_alpha()
        elif options.get("data"):
            data = options["data"]
            if isinstance(data, str):
                data = base64.b64decode(data)
            elif not data.startswith((b"\x89PNG", b"GIF", b"P")):
                data = base64.b64decode(data)
            self.surface = pygame.image.load(io.BytesIO(data)).convert_alpha()
        else:
            self.surface = pygame.Surface((int(options.get("width", 1)), int(options.get("height", 1))), pygame.SRCALPHA)

        self.name = str(name) if name else f"pyimage{next(_image_ids)}"
        _images[self.name] = self

    def __str__(self):
        return self.name

    def width(self):
        return self.surface.get_width()

    def height(self):
        return self.surface.get_height()

    def zoom(self, x, y=""):
        y = x if y == "" else y
        return PhotoImage(surface=pygame.transform.scale(self.surface, (self.width() * x, self.height() * y)))

    def subsample(self, x, y=""):
        y = x if y == "" else y
        return PhotoImage(surface=pygame.transform.scale(self.surface, (max(1, self.width() // x), max(1, self.height() // y))))

    def copy(self):
        return PhotoImage(surface=self.surface.copy())

    def put(self, data, to=None):
        color = _color(data if isinstance(data, str) else data[0])
        if to and len(to) == 4:
            self.surface.fill(color, pygame.Rect(to[0], to[1], to[2] - to[0], to[3] - to[1]))
        elif to:
            self.surface.set_at((int(to[0]), int(to[1])), color)

    def blank(self):
        self.surface.fill((0, 0, 0, 0))


class BitmapImage(PhotoImage):
    pass


def mainloop(n=0):
    _ensure_root()._run()


def NoDefaultRoot():
    pass


def Tcl(*args, **options):
    return _ensure_root()


getint = int
getdouble = float
image_names = tuple

__all__ = [name for name in dir(_constants) if not name.startswith("_")] + [
    "TclError", "TkVersion", "TclVersion", "Event", "Variable", "StringVar", "IntVar", "DoubleVar", "BooleanVar", "Tk",
    "Toplevel", "Widget", "Misc", "Wm", "Frame", "LabelFrame", "PanedWindow", "Label", "Message", "Button",
    "Checkbutton", "Radiobutton", "Entry", "Spinbox", "Text", "Listbox", "Scale", "Scrollbar", "Menu", "Menubutton",
    "OptionMenu", "Canvas", "PhotoImage", "BitmapImage", "mainloop", "Tcl", "NoDefaultRoot"]
