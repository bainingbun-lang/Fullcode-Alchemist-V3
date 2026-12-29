import builtins
import random
import sys

_randrange = random.Random.randrange


def _whole(value):
    return int(value) if isinstance(value, float) and value.is_integer() else value


def _old_randrange(self, start, stop=None, step=1):
    """Programs written before Python 3.12 pass whole floats such as width / 2."""
    return _randrange(self, _whole(start), _whole(stop), _whole(step))


def _old_randint(self, a, b):
    return self.randrange(a, _whole(b) + 1)


random.Random.randrange = _old_randrange
random.Random.randint = _old_randint
random.randrange = random._inst.randrange
random.randint = random._inst.randint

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
