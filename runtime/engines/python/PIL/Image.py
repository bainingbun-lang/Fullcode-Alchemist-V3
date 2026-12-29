import pygame

NEAREST = NONE = 0
ANTIALIAS = LANCZOS = 1
BILINEAR = 2
BICUBIC = 3
FLIP_LEFT_RIGHT, FLIP_TOP_BOTTOM, ROTATE_90, ROTATE_180, ROTATE_270 = range(5)


class Resampling:
    NEAREST, LANCZOS, BILINEAR, BICUBIC = 0, 1, 2, 3


class Transpose:
    FLIP_LEFT_RIGHT, FLIP_TOP_BOTTOM, ROTATE_90, ROTATE_180, ROTATE_270 = range(5)


class Image:
    def __init__(self, surface, mode="RGBA"):
        self.surface, self.mode = surface, mode

    size = property(lambda self: self.surface.get_size())
    width = property(lambda self: self.surface.get_width())
    height = property(lambda self: self.surface.get_height())

    def resize(self, size, resample=None, box=None, reducing_gap=None):
        source = self.surface.subsurface(pygame.Rect(box[0], box[1], box[2] - box[0], box[3] - box[1])) if box else self.surface
        scale = pygame.transform.scale if resample == NEAREST else pygame.transform.smoothscale
        return Image(scale(source, (int(size[0]), int(size[1]))), self.mode)

    def thumbnail(self, size, resample=None, reducing_gap=None):
        ratio = min(1.0, size[0] / self.width, size[1] / self.height)
        self.surface = pygame.transform.smoothscale(self.surface, (max(1, int(self.width * ratio)), max(1, int(self.height * ratio))))

    def rotate(self, angle, resample=0, expand=0, center=None, translate=None, fillcolor=None):
        turned = pygame.transform.rotate(self.surface, angle)
        if expand:
            return Image(turned, self.mode)
        result = pygame.Surface(self.size, pygame.SRCALPHA)
        result.blit(turned, turned.get_rect(center=result.get_rect().center))
        return Image(result, self.mode)

    def transpose(self, method):
        if method in (0, 1):
            return Image(pygame.transform.flip(self.surface, method == 0, method == 1), self.mode)
        return Image(pygame.transform.rotate(self.surface, {2: 90, 3: 180, 4: 270}[method]), self.mode)

    def crop(self, box=None):
        if not box:
            return self.copy()
        result = pygame.Surface((box[2] - box[0], box[3] - box[1]), pygame.SRCALPHA)
        result.blit(self.surface, (-box[0], -box[1]))
        return Image(result, self.mode)

    def copy(self):
        return Image(self.surface.copy(), self.mode)

    def convert(self, mode=None, *args, **options):
        return Image(self.surface.copy(), mode or self.mode)

    def paste(self, image, box=None, mask=None):
        where = (0, 0) if box is None else box[:2]
        if isinstance(image, Image):
            self.surface.blit(image.surface, where)
        else:
            self.surface.fill(image)

    def getpixel(self, position):
        value = tuple(self.surface.get_at(position))
        return value if self.mode == "RGBA" else value[:3]

    def save(self, target, format=None, **options):
        pygame.image.save(self.surface, target)

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


def open(path, mode="r", formats=None):
    if not pygame.display.get_surface():
        import fca_screen
        fca_screen.Screen()
    return Image(pygame.image.load(path if hasattr(path, "read") else str(path)).convert_alpha())


def new(mode, size, color=0):
    surface = pygame.Surface(size, pygame.SRCALPHA)
    if color is not None:
        surface.fill(color if not isinstance(color, int) else (color, color, color))
    return Image(surface, mode)
