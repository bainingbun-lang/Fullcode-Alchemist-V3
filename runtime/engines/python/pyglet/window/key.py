BACKSPACE, TAB, RETURN, ESCAPE, SPACE = 65288, 65289, 65293, 65307, 32
ENTER = RETURN
HOME, LEFT, UP, RIGHT, DOWN, PAGEUP, PAGEDOWN, END = 65360, 65361, 65362, 65363, 65364, 65365, 65366, 65367
INSERT, DELETE = 65379, 65535
LSHIFT, RSHIFT, LCTRL, RCTRL, LALT, RALT = 65505, 65506, 65507, 65508, 65513, 65514
MOD_SHIFT, MOD_CTRL, MOD_ALT = 1, 2, 4
MINUS, PLUS, EQUAL, PERIOD, COMMA, SLASH = 45, 43, 61, 46, 44, 47
globals().update({chr(code).upper(): code for code in range(97, 123)})
globals().update({f"_{n}": 48 + n for n in range(10)})
globals().update({f"NUM_{n}": 65456 + n for n in range(10)})
globals().update({f"F{n}": 65469 + n for n in range(1, 13)})

_PYGAME = {"left": LEFT, "right": RIGHT, "up": UP, "down": DOWN, "space": SPACE, "return": RETURN, "escape": ESCAPE,
           "backspace": BACKSPACE, "tab": TAB, "left shift": LSHIFT, "right shift": RSHIFT, "left ctrl": LCTRL,
           "right ctrl": RCTRL, "delete": DELETE, "home": HOME, "end": END}


def from_name(name):
    if name in _PYGAME:
        return _PYGAME[name]
    return ord(name) if len(name) == 1 else 0


def symbol_string(symbol):
    return next((name for name, value in globals().items() if value == symbol and name.isupper()), str(symbol))


class KeyStateHandler(dict):
    def on_key_press(self, symbol, modifiers):
        self[symbol] = True

    def on_key_release(self, symbol, modifiers):
        self[symbol] = False

    def __getitem__(self, symbol):
        return self.get(symbol, False)
