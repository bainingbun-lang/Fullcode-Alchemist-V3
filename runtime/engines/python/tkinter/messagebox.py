import time

import pygame

import fca_screen
import tkinter


class _Dialog:
    def __init__(self, title, message, choices):
        self.title, self.message, self.choices = str(title or ""), str(message or ""), choices
        self.result = None
        self.done = False
        self.buttons = []

    def draw(self, surface):
        area = surface.get_rect()
        size = max(11, min(22, area.width // 28))
        font = fca_screen.font(size)
        width = max(160, int(area.width * 0.8))
        body = tkinter._text_surface(self.message, font, (0, 0, 0), width - 24, "left")
        head = tkinter._text_surface(self.title, fca_screen.font(size, True), (0, 0, 0))
        height = min(area.height, body.get_height() + head.get_height() + size * 3 + 30)
        box = pygame.Rect(0, 0, width, height)
        box.center = area.center
        surface.fill((238, 238, 238), box)
        pygame.draw.rect(surface, (50, 50, 50), box, 2)
        surface.blit(head, (box.x + 12, box.y + 8))
        surface.blit(body, (box.x + 12, box.y + head.get_height() + 16),
                     pygame.Rect(0, 0, width - 24, height - head.get_height() - size * 3 - 24))
        each = (width - 24) // len(self.choices)
        self.buttons = []
        for index, (label, value) in enumerate(self.choices):
            rect = pygame.Rect(box.x + 12 + index * each + 4, box.bottom - size * 2 - 14, each - 8, size * 2 + 6)
            surface.fill((200, 200, 200), rect)
            pygame.draw.rect(surface, (90, 90, 90), rect, 1)
            text = font.render(label, True, (0, 0, 0))
            surface.blit(text, text.get_rect(center=rect.center))
            self.buttons.append((rect, value))

    def click(self, position):
        for rect, value in self.buttons:
            if rect.collidepoint(position):
                self.result, self.done = value, True


def _ask(title, message, *choices):
    root = tkinter._ensure_root()
    previous, root.dialog, root.dirty = root.dialog, _Dialog(title, message, choices), True
    dialog, root.pressed = root.dialog, None
    while not dialog.done and not root.destroyed:
        root._step()
        time.sleep(0.01)
    root.dialog, root.dirty = previous, True
    return dialog.result


def showinfo(title=None, message=None, **options):
    _ask(title, message, ("OK", "ok"))
    return "ok"


showwarning = showerror = showinfo


def askyesno(title=None, message=None, **options):
    return bool(_ask(title, message, ("Yes", True), ("No", False)))


def askquestion(title=None, message=None, **options):
    return "yes" if askyesno(title, message) else "no"


def askokcancel(title=None, message=None, **options):
    return bool(_ask(title, message, ("OK", True), ("Cancel", False)))


def askretrycancel(title=None, message=None, **options):
    return bool(_ask(title, message, ("Retry", True), ("Cancel", False)))


def askyesnocancel(title=None, message=None, **options):
    return _ask(title, message, ("Yes", True), ("No", False), ("Cancel", None))
