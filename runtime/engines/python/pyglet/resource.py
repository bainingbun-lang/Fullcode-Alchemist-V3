import os

from pyglet import image as _image, media as _media

path = ["."]


def reindex():
    pass


def _find(name):
    for folder in path:
        candidate = os.path.join(folder, name)
        if os.path.exists(candidate):
            return candidate
    return name


def image(name, *args, **options):
    return _image.load(_find(name))


def media(name, streaming=True):
    return _media.load(_find(name), streaming=streaming)


def file(name, mode="rb"):
    return open(_find(name), mode)


def add_font(name):
    pass
