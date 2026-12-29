import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from fca.cli.apk import choose, make_apk
from fca.engine import sfml


class SfmlTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "game"
        self.source.mkdir()
        self.cmake = self.source / "CMakeLists.txt"
        self.cmake.write_text("target_link_libraries(game PRIVATE sfml-graphics)")

    def test_routes(self):
        for code in ("find_package(SFML 2.5 COMPONENTS graphics REQUIRED)",
                     "find_package(SFML REQUIRED COMPONENTS graphics)",
                     "target_link_libraries(game sfml-window sfml-system)",
                     "FetchContent_Declare(other GIT_TAG 3.0)\ntarget_link_libraries(app sfml-graphics)"):
            self.cmake.write_text(code)
            self.assertEqual(choose(self.source), "sfml")
        for code in ("# find_package(SFML 2)", "find_package(SFML 3 REQUIRED COMPONENTS Graphics)",
                     "FetchContent_Declare(SFML GIT_TAG 3.0.1)\ntarget_link_libraries(game sfml-graphics)"):
            self.cmake.write_text(code)
            self.assertEqual(choose(self.source), "port")

    def test_sfml3_requires_graphical_target(self):
        for declaration in ("find_package(SFML 3.0 REQUIRED COMPONENTS Graphics)",
                            "set(SFML_VERSION 3.1.0)",
                            "FetchContent_Declare(SFML GIT_TAG v3.0.2)"):
            self.cmake.write_text(declaration + "\ntarget_link_libraries(app PRIVATE SFML::Graphics)")
            self.assertEqual(sfml.version_for(self.source), "3.1.0")
            self.assertEqual(choose(self.source), "sfml")
            self.cmake.write_text(declaration + "\ntarget_link_libraries(tool PRIVATE SFML::Network)")
            self.assertFalse(sfml.matches(self.source))
        self.cmake.write_text("find_package(SFML 2.6 COMPONENTS graphics)")
        self.assertEqual(sfml.version_for(self.source), "2.6.2")

    def test_sfml3_download_and_graphics(self):
        archive = self.root / "sfml.tar.gz"
        archive.write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "3.1.0 SHA256"):
            sfml.runtime(self.root, [], 1, self.fail, "3.1.0")
        self.assertFalse(archive.exists())
        render = self.root / "src/SFML/Graphics/RenderTarget.cpp"
        render.parent.mkdir(parents=True)
        render.write_text("    Texture::bind(texture, coordinateType);\n")
        sfml.disable_missing_texture(self.root, True)
        self.assertIn("glDisable(GL_TEXTURE_2D)", render.read_text())

    def test_sfml3_unversioned_namespaced_targets(self):
        self.cmake.write_text("find_package(SFML COMPONENTS Graphics REQUIRED)\ntarget_link_libraries(app SFML::Graphics)")
        self.assertEqual(sfml.version_for(self.source), "3.1.0")
        self.cmake.write_text("find_package(SFML 2.6 COMPONENTS graphics)\ntarget_link_libraries(app SFML::Graphics)")
        self.assertEqual(sfml.version_for(self.source), "2.6.2")

    def test_sfml3_relative_asset_paths(self):
        stream = self.root / "src/SFML/System/Android/ResourceStream.cpp"
        stream.parent.mkdir(parents=True)
        stream.write_text("    m_file.reset(AAssetManager_open(states.activity->assetManager, filename.c_str(), "
                          "AASSET_MODE_UNKNOWN));\n")
        sfml.strip_asset_prefixes(self.root)
        self.assertIn('path.find("./") == 0', stream.read_text())
        self.assertIn("path.c_str()", stream.read_text())
        with self.assertRaises(ValueError):
            sfml.strip_asset_prefixes(self.root)

    @unittest.skipUnless(shutil.which("cmake") and shutil.which("make"), "cmake is not available")
    def test_sfml3_main_target(self):
        hook = Path(sfml.__file__).with_name("compat") / "sfml.cmake"
        self.cmake.write_text("cmake_minimum_required(VERSION 3.20)\nproject(probe NONE)\n"
                              f'include("{hook.as_posix()}")\n'
                              "if(NOT TARGET SFML::Main OR NOT TARGET SFML::Graphics)\n"
                              "message(FATAL_ERROR missing)\nendif()\n")
        result = subprocess.run(["cmake", "-S", str(self.source), "-B", str(self.root / "probe"),
                                 "-DFCA_SFML_VERSION=3.1.0"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_trust(self):
        output = self.root / "build"
        with patch.object(sfml, "package") as package:
            with self.assertRaisesRegex(ValueError, "--trust"):
                make_apk(self.source, output)
            package.assert_not_called()
            make_apk(self.source, output, trust=True, jobs=4)
            package.assert_called_once_with(self.source, output, 4)

    def test_pinned_fetch_is_fixed_only_in_copy(self):
        code = f'FetchContent_Declare(a GIT_TAG {"a"*40} GIT_SHALLOW TRUE)\nFetchContent_Declare(b GIT_TAG v1 GIT_SHALLOW ON)'
        self.cmake.write_text(code)
        dest = self.root / "copy"
        sfml.prepare(self.source, dest)
        self.assertEqual(self.cmake.read_text(), code)
        self.assertEqual((dest / self.cmake.name).read_text(), code.replace("TRUE", "FALSE"))

    def test_assets(self):
        dest = self.root / "output"
        dest.mkdir()
        for path in ("assets/font A.ttf", "Resources/levels/one.txt", "font.ttf", "LICENSE", "main.cpp"):
            target = self.source / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(path)
        (self.source / "assets/link").symlink_to(self.root / "game/main.cpp")
        sfml.assets(self.source, dest)
        self.assertEqual({p.read_text() for p in dest.rglob("*") if p.is_file()},
                         {"assets/font A.ttf", "Resources/levels/one.txt", "font.ttf", "LICENSE"})

    def test_native_activity(self):
        root = ET.fromstring(sfml.manifest("app_test"))
        android = "{http://schemas.android.com/apk/res/android}"
        self.assertIsNone(root.find("uses-permission"))
        self.assertEqual(root.find("application").get(android + "hasCode"), "false")
        activity = root.find("application/activity")
        self.assertEqual(activity.get(android + "name"), "android.app.NativeActivity")
        self.assertEqual(activity.find("meta-data").get(android + "value"), "main")

    def test_download_integrity(self):
        (self.root / "sfml.tar.gz").write_bytes(b"invalid")
        with self.assertRaisesRegex(ValueError, "SHA256"):
            sfml.runtime(self.root, [], 1, self.fail)
        self.assertFalse((self.root / "sfml.tar.gz").exists())

    def test_android_runtime_fixes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            window = root / "src/SFML/Window"
            graphics = root / "src/SFML/Graphics"
            window.mkdir(parents=True)
            graphics.mkdir(parents=True)
            (window / "EglContext.cpp").write_text(
                "#include <glad/egl.h>\n    (void) owner;\n    eglCheck(m_surface = eglCreateWindowSurface(d));\n")
            (graphics / "RenderTarget.cpp").write_text("if (GLEXT_blend_minmax || GLEXT_blend_subtract)")
            sfml.wait_for_surface(root)
            sfml.guard_blend_equation(root)
            context = (window / "EglContext.cpp").read_text()
            self.assertIn("createSurface(states.window)", context)
            self.assertIn("if (m_surface == EGL_NO_SURFACE)", context)
            self.assertEqual((graphics / "RenderTarget.cpp").read_text(), "if (GLEXT_blend_subtract)")
            with self.assertRaises(ValueError):
                sfml.guard_blend_equation(root)
            (graphics / "RenderTarget.cpp").write_text("    Texture::bind(texture, Texture::Pixels);\n")
            sfml.disable_missing_texture(root)
            self.assertIn("glDisable(GL_TEXTURE_2D)", (graphics / "RenderTarget.cpp").read_text())

    def test_gestures_only_for_keyboard_games(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "main.cpp").write_text("sf::Keyboard::isKeyPressed(sf::Keyboard::Up);")
            self.assertTrue(sfml.keyboard_only(root))
            (root / "menu.cpp").write_text("sf::Mouse::getPosition();")
            self.assertFalse(sfml.keyboard_only(root))

    def test_unrelated_mentions(self):
        for code in ("message(STATUS sfml-graphics)", "#[[\nfind_package(SFML 2)\n]]"):
            self.cmake.write_text(code)
            self.assertFalse(sfml.matches(self.source))
