import shutil
import subprocess
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

from fca.engine.abi import ARM32
from fca.engine.actions import Action, Gap, Workspace
from fca.engine.model import Model
from fca.engine.pipeline import Project
from fca.engine.toolchain import Toolchain


class PortSDLTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.source = root / "source"
        self.source.mkdir()
        self.main = self.source / "main.c"
        self.project = project = Project.__new__(Project)
        project.output = root / "out"
        project.output.mkdir()
        project.workspace = Workspace(self.source, root / "work")
        project.model = Model("game", ("main.c",), ("include",), (), (), "fixture")
        project.toolchain = Toolchain(root, root, root, root / "include/SDL2", root, root, root / "gfx", root)
        project.cache = root / "cache"
        project._scanner = None
        project.compiler = Mock()
        project.compiler.check.return_value = (2, [])

    @unittest.skipUnless(shutil.which("clang"), "requires clang")
    def test_prefixed_and_flat_headers_survive_regeneration(self):
        core, gfx, config = self.project.toolchain.include_dirs
        for folder in (core, gfx, config, self.source / "include"):
            folder.mkdir(parents=True)
        (core / "SDL.h").write_text('#include "SDL_config.h"\n')
        (config / "SDL_config.h").write_text('#define CONFIG 1\n')
        (gfx / "SDL_gfx.h").touch()
        (self.source / "include/SDL_image.h").touch()
        self.main.write_text('#include <SDL2/SDL.h>\n#include <SDL2/SDL_gfx.h>\n'
                             '#include <SDL2/SDL_image.h>\n#include <SDL.h>\nint a = CONFIG;\n')
        self.project.workspace.materialize(())
        for _ in range(2):
            _, includes, _ = self.project.flags(())
            subprocess.run(["clang", "-fsyntax-only", *(f"-I{p}" for p in includes + [core, gfx, config]),
                            self.main], check=True)

    @patch("fca.engine.pipeline.build_android")
    def test_sdl_loaders_stage_only_referenced_resources(self, build):
        self.main.write_text('IMG_Load("images/tile.png"); IMG_LoadTexture(renderer, "sprite.bmp");\n'
                             'TTF_OpenFont("font.ttf", 12); Mix_LoadMUS("song.ogg");\n'
                             'SDL_RWFromFile("levels.dat", "rb"); puts("private.txt");\n'
                             'SDL_LoadBMP("missing.bmp"); SDL_LoadWAV("../outside", 0, 0, 0);')
        wanted = ["images/tile.png", "sprite.bmp", "font.ttf", "song.ogg", "levels.dat"]
        (self.source / "images").mkdir()
        for name in wanted + ["private.txt"]:
            (self.source / name).write_text(name)
        outside = self.source.parent / "outside"
        outside.touch()
        gap, = self.project.evaluate(()).gaps
        self.assertEqual(gap.kind, "storage")
        action, = self.project.propose(gap, ())
        self.assertFalse(self.project.evaluate((action,)).gaps)
        args = build.call_args.kwargs
        self.assertEqual(args["assets_cwd"], ".")
        assets = args["assets_dir"]
        self.assertEqual({p.relative_to(assets).as_posix(): p.read_text() for p in assets.rglob("*") if p.is_file()},
                         {name: name for name in wanted})

    @patch("fca.engine.pipeline.build_android")
    @patch("fca.engine.recipes.build")
    def test_satellite_recipes_feed_diagnostics_link_and_bundle(self, recipe, build):
        project = self.project
        self.main.write_text('#include <SDL_image.h>\n#include <SDL2/SDL_mixer.h>\n')
        names = ("SDL2_image", "SDL2_mixer", "SDL2_ttf")
        project.model = replace(project.model, libraries=("sdl2", *names))
        paths = []
        for name in names:
            prefix = project.cache / name.lower()
            headers = prefix / "include/SDL2"
            headers.mkdir(parents=True)
            (headers / (name.replace("SDL2", "SDL") + ".h")).touch()
            paths.append(prefix / "lib" / f"lib{name}.so")
        recipe.side_effect = lambda name, sysroot, configuration: project.cache / name
        actions = ()
        for gap in (Gap("missing_header", "SDL_image.h", "main.c"),
                    Gap("missing_header", "SDL2/SDL_mixer.h", "main.c"),
                    Gap("missing_library", "SDL2_ttf.lib")):
            action, = project.propose(gap, actions)
            actions += (Action.from_json(action.to_json()),)
        self.assertFalse(project.evaluate(actions).gaps)
        self.assertEqual({call.args[0] for call in recipe.call_args_list}, {name.lower() for name in names})
        args = build.call_args.kwargs
        self.assertEqual(args["bundle"], tuple(paths))
        self.assertEqual(args["extra_libs"], tuple(map(str, paths)))
        for name in names:
            headers = project.cache / name.lower() / "include/SDL2"
            self.assertIn(headers, args["extra_includes"])
            self.assertIn(f"-I{headers}", project.compiler.check.call_args.args[-1])
            header = name.replace("SDL2", "SDL") + ".h"
            self.assertTrue((project.output / "generated/SDL2" / header).samefile(headers / header))

    def test_satellite_symbol_and_recipe_limits(self):
        self.main.touch()
        for symbol, name in (("IMG_Load", "sdl2_image"), ("Mix_PlayMusic", "sdl2_mixer"), ("TTF_Init", "sdl2_ttf")):
            action, = self.project.propose(Gap("undefined_symbol", symbol), ())
            self.assertEqual(action.values("sdl_recipe"), [name])
        with self.assertRaisesRegex(ValueError, "setting not allowed"):
            self.project.flags((Action("bad", (), 1, settings=(("sdl_recipe", "sdl3_image"),)),))
        self.assertFalse(self.project.propose(Gap("missing_header", "SDL3/SDL_image.h"), ()))
        self.project.toolchain = replace(self.project.toolchain, abi=ARM32)
        self.assertFalse(self.project.propose(Gap("missing_header", "SDL_image.h"), ()))
        with self.assertRaisesRegex(ValueError, "arm64"):
            self.project.flags((action,))
