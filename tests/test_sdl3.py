import tempfile
import unittest
from pathlib import Path

from fca.engine import sdlapk


class Sdl3(unittest.TestCase):
    def test_entry_accepts_a_renamed_or_a_plain_main(self):
        source = sdlapk.entry_source(function="fca_main")
        self.assertIn("int fca_main(int argc, char **argv)", source)
        self.assertIn("int SDL_main(int, char **) __attribute__((weak));", source)
        self.assertIn("return SDL_main ? SDL_main(argc, argv) : main(argc, argv);", source)
        self.assertNotIn("int SDL_main(int argc", source)
        self.assertIn("int SDL_main(int argc, char **argv)", sdlapk.entry_source())

    def test_launcher_loads_the_library_of_its_sdl(self):
        self.assertIn('loadLibrary("SDL3")', sdlapk.launcher_source("org.fca.demo", sdl="SDL3"))
        self.assertIn('loadLibrary("SDL2")', sdlapk.launcher_source("org.fca.demo"))

    def test_only_programs_with_a_fixed_size_are_scaled(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder, "main.c")
            source.write_text("SDL_CreateWindow(t, 640, 480, 0);")
            self.assertFalse(sdlapk.sizes_itself(Path(folder)))
            source.write_text("SDL_GetWindowSize(window, &w, &h);")
            self.assertTrue(sdlapk.sizes_itself(Path(folder)))


if __name__ == "__main__":
    unittest.main()
