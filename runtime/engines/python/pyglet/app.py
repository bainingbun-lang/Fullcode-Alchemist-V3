import time

from pyglet import _state, clock

_running = False


def run(interval=1 / 60):
    global _running
    _running = True
    while _running and _state.windows:
        started = time.monotonic()
        for window in list(_state.windows):
            window.dispatch_events()
        clock.tick()
        for window in list(_state.windows):
            window.redraw()
        time.sleep(max(0.001, 1 / 60 - (time.monotonic() - started)))
    _running = False


def exit():
    global _running
    _running = False


class EventLoop:
    def run(self, interval=1 / 60):
        run(interval)

    def exit(self):
        exit()


event_loop = EventLoop()
