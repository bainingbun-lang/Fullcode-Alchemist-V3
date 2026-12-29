import fca_screen
from pyglet import _state


class Label:
    def __init__(self, text="", font_name=None, font_size=12, bold=False, italic=False, color=(255, 255, 255, 255),
                 x=0, y=0, z=0, width=None, height=None, anchor_x="left", anchor_y="baseline", align="left",
                 multiline=False, dpi=None, batch=None, group=None):
        self.text, self.font_size, self.bold, self.italic, self.color = text, font_size or 12, bold, italic, color
        self.x, self.y, self.anchor_x, self.anchor_y = x, y, anchor_x, anchor_y
        self.batch, self.group, self.visible = batch, group, True
        if batch is not None:
            batch.items[self] = True

    def _font(self):
        return fca_screen.font(self.font_size * 4 / 3, self.bold, self.italic)

    content_width = property(lambda self: self._font().size(str(self.text))[0])
    content_height = property(lambda self: self._font().get_linesize())

    def draw(self):
        if not self.visible or _state.surface() is None:
            return
        font = self._font()
        picture = font.render(str(self.text).replace("\n", " "), True, tuple(self.color[:3]))
        x, y = _state.point(self.x, self.y)
        x -= {"center": picture.get_width() / 2, "right": picture.get_width()}.get(self.anchor_x, 0)
        y -= {"center": picture.get_height() / 2, "top": 0, "bottom": picture.get_height()}.get(self.anchor_y, font.get_ascent())
        _state.surface().blit(picture, (x, y))

    def delete(self):
        if self.batch is not None:
            self.batch.items.pop(self, None)


HTMLLabel = Label
