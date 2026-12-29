import subprocess
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from fca.cli import apk
from fca.engine import depends, recipes, sdlproject


class Depends(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def test_manifests_name_recipes(self):
        self.write("vcpkg.json", '{"dependencies": ["sdl2-image", {"name": "nlohmann-json"}, "glfw3"]}')
        self.write("conanfile.txt", "[requires]\nsdl_ttf/2.20\nbox2d/2.4.1\n[generators]\nCMakeDeps\n")
        self.write("sub/conanfile.py", 'class A:\n    def requirements(self):\n        self.requires("fmt/10.0")\n')
        found = depends.declared(self.root)
        self.assertEqual(found, ["sdl2_image", "nlohmann_json", "glfw3", "sdl2_ttf", "box2d", "fmt"])
        self.assertTrue(set(found) <= set(recipes.RECIPES))

    def test_only_headers_the_project_lacks_are_provided(self):
        self.write("main.cpp", '#include <SDL2/SDL2_gfxPrimitives.h>\n#include "stb_image.h"\n#include <glm/glm.hpp>\n')
        self.write("include/glm/glm.hpp", "")
        self.assertEqual(depends.included(self.root), ["sdl2_gfx", "stb"])
        self.assertTrue(set(depends.LINKS) <= set(recipes.RECIPES))

    def test_every_new_recipe_is_pinned(self):
        for name in ("glfw3", "stb", "nlohmann_json", "box2d", "enet", "glad", "assimp"):
            self.assertRegex(recipes.PINS[name], r"^[0-9a-f]{40}$")
        for name in ("sqlite3", "sdl2_gfx"):
            self.assertRegex(recipes.PINS[recipes.RECIPES[name]["archive"]], r"^[0-9a-f]{64}$")

    def test_glfw_projects_and_their_gl_version(self):
        self.write("CMakeLists.txt", "FetchContent_Declare(glfw GIT_REPOSITORY https://example.org/glfw.git)\n")
        self.write("main.cpp", "#include <GLFW/glfw3.h>\n")
        self.assertTrue(depends.uses_glfw(self.root))
        self.assertEqual(apk.choose(self.root), "survey")
        self.assertFalse(depends.modern_gl(self.root))
        self.write("shaders/a.vs", "#version 330 core\n")
        self.assertTrue(depends.modern_gl(self.root))

    def test_glfw_without_cmake_takes_the_sdl_route(self):
        self.write("main.c", "#include <GLFW/glfw3.h>\n#include <GL/glu.h>\nint main(void) { return GLFW_KEY_ENTER; }\n")
        info = sdlproject.describe(self.root)
        self.assertTrue(info["glfw"] and info["glu"])
        text = sdlproject.cmake_lists(info, self.root, self.root)
        self.assertIn("find_package(glfw3 REQUIRED)", text)
        self.assertEqual(sdlproject.touch_layout(info["keys"])["buttons"][0]["key"], "ENTER")

    def test_fetched_and_vendored_glfw_are_replaced(self):
        self.write("src/CMakeLists.txt", "FetchContent_Declare(glfw URL x)\n")
        vendored = self.write("src/extern/glfw/CMakeLists.txt", "project(GLFW C)\n")
        (self.root / "headers").mkdir()
        defines = depends.shim_glfw(self.root / "src", self.root / "shim", self.root / "headers")
        self.assertEqual(defines, [f"FETCHCONTENT_SOURCE_DIR_GLFW={self.root / 'shim'}"])
        self.assertIn("find_package(glfw3", vendored.read_text())

    def test_submodules_only_from_https(self):
        self.assertEqual(depends._url("git@github.com:a/b.git", ""), "https://github.com/a/b.git")
        self.assertEqual(depends._url("../c.git", "https://github.com/a/b.git"), "https://github.com/a/c")
        for bad in ("file:///etc", "/srv/repo", "ext::sh -c id", "http://example.org/x", "-oProxyCommand=x"):
            self.assertIsNone(depends._url(bad, ""), bad)

    def test_relative_urls_cannot_change_the_host(self):
        for path in ("../../../other/repo", "../../../../../../repo", "/absolute/path"):
            self.assertIsNone(depends._url(path, "https://example.org/a/b.git"))

    def test_nested_relative_submodule_uses_parent_url_and_detects_cycles(self):
        self.write(".gitmodules", '[submodule "a"]\npath = a\nurl = https://example.org/a/b.git\n')
        fetched = []

        def git(*args, cwd):
            if args[0] == "fetch":
                fetched.append(args[-2])
            elif args[0] == "checkout":
                child = "c" if cwd.name == "a" else "b"
                (cwd / ".gitmodules").write_text(f'[submodule "s"]\npath = s\nurl = ../{child}.git\n')
            return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

        with patch.object(depends, "_git", side_effect=git), self.assertRaisesRegex(ValueError, "cyclic"):
            depends.submodules(self.root, self.root)
        self.assertEqual(fetched, ["https://example.org/a/b.git", "https://example.org/a/c"])

    def test_sdl_submodules_require_trust_and_keep_original_repository(self):
        self.write("src/main.c", "#include <SDL.h>\nint main(void) { SDL_Init(SDL_INIT_VIDEO); return 0; }\n")
        self.write("src/.gitmodules", '[submodule "a"]\npath = a\nurl = https://example.org/a/b.git\n')
        source = self.root / "src"
        with patch("fca.engine.native.survey", return_value={"apk": "ok.apk"}) as survey:
            for trust in (False, True):
                apk.make_apk(source, self.root / "out", trust=trust)
                self.assertEqual(survey.call_args.kwargs["submodule_source"], source if trust else None)

    def test_a_filled_submodule_is_left_alone(self):
        self.write(".gitmodules", '[submodule "a"]\n\tpath = extern/a\n\turl = https://example.invalid/a.git\n')
        self.write("extern/a/a.h", "")
        self.assertEqual(depends.submodules(self.root, self.root), [])


if __name__ == "__main__":
    unittest.main()
