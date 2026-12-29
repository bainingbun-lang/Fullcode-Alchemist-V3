import tempfile
import unittest
from pathlib import Path

from fca.engine.model import build_model


class PlainSourcesTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def model(self, **options):
        return build_model(self.root, self.root / "work", **options)

    def test_multifile(self):
        self.write("src/play.c", "int\nmain (void)\n{ return 0; }")
        self.write("src/lib/helper.c", "int helper(void) { return 1; }")
        self.write("include/game.h", "int helper(void);")
        for folder in ("tests", "examples", "third_party", "src/vendor", "build"):
            self.write(folder + "/main.cpp", "int main() {}")
        model = self.model(program="play")
        self.assertEqual(model.sources, ("src/lib/helper.c", "src/play.c"))
        self.assertEqual(model.include_dirs, ("include",))
        with self.assertRaises(ValueError):
            self.model(program="missing")

    def test_included_implementations(self):
        self.write("game.cpp", '#include "scene.cpp"\nint main(int argc, char **argv) {}')
        self.write("scene.cpp", '# include "./draw.cc"')
        self.write("draw.cc", "void draw() {}")
        self.write("audio.cxx", "void audio() {}")
        self.assertEqual(self.model().sources, ("audio.cxx", "game.cpp"))

    def test_no_definition(self):
        self.write("main.c", 'int main(void); /* int main() {} */\nconst char *s = "int main() {}";')
        with self.assertRaisesRegex(ValueError, "cannot determine"):
            self.model()

    def test_ambiguous(self):
        self.write("a.c", "int main() {}")
        self.write("b.cpp", "int main() {}")
        with self.assertRaisesRegex(ValueError, "cannot determine"):
            self.model()
        self.assertEqual(self.model(sources=("a.c",)).sources, ("a.c",))

    def test_no_override(self):
        self.write("main.c", "int main() {}")
        for name in ("Makefile", "CMakeLists.txt"):
            self.write(name, "")
            with self.assertRaises(ValueError):
                self.model()
            (self.root / name).unlink()

    def test_incomplete_scan(self):
        self.write("main.c", "int main() {}")
        self.write("large.c", " " * (2**21 + 1))
        with self.assertRaises(ValueError):
            self.model()

    def test_meson_no_script_execution(self):
        self.write("meson.build", "project('game', 'c')")
        self.write("main.c", "int main(void) {}")
        self.write("game.c", "void play() {}")
        self.assertEqual(self.model().sources, ("game.c", "main.c"))

    def test_commented_include(self):
        self.write("src/main.cpp", '/*\n#include "extra.cpp"\n*/\nint main() {}')
        self.write("src/extra.cpp", "void extra() {}")
        self.assertEqual(self.model().sources, ("src/extra.cpp", "src/main.cpp"))

    def test_external_link(self):
        self.write("main.c", "int main() {}")
        with tempfile.TemporaryDirectory() as outside:
            external = Path(outside) / "other.c"
            external.write_text("int main() {}")
            (self.root / "other.c").symlink_to(external)
            self.assertEqual(self.model().sources, ("main.c",))

    def test_nested_include_root(self):
        self.write("src/main.c", "#include <game/api.h>\nint main(void) {}")
        self.write("include/game/api.h", "void play(void);")
        self.assertEqual(self.model().include_dirs, ("include",))
