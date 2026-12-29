from pyglet import _state, gl


class Group:
    def __init__(self, order=0, parent=None):
        self.order, self.parent = order, parent


class OrderedGroup(Group):
    pass


class Batch:
    def __init__(self):
        self.items = {}

    def add(self, count, mode, group, *data):
        listed = VertexList(count, data, mode, self, group)
        return listed

    def add_indexed(self, count, mode, group, indices, *data):
        listed = VertexList(count, data, mode, self, group)
        listed.indices = list(indices)
        return listed

    def draw(self):
        for item in sorted(self.items, key=lambda item: getattr(item.group, "order", 0)):
            item.draw()


class VertexList:
    def __init__(self, count, data, mode=None, batch=None, group=None):
        self.count, self.mode, self.group, self.batch = count, mode, group, batch
        self.indices = None
        self.vertices, self.colors, self.step, self.depth = [], None, 2, 3
        for entry in data:
            name, values = entry if isinstance(entry, tuple) else (entry, None)
            kind = name.split("/")[0]
            if kind[0] == "v":
                self.step = int(kind[1])
                self.vertices = list(values) if values is not None else [0] * (count * self.step)
            elif kind[0] == "c":
                self.depth = int(kind[1])
                scale = 255 if kind[2] in "fd" else 1
                self.colors = [v * scale for v in values] if values is not None else [255] * (count * self.depth)
        if batch is not None:
            batch.items[self] = True

    def draw(self, mode=None):
        mode = self.mode if mode is None else mode
        points = [_state.point(self.vertices[i], self.vertices[i + 1]) for i in range(0, len(self.vertices), self.step)]
        if self.colors is None:
            colors = [gl._color] * len(points)
        else:
            colors = [_state.rgba(self.colors[i:i + self.depth]) for i in range(0, len(self.colors), self.depth)]
        if self.indices is not None:
            points, colors = [points[i] for i in self.indices], [colors[i] for i in self.indices]
        gl.emit(mode, points, colors)

    def delete(self):
        if self.batch is not None:
            self.batch.items.pop(self, None)


def vertex_list(count, *data):
    return VertexList(count, data)


def vertex_list_indexed(count, indices, *data):
    listed = VertexList(count, data)
    listed.indices = list(indices)
    return listed


def draw(size, mode, *data):
    VertexList(size, data).draw(mode)


def draw_indexed(size, mode, indices, *data):
    vertex_list_indexed(size, indices, *data).draw(mode)
