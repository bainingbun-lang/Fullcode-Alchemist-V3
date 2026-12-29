import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fca.engine.model import build_model


class PortMakeTests(unittest.TestCase):
    def model(self, makefile, files, program=None):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in files:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            (root / "Makefile").write_text(makefile)
            with patch("subprocess.Popen", side_effect=AssertionError("executed project command")):
                return build_model(root, root / "work", program=program)

    def test_direct_cpp(self):
        model = self.model(
            "SRC := $(wildcard src/*.cpp)\n"
            "FLAGS = -I include -D GAME=1\n"
            "LIBS = $(shell pkg-config --libs sdl2 SDL2_image) -lm\n"
            "game: $(SRC)\n\t$(CXX) $(FLAGS) $^ -o $@ $(LIBS)\n",
            ["src/a.cpp", "src/b.cpp", "include/game.h", "test.cpp"])
        self.assertEqual(model.sources, ("src/a.cpp", "src/b.cpp"))
        self.assertEqual(model.defines, ("GAME=1",))
        self.assertEqual(model.include_dirs, ("include",))
        self.assertEqual(model.libraries, ("sdl2", "sdl2_image"))

    def test_recipe_only(self):
        model = self.model(
            "all:\n\tgcc src/*.c -o arcade `sdl2-config --libs` -lSDL2_mixer $(shell touch bad)\n",
            ["src/game.c", "src/sound.c", "other.c"])
        self.assertEqual(model.name, "arcade")
        self.assertEqual(model.sources, ("src/game.c", "src/sound.c"))
        self.assertEqual(model.libraries, ("sdl2", "sdl2_mixer"))

    def test_target_specific_link(self):
        text = ("GAME_LIBS = -lSDL2 -lSDL2_ttf\n"
                "game: main.o\n\tcc $^ -o $@ $(GAME_LIBS)\n"
                "tool: tool.c\n\tcc $< -o $@\n")
        self.assertEqual(self.model(text, ["main.c", "tool.c"], "tool").libraries, ())
        self.assertEqual(self.model(text, ["main.c", "tool.c"], "game").libraries, ("sdl2", "sdl2_ttf"))

    def test_build_directory(self):
        model = self.model(
            "SRC = $(wildcard src/*.cc)\n"
            "OBJ = $(patsubst src/%.cc,obj/%.o,$(SRC))\n"
            "game: $(OBJ)\n\tc++ $^ -o $@ -lSDL2\n"
            "obj/%.o: src/%.cc\n\tc++ -c $< -o $@\n",
            ["src/main.cc", "src/game.cc", "demo/main.cc"])
        self.assertEqual(model.sources, ("src/game.cc", "src/main.cc"))

    def test_pattern_link(self):
        model = self.model("%: %.c\n\tcc $< -o $@ -l SDL2\n", ["main.c"])
        self.assertEqual(model.sources, ("main.c",))
        self.assertEqual(model.libraries, ("sdl2",))

    def test_no_compile_only_or_inactive(self):
        with self.assertRaises(ValueError):
            self.model("ifeq (1,0)\ngame: game.c\n\tcc $< -o $@\nendif\n"
                       "all:\n\tcc -c game.c -o game.o\n", ["game.c"])

    def test_first_prerequisite_only(self):
        model = self.model("game: main.c tool.c\n\tcc $< -o $@\n", ["main.c", "tool.c"])
        self.assertEqual(model.sources, ("main.c",))

    def test_default_link_output(self):
        result = self.model("game: main.o other.o\n\tg++ main.o -lm\n", ["main.cpp", "other.cpp"])
        self.assertEqual(result.sources, ("main.cpp",))

    def test_compact_output_and_dependencies(self):
        for flag in ("-M", "-MM"):
            with self.assertRaises(ValueError):
                self.model(f"game: main.c\n\tgcc {flag} main.c\n", ["main.c"])
        self.assertEqual(self.model("app: main.c\n\tgcc -oapp main.c\n", ["main.c"]).sources, ("main.c",))
