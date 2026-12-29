import os
import re

import pygame

import fca_screen
from pyglet import _state
from pyglet.window import key, mouse

_screen = None


def _used_keys():
    found = []
    for base, _, files in os.walk("."):
        for name in sorted(files):
            if name.endswith(".py"):
                with open(os.path.join(base, name), errors="ignore") as source:
                    for match in re.finditer(r"\bkey\.(LEFT|RIGHT|UP|DOWN|SPACE|RETURN|ENTER|[A-Z])\b", source.read()):
                        word = {"ENTER": "return"}.get(match[1], match[1].lower())
                        if word not in found:
                            found.append(word)
    return found


class Display:
    def get_default_screen(self):
        return self

    get_screens = get_default_screen
    width = property(lambda self: _screen.window.get_width() if _screen else 1280)
    height = property(lambda self: _screen.window.get_height() if _screen else 720)


def get_platform():
    return Display()


class Window:
    def __init__(self, width=None, height=None, caption=None, resizable=False, style=None, fullscreen=False,
                 visible=True, vsync=True, display=None, screen=None, config=None, context=None, mode=None, **options):
        global _screen
        if _screen is None:
            _screen = fca_screen.Screen()
        real = _screen.window.get_size()
        if fullscreen:
            width, height = real
        self.width, self.height = int(width or 640), int(height or 480)
        self.surface = pygame.Surface((self.width, self.height))
        self.caption, self.has_exit = caption, False
        self._handlers = []
        self._last = None
        _screen.fit((self.width, self.height))
        _screen.set_keys(_used_keys())
        _state.windows.append(self)

    def event(self, *args):
        def register(func, name=None):
            setattr(self, name or func.__name__, func)
            return func

        if args and callable(args[0]):
            return register(args[0])
        if args:
            return lambda func: register(func, args[0])
        return register

    def push_handlers(self, *objects, **named):
        for item in objects:
            if callable(item) and hasattr(item, "__name__"):
                self._handlers.append({item.__name__: item})
            else:
                self._handlers.append(item)
        if named:
            self._handlers.append(named)

    def pop_handlers(self):
        if self._handlers:
            self._handlers.pop()

    def remove_handlers(self, *objects, **named):
        self._handlers = [item for item in self._handlers if item not in objects]

    def dispatch_event(self, name, *args):
        for item in reversed(self._handlers):
            handler = item.get(name) if type(item) is dict else getattr(item, name, None)
            if handler and handler(*args):
                return True
        handler = getattr(self, name, None)
        return handler(*args) if handler else None

    def dispatch_events(self):
        for name, *values in _screen.events():
            if name == "quit":
                self.dispatch_event("on_close")
            elif name in ("keydown", "keyup"):
                symbol = key.from_name(values[0])
                self.dispatch_event("on_key_press" if name == "keydown" else "on_key_release", symbol, 0)
                if name == "keydown" and values[1] and values[1].isprintable():
                    self.dispatch_event("on_text", values[1])
            elif name in ("down", "up", "motion"):
                x, y = values[0], self.height - values[1]
                last, self._last = self._last or (x, y), (x, y)
                if name == "motion":
                    if values[2]:
                        self.dispatch_event("on_mouse_drag", x, y, x - last[0], y - last[1], mouse.LEFT, 0)
                    else:
                        self.dispatch_event("on_mouse_motion", x, y, x - last[0], y - last[1])
                else:
                    self.dispatch_event("on_mouse_press" if name == "down" else "on_mouse_release", x, y, mouse.LEFT, 0)

    def on_key_press(self, symbol, modifiers):
        if symbol == key.ESCAPE:
            self.dispatch_event("on_close")

    def on_close(self):
        self.close()

    def redraw(self):
        self.dispatch_event("on_draw")
        _screen.fit((self.width, self.height))
        _screen.present(self.surface, force=True)

    flip = lambda self: _screen.present(self.surface, force=True)

    def clear(self):
        from pyglet import gl
        self.surface.fill(gl._clear)

    def close(self):
        self.has_exit = True
        if self in _state.windows:
            _state.windows.remove(self)

    def switch_to(self):
        pass

    def set_caption(self, caption):
        self.caption = caption

    def set_size(self, width, height):
        self.width, self.height = width, height
        self.surface = pygame.Surface((width, height))

    def get_size(self):
        return (self.width, self.height)

    def set_location(self, x, y):
        pass

    set_mouse_visible = set_exclusive_mouse = set_visible = set_vsync = activate = set_fullscreen = set_location
    set_exclusive_keyboard = set_minimum_size = set_maximum_size = set_icon = maximize = set_location

    def set_icon(self, *images):
        pass
