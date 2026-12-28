import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fca.cli.apk import choose, jme_application, make_apk


class ApkRouteTests(unittest.TestCase):
    def project(self, files: dict[str, str]) -> Path:
        root = Path(tempfile.mkdtemp(dir=self.temp.name))
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text)
        return root

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def test_each_kind_of_project_gets_its_route(self):
        cases = [
            ("renpy", {"game/script.rpy": "label start:\n"}),
            ("pygame", {"main.py": "import pygame\n"}),
            ("gradle", {"settings.gradle.kts": "", "app/CMakeLists.txt": ""}),
            ("jme", {"pom.xml": "<groupId>org.jmonkeyengine</groupId>"}),
            ("survey", {"CMakeLists.txt": "find_package(SDL3 REQUIRED)\n"}),
            ("survey", {"CMakeLists.txt": "", "src/CMakeLists.txt": "find_package( Qt6 COMPONENTS Widgets)\n"}),
            ("survey", {"CMakeLists.txt": "find_package(SDL2 REQUIRED)\n"}),
            ("port", {"CMakeLists.txt": "find_package(SDL2_gfx)\n"}),
            ("port", {"main.c": "int main(void) { return 0; }\n"}),
        ]
        for route, files in cases:
            with self.subTest(route=route, files=list(files)):
                self.assertEqual(choose(self.project(files)), route)

    def test_unknown_project_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "no APK route"):
            choose(self.project({"notes.txt": "hello"}))

    def test_the_only_jme_application_is_found(self):
        source = self.project({"src/a/Game.java": "package a;\npublic class Game extends SimpleApplication {}\n"})
        self.assertEqual(jme_application(source), "a.Game")
        (source / "src/a/Other.java").write_text("class Other extends SimpleApplication {}")
        with self.assertRaisesRegex(ValueError, "--app"):
            jme_application(source)

    def test_engine_games_get_an_apk_file_inside_the_output_folder(self):
        source = self.project({"www/js/rpg_core.js": "", "www/index.html": ""})
        output = Path(self.temp.name) / "out"
        with mock.patch("fca.cli.apk.find_android_jar", return_value=Path("android.jar")), \
                mock.patch("fca.cli.apk.rpgmaker.package", side_effect=lambda source, jar, apk, *rest: apk):
            apk = make_apk(source, output)
        self.assertEqual((apk.parent, apk.suffix), (output.resolve(), ".apk"))

    def test_defines_reach_cmake_and_nothing_else(self):
        source = self.project({"CMakeLists.txt": "find_package(SDL3)\n"})
        output = Path(self.temp.name) / "out"
        with mock.patch("fca.cli.apk.survey", return_value={"apk": "game.apk"}) as survey:
            make_apk(source, output, trust=True, defines=["ES_GLES=ON"])
        self.assertEqual(survey.call_args.kwargs["defines"], ("ES_GLES=ON",))
        with self.assertRaisesRegex(ValueError, "--define"):
            make_apk(self.project({"main.c": ""}), output, defines=["A=1"])

    def test_an_sdl2_project_that_cannot_be_surveyed_is_ported(self):
        source = self.project({"CMakeLists.txt": "find_package(SDL2)\n"})
        output = Path(self.temp.name) / "out"
        with mock.patch("fca.cli.apk.survey", side_effect=ValueError("no")), \
                mock.patch("fca.cli.apk.port", return_value={"apk": "game.apk"}) as port:
            make_apk(source, output, trust=True)
        self.assertEqual(port.call_args.args[1], output.resolve() / "port")

    def test_project_code_needs_trust_and_output_stays_outside(self):
        source = self.project({"settings.gradle": ""})
        with self.assertRaisesRegex(ValueError, "--trust"):
            make_apk(source, Path(self.temp.name) / "out")
        with self.assertRaisesRegex(ValueError, "outside"):
            make_apk(source, source / "out", trust=True)


if __name__ == "__main__":
    unittest.main()
