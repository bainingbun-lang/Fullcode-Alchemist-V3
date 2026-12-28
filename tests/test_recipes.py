import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fca.engine import recipes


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

    def test_every_needed_recipe_exists(self):
        for name, recipe in recipes.RECIPES.items():
            self.assertLessEqual(set(recipe["needs"]), set(recipes.RECIPES), name)


if __name__ == "__main__":
    unittest.main()
