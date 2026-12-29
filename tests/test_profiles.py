import tempfile
import unittest
from pathlib import Path

from fca.cli.apk import choose
from fca.engine import profiles


def project(name: str, text: str) -> Path:
    root = Path(tempfile.mkdtemp())
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_text(text)
    return root


class ProfileTests(unittest.TestCase):
    def test_opentoonz_takes_its_profile(self):
        root = project("toonz/sources/CMakeLists.txt", "project(OpenToonz LANGUAGES C CXX)\n")
        self.assertEqual(choose(root), "profile")

    def test_other_projects_do_not(self):
        root = project("toonz/sources/CMakeLists.txt", "project(Other)\n")
        self.assertIsNone(profiles.find(root))

    def test_every_profile_names_existing_recipes_and_files(self):
        from fca.engine import recipes
        for file in profiles.PORTS.glob("*/port.json"):
            import json
            port = json.loads(file.read_text())
            self.assertLessEqual(set(port["recipes"]), set(recipes.RECIPES))
            self.assertTrue((file.parent / port["patch"]).is_file())
