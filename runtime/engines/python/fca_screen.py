import os
import re
import time

import pygame

_ARROWS = {"left": (0, 1), "up": (1, 0), "down": (1, 1), "right": (2, 1)}
_LABELS = {"left": "<", "right": ">", "up": "^", "down": "v", "space": "SPC", "return": "OK", "escape": "ESC"}


def font(size, bold=False, italic=False):
    size = max(6, int(size))
    cached = _fonts.get((size, bold, italic))
    if cached:
        return cached
    path = "/system/fonts/Roboto-Regular.ttf"
    if not os.path.exists(path):
        path = None
    result = pygame.font.Font(path, size)
    result.set_bold(bold)
    result.set_italic(italic)
    _fonts[(size, bold, italic)] = result
    return result


_fonts = {}

_NAMES = {"up": "up", "down": "down", "left": "left", "right": "right", "space": "space", " ": "space",
          "return": "return", "escape": "escape"}
_COMPARED = re.compile(r"""\b(?:keysym|char)(?:\.lower\(\))?\s*(?:==|in)\s*([(\[{][^)\]}]*[)\]}]|'[^']*'|"[^"]*")""")


def compared_keys(folder="."):
    """Keys a program compares the pressed key against, for a phone without a keyboard."""
    found = []
    for base, _, files in os.walk(folder):
        for name in sorted(files):
            if name.endswith(".py"):
                with open(os.path.join(base, name), errors="ignore") as source:
                    for match in _COMPARED.finditer(source.read()):
                        for quoted in re.findall(r"""['"]([^'"]*)['"]""", match[1]):
                            key = _NAMES.get(quoted.lower(), quoted.lower() if len(quoted) == 1 else None)
                            if key and key not in found:
                                found.append(key)
    return [key for key in found if key in _ARROWS] + [key for key in found if key not in _ARROWS]


class Screen:
    def __init__(self):
        pygame.display.init()
        pygame.font.init()
        self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        pygame.key.stop_text_input()
        self.typing = None
        self.keys = []
        self.held = None
        self.pointer = False
        self.scale, self.origin = 1.0, (0, 0)
        self.size = self.window.get_size()
        self.last = 0.0

    def fit(self, size):
        self.size = (max(1, int(size[0])), max(1, int(size[1])))
        width, height = self.window.get_size()
        self.scale = min(width / self.size[0], height / self.size[1])
        self.origin = (int((width - self.size[0] * self.scale) / 2), int((height - self.size[1] * self.scale) / 2))

    def type_at(self, bottom):
        """Shows the keyboard with the line being edited above it, or hides it when bottom is None."""
        if (bottom is None) != (self.typing is None):
            (pygame.key.stop_text_input if bottom is None else pygame.key.start_text_input)()
        self.typing = bottom
        self.fit(self.size)
        if bottom is not None:
            limit = self.window.get_height() * 0.4
            over = self.origin[1] + bottom * self.scale - limit
            if over > 0:
                self.origin = (self.origin[0], int(self.origin[1] - over))

    def set_keys(self, keys):
        self.keys = list(dict.fromkeys(keys))[:10]

    def buttons(self):
        width, height = self.window.get_size()
        unit = height // 8
        result = []
        others = [key for key in self.keys if key not in _ARROWS]
        for key in self.keys:
            if key in _ARROWS:
                column, row = _ARROWS[key]
                result.append((key, pygame.Rect(10 + column * unit, height - (2 - row) * unit - 10, unit - 6, unit - 6)))
        for index, key in enumerate(others):
            column, row = index % 2, index // 2
            result.append((key, pygame.Rect(width - (column + 1) * unit - 10, height - (row + 1) * unit - 10,
                                            unit - 6, unit - 6)))
        return result

    def present(self, surface, force=False):
        now = time.monotonic()
        if not force and now - self.last < 1 / 60:
            return False
        self.last = now
        self.window.fill((0, 0, 0))
        target = (int(self.size[0] * self.scale), int(self.size[1] * self.scale))
        self.window.blit(pygame.transform.smoothscale(surface, target), self.origin)
        for key, rect in self.buttons():
            layer = pygame.Surface(rect.size, pygame.SRCALPHA)
            pygame.draw.rect(layer, (90, 90, 90, 170 if self.held == key else 90), layer.get_rect(), border_radius=14)
            label = font(rect.height // 3, True).render(_LABELS.get(key, key.upper()), True, (255, 255, 255))
            layer.blit(label, label.get_rect(center=layer.get_rect().center))
            self.window.blit(layer, rect)
        pygame.display.flip()
        return True

    def logical(self, position):
        return (int((position[0] - self.origin[0]) / self.scale), int((position[1] - self.origin[1]) / self.scale))

    def events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                yield ("quit",)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button <= 3:
                key = next((key for key, rect in self.buttons() if rect.collidepoint(event.pos)), None)
                if key:
                    self.held = key
                    yield ("keydown", key, _character(key))
                else:
                    self.pointer = True
                    yield ("down", *self.logical(event.pos), event.button)
            elif event.type == pygame.MOUSEBUTTONUP and event.button <= 3:
                if self.held:
                    key, self.held = self.held, None
                    yield ("keyup", key, _character(key))
                elif self.pointer:
                    self.pointer = False
                    yield ("up", *self.logical(event.pos), event.button)
            elif event.type == pygame.MOUSEMOTION and not self.held:
                yield ("motion", *self.logical(event.pos), self.pointer)
            elif event.type in (pygame.KEYDOWN, pygame.KEYUP):
                if event.key == pygame.K_AC_BACK:
                    if event.type == pygame.KEYDOWN:
                        yield ("quit",)
                    continue
                name = pygame.key.name(event.key)
                kind = "keydown" if event.type == pygame.KEYDOWN else "keyup"
                yield (kind, name, getattr(event, "unicode", "") or _character(name))
            elif event.type == pygame.TEXTINPUT:
                yield ("text", event.text)


def _character(name):
    if len(name) == 1:
        return name
    return {"space": " ", "return": "\r", "escape": "\x1b", "tab": "\t", "backspace": "\b"}.get(name, "")
