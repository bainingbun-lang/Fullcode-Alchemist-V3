import pygame


class Source:
    def __init__(self, filename):
        try:
            pygame.mixer.init()
            self.sound = pygame.mixer.Sound(filename)
        except pygame.error:
            self.sound = None

    def play(self):
        player = Player()
        player.queue(self)
        player.play()
        return player


class Player:
    def __init__(self):
        self.sources, self.channel, self.loop, self.volume = [], None, False, 1.0

    def queue(self, source):
        self.sources.append(source)

    def play(self):
        if self.sources and self.sources[0].sound:
            self.sources[0].sound.set_volume(self.volume)
            self.channel = self.sources[0].sound.play(-1 if self.loop else 0)

    def pause(self):
        if self.channel:
            self.channel.stop()

    delete = next_source = pause


def load(filename, file=None, streaming=True, decoder=None):
    return Source(file or filename)
