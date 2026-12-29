import time

_scheduled = []
_last = time.monotonic()


class _Entry:
    def __init__(self, func, interval, repeat, args, kwargs):
        self.func, self.interval, self.repeat, self.args, self.kwargs = func, interval, repeat, args, kwargs
        self.last = time.monotonic()


def schedule(func, *args, **kwargs):
    _scheduled.append(_Entry(func, 0, True, args, kwargs))


def schedule_interval(func, interval, *args, **kwargs):
    _scheduled.append(_Entry(func, interval, True, args, kwargs))


schedule_interval_soft = schedule_interval


def schedule_once(func, delay, *args, **kwargs):
    _scheduled.append(_Entry(func, delay, False, args, kwargs))


def unschedule(func):
    _scheduled[:] = [entry for entry in _scheduled if entry.func != func]


def tick(poll=False):
    global _last
    now = time.monotonic()
    elapsed, _last = now - _last, now
    for entry in list(_scheduled):
        if entry not in _scheduled:
            continue
        passed = now - entry.last
        if passed + 0.002 >= entry.interval:
            entry.last = now
            if not entry.repeat:
                _scheduled.remove(entry)
            entry.func(passed, *entry.args, **entry.kwargs)
    return elapsed


def get_fps():
    return 60.0


get_frequency = get_fps


def set_fps_limit(limit):
    pass


class ClockDisplay:
    def __init__(self, **options):
        pass

    def draw(self):
        pass


FPSDisplay = ClockDisplay
