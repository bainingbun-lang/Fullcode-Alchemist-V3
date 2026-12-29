import pygame

from pyglet import _state


class AbstractImage:
    def __init__(self, surface):
        self.surface = surface
        self.anchor_x = self.anchor_y = 0

    width = property(lambda self: self.surface.get_width())
    height = property(lambda self: self.surface.get_height())

    def blit(self, x, y, z=0, width=None, height=None):
        picture = pygame.transform.smoothscale(self.surface, (int(width), int(height))) if width and height else self.surface
        left, bottom = _state.point(x - self.anchor_x, y - self.anchor_y)
        _state.surface().blit(picture, (left, bottom - picture.get_height()))

    def get_region(self, x, y, width, height):
        return AbstractImage(self.surface.subsurface(pygame.Rect(x, self.height - y - height, width, height)))

    def get_texture(self):
        return self


def load(filename, file=None, decoder=None):
    return AbstractImage(pygame.image.load(file or filename))


def ImageGrid(image, rows, columns):
    width, height = image.width // columns, image.height // rows
    return [image.get_region(c * width, r * height, width, height) for r in range(rows) for c in range(columns)]
