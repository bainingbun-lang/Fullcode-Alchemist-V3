import math

from pyglet import _state


class ShapeBase:
    def __init__(self, x, y, color=(255, 255, 255), batch=None, group=None):
        self.x, self.y = x, y
        self.color, self.opacity, self.visible = tuple(color), 255, True
        if len(self.color) > 3:
            self.opacity = self.color[3]
        self.anchor_x = self.anchor_y = 0
        self.rotation = 0
        self.batch, self.group = batch, group
        if batch is not None:
            batch.items[self] = True

    position = property(lambda self: (self.x, self.y), lambda self, value: setattr(self, "x", value[0]) or setattr(self, "y", value[1]))

    def _points(self):
        return []

    def _paint(self, color, points, width=0):
        cx, cy, turn = self.x, self.y, -math.radians(self.rotation)
        if turn:
            points = [(cx + (x - cx) * math.cos(turn) - (y - cy) * math.sin(turn),
                       cy + (x - cx) * math.sin(turn) + (y - cy) * math.cos(turn)) for x, y in points]
        _state.paint(color, [_state.point(x, y) for x, y in points], width)

    def draw(self):
        if self.visible:
            self._paint(_state.rgba(self.color, self.opacity), self._points())

    def delete(self):
        if self.batch is not None:
            self.batch.items.pop(self, None)
        self.visible = False


class Rectangle(ShapeBase):
    def __init__(self, x, y, width, height, color=(255, 255, 255), batch=None, group=None):
        super().__init__(x, y, color, batch, group)
        self.width, self.height = width, height

    def _points(self):
        x, y = self.x - self.anchor_x, self.y - self.anchor_y
        return [(x, y), (x + self.width - 1, y), (x + self.width - 1, y + self.height - 1), (x, y + self.height - 1)]


class BorderedRectangle(Rectangle):
    def __init__(self, x, y, width, height, border=1, color=(255, 255, 255), border_color=(100, 100, 100), batch=None, group=None):
        super().__init__(x, y, width, height, color, batch, group)
        self.border, self.border_color = border, border_color

    def draw(self):
        super().draw()
        if self.visible:
            self._paint(_state.rgba(self.border_color), self._points(), self.border)


class Circle(ShapeBase):
    def __init__(self, x, y, radius, segments=None, color=(255, 255, 255), batch=None, group=None):
        super().__init__(x, y, color, batch, group)
        self.radius, self.segments = radius, segments

    def _points(self):
        count = self.segments or max(14, int(self.radius / 1.25))
        x, y = self.x - self.anchor_x, self.y - self.anchor_y
        return [(x + self.radius * math.cos(2 * math.pi * i / count), y + self.radius * math.sin(2 * math.pi * i / count))
                for i in range(count)]


class Ellipse(ShapeBase):
    def __init__(self, x, y, a, b, color=(255, 255, 255), batch=None, group=None):
        super().__init__(x, y, color, batch, group)
        self.a, self.b = a, b

    def _points(self):
        return [(self.x + self.a * math.cos(i / 20 * math.pi), self.y + self.b * math.sin(i / 20 * math.pi)) for i in range(40)]


class Triangle(ShapeBase):
    def __init__(self, x, y, x2, y2, x3, y3, color=(255, 255, 255), batch=None, group=None):
        super().__init__(x, y, color, batch, group)
        self.x2, self.y2, self.x3, self.y3 = x2, y2, x3, y3

    def _points(self):
        return [(self.x, self.y), (self.x2, self.y2), (self.x3, self.y3)]


class Line(ShapeBase):
    def __init__(self, x, y, x2, y2, width=1, color=(255, 255, 255), batch=None, group=None):
        super().__init__(x, y, color, batch, group)
        self.x2, self.y2, self.width = x2, y2, width

    def draw(self):
        if self.visible:
            self._paint(_state.rgba(self.color, self.opacity), [(self.x, self.y), (self.x2, self.y2)], self.width)
