import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fca.engine import native, recipes


class RecipeTests(unittest.TestCase):
    def test_what_a_recipe_needs_is_built_before_it(self):
        with tempfile.TemporaryDirectory() as temp:
            fake = {
                "base": recipes._github("", "1", commands=('mkdir -p "{prefix}"',)),
                "top": recipes._github("", "1", commands=('test -d ../../base-1/prefix',), needs=("base",)),
            }

            def sources(name, root):
                (root / "src").mkdir(parents=True, exist_ok=True)
                return root / "src"

            with mock.patch.dict(recipes.RECIPES, fake), mock.patch.object(recipes, "sources", sources), \
                    mock.patch.dict(os.environ, {"FCA_DEPS": temp}):
                recipes.build("top", Path(temp) / "sysroot", None)
            self.assertTrue((Path(temp) / "source-deps/base-1/installed").is_file())

    def test_a_cmake_recipe_is_told_where_what_it_needs_is(self):
        with tempfile.TemporaryDirectory() as temp:
            fake = {"base": recipes._github("", "1", commands=("true",)),
                    "top": recipes._github("", "1", needs=("base",))}
            configuration = mock.Mock(return_value=mock.Mock(prefixes=[]))

            def sources(name, root):
                (root / "src").mkdir(parents=True, exist_ok=True)
                return root / "src"

            with mock.patch.dict(recipes.RECIPES, fake), mock.patch.object(recipes, "sources", sources), \
                    mock.patch.object(recipes.subprocess, "run", return_value=mock.Mock(returncode=0)), \
                    mock.patch.dict(os.environ, {"FCA_DEPS": temp}):
                recipes.build("top", Path("sysroot"), configuration)
            self.assertEqual(configuration.return_value.prefixes, [Path(temp) / "source-deps/base-1/prefix"])

    def test_the_project_is_told_where_the_needed_libraries_are(self):
        configuration = native.Configuration(Path("source"), Path("build"), Path("sysroot"))
        with mock.patch.object(recipes, "build", side_effect=lambda name, *_: Path(name)):
            self.assertTrue(configuration.provide("No package 'flac++' found"))
        self.assertEqual(configuration.prefixes, [Path("ogg"), Path("flac")])

    def test_missing_libraries_are_recognised_however_cmake_says_it(self):
        cases = {
            "openal": "Could not find OPENAL using the following names: openal",
            "flac": "No package 'flac++' found",
            "minizip": "cmake_pkg_config Could not find pkg-config: 'minizip'",
            "mad": "set to NOTFOUND.\n/src/LIBMAD_INCLUDE_DIR\n   used as include directory in directory /src",
        }
        for name, output in cases.items():
            self.assertEqual(recipes.missing(output), [name], output)

    def test_optional_libraries_left_unfound_are_recognised(self):
        cache = "UUID_LIB:FILEPATH=UUID_LIB-NOTFOUND\nLIBMAD_LIB_DEBUG:FILEPATH=x-NOTFOUND\nZZZ_LIBRARY:FILEPATH=z-NOTFOUND\n"
        self.assertEqual(recipes.unfound(cache + "PNG_LIBRARY:FILEPATH=/usr/lib/libpng.a\n"), ["uuid", "mad"])

    def test_sdl_left_unfound_counts_only_without_another_sdl(self):
        lost = "SDL3_DIR:PATH=SDL3_DIR-NOTFOUND\n"
        self.assertEqual(recipes.unfound(lost), ["sdl3"])
        self.assertEqual(recipes.unfound(lost + "SDL2_DIR:PATH=/p/lib/cmake/SDL2\n"), [])

    def test_every_needed_recipe_exists(self):
        for name, recipe in recipes.RECIPES.items():
            self.assertLessEqual(set(recipe["needs"]), set(recipes.RECIPES), name)


if __name__ == "__main__":
    unittest.main()
