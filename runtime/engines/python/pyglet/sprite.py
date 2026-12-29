import pygame

from pyglet import _state


class Sprite:
    def __init__(self, img, x=0, y=0, z=0, blend_src=None, blend_dest=None, batch=None, group=None, **options):
        self.image, self.x, self.y = img, x, y
        self.scale = self.scale_x = self.scale_y = 1.0
        self.rotation, self.opacity, self.visible = 0, 255, True
        self.batch, self.group = batch, group
        if batch is not None:
            batch.items[self] = True

    width = property(lambda self: int(self.image.width * self.scale * self.scale_x))
    height = property(lambda self: int(self.image.height * self.scale * self.scale_y))
    position = property(lambda self: (self.x, self.y), lambda self, value: self.update(value[0], value[1]))

    def update(self, x=None, y=None, z=None, rotation=None, scale=None, scale_x=None, scale_y=None):
        for name, value in (("x", x), ("y", y), ("rotation", rotation), ("scale", scale), ("scale_x", scale_x), ("scale_y", scale_y)):
            if value is not None:
                setattr(self, name, value)

    def draw(self):
        if not self.visible or _state.surface() is None:
            return
        factor = self.scale * self.scale_x
        picture = pygame.transform.smoothscale(self.image.surface, (max(1, self.width), max(1, self.height)))
        x, y = _state.point(self.x, self.y)
        center = pygame.math.Vector2(self.width / 2 - self.image.anchor_x * factor,
                                     -(self.height / 2 - self.image.anchor_y * self.scale * self.scale_y))
        if self.rotation:
            picture = pygame.transform.rotate(picture, -self.rotation)
            center = center.rotate(self.rotation)
        picture.set_alpha(int(self.opacity))
        _state.surface().blit(picture, picture.get_rect(center=(x + center.x, y + center.y)))

    def delete(self):
        if self.batch is not None:
            self.batch.items.pop(self, None)
        self.visible = False
