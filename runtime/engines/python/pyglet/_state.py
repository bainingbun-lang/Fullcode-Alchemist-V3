import pygame

windows = []


def surface():
    return windows[-1].surface if windows else None


def point(x, y):
    return (x, surface().get_height() - y)


def rgba(values, opacity=None):
    values = [int(v) for v in values]
    alpha = values[3] if len(values) > 3 else 255
    if opacity is not None:
        alpha = int(opacity)
    return (values[0], values[1], values[2], alpha)


def paint(color, points, width=0, closed=True):
    """Draws a filled polygon, or a polyline when width is given, honouring transparency."""
    target = surface()
    if target is None or len(points) < 2:
        return
    layer = target if color[3] >= 255 else pygame.Surface(target.get_size(), pygame.SRCALPHA)
    if width:
        pygame.draw.lines(layer, color, closed, points, max(1, int(width)))
    elif len(points) > 2:
        pygame.draw.polygon(layer, color, points)
    if layer is not target:
        target.blit(layer, (0, 0))
