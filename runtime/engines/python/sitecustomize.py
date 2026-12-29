import builtins
import sys

_import = builtins.__import__


def _hook(name, *args, **kwargs):
    module = _import(name, *args, **kwargs)
    display = sys.modules.get("pygame.display")
    if display is not None and "pygame" in sys.modules and hasattr(display, "set_mode"):
        builtins.__import__ = _import
        _scaled(display)
    return module


def _scaled(display):
    import pygame

    original = display.set_mode

    def set_mode(size=(0, 0), flags=0, *args, **kwargs):
        if "fca_screen" not in sys.modules and size and size[0] and size[1] and not flags & pygame.OPENGL:
            flags = (flags | pygame.SCALED) & ~pygame.RESIZABLE
        return original(size, flags, *args, **kwargs)

    display.set_mode = set_mode


builtins.__import__ = _hook
