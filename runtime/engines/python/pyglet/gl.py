import pygame

from pyglet import _state

GL_POINTS, GL_LINES, GL_LINE_LOOP, GL_LINE_STRIP, GL_TRIANGLES, GL_TRIANGLE_STRIP, GL_TRIANGLE_FAN, GL_QUADS, GL_QUAD_STRIP, GL_POLYGON = range(10)
GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, GL_BLEND, GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA = 0x4000, 0x100, 0x0BE2, 0x0302, 0x0303
GL_DEPTH_TEST, GL_LINE_SMOOTH, GL_TEXTURE_2D, GL_NEAREST, GL_LINEAR = 0x0B71, 0x0B20, 0x0DE1, 0x2600, 0x2601
GL_TEXTURE_MAG_FILTER, GL_TEXTURE_MIN_FILTER = 0x2800, 0x2801

_clear = (0, 0, 0)
_color = (255, 255, 255, 255)
_width = 1
_mode = None
_vertices = []


def emit(mode, points, colors):
    groups = {GL_LINES: 2, GL_TRIANGLES: 3, GL_QUADS: 4}
    if mode in groups:
        size = groups[mode]
        for start in range(0, len(points) - size + 1, size):
            _state.paint(colors[start], points[start:start + size], _width if mode == GL_LINES else 0, False)
    elif mode == GL_POINTS:
        for place, color in zip(points, colors):
            _state.surface().fill(color, pygame.Rect(place[0], place[1], max(1, _width), max(1, _width)))
    elif mode in (GL_LINE_STRIP, GL_LINE_LOOP):
        _state.paint(colors[0], points, _width, mode == GL_LINE_LOOP)
    elif mode in (GL_TRIANGLE_STRIP, GL_QUAD_STRIP):
        for start in range(len(points) - 2):
            _state.paint(colors[start], points[start:start + 3])
    else:
        _state.paint(colors[0], points)


def glClearColor(red, green, blue, alpha):
    global _clear
    _clear = (int(red * 255), int(green * 255), int(blue * 255))


def glClear(mask):
    if _state.surface() is not None:
        _state.surface().fill(_clear)


def glColor4f(red, green, blue, alpha=1.0):
    global _color
    _color = tuple(int(max(0, min(1, v)) * 255) for v in (red, green, blue, alpha))


def glColor3f(red, green, blue):
    glColor4f(red, green, blue)


def glColor4ub(red, green, blue, alpha=255):
    global _color
    _color = (red, green, blue, alpha)


glColor3ub = glColor4ub


def glLineWidth(width):
    global _width
    _width = int(width)


glPointSize = glLineWidth


def glBegin(mode):
    global _mode
    _mode = mode
    _vertices.clear()


def glVertex2f(x, y, z=0):
    _vertices.append((_state.point(x, y), _color))


glVertex2i = glVertex3f = glVertex2f


def glEnd():
    emit(_mode, [v[0] for v in _vertices], [v[1] for v in _vertices])


def glEnable(*args):
    pass


glDisable = glBlendFunc = glHint = glViewport = glMatrixMode = glLoadIdentity = glFlush = glTexParameteri = glEnable
glPushMatrix = glPopMatrix = glOrtho = glShadeModel = glEnable
