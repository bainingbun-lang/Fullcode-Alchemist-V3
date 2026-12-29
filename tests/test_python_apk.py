import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from pathlib import Path

from fca.cli.apk import choose
from fca.engine import pyrt, pythonapk
from fca.engines import pygame


def write(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    return root


class PythonApkTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_chooses_a_route_by_what_the_program_draws_with(self):
        for module, expected in (("tkinter", "tkinter"), ("turtle", "tkinter"), ("pyglet", "pyglet"), ("pygame", "pygame")):
            source = write(self.root / module, {"main.py": f"import {module}\n"})
            self.assertEqual(choose(source), expected)

    def test_finds_entries_in_packages_and_subfolders(self):
        package = write(self.root / "p", {"rays/__main__.py": "import pyglet\n", "rays/a.py": "import pyglet\n"})
        self.assertEqual(pygame.find_entry(package, "pyglet"), "-m rays")
        nested = write(self.root / "n", {"game/main.py": "from tkinter import Tk\n"})
        self.assertEqual(pygame.find_entry(nested, "tkinter"), "game/main.py")
        flat = write(self.root / "f", {"ToA.py": "import tkinter as tk\nroot = tk.Tk()\nroot.mainloop()\n"})
        self.assertEqual(pygame.find_entry(flat, "tkinter"), "ToA.py")

    def test_asks_for_the_entry_when_there_are_several_programs(self):
        source = write(self.root / "s", {f"{n}.py": "import turtle\nturtle.done()\n" for n in ("a", "b")})
        with self.assertRaisesRegex(ValueError, "--entry"):
            pythonapk.choose_entry(source, "tkinter")

    def test_package_names_do_not_start_a_segment_with_a_digit(self):
        self.assertEqual(pygame.package_id("37"), "org.fca.pygame.app37")
        self.assertEqual(pygame.package_id("My Game"), "org.fca.pygame.mygame")

    def test_lists_only_third_party_imports(self):
        source = write(self.root / "t", {"main.py": "import os, numpy as np\nfrom loguru import logger\nimport helper\n"
                                                    "import tkinter\n", "helper.py": ""})
        self.assertEqual(pythonapk.third_party(source), ["loguru", "numpy"])

    def test_reports_desktop_ctypes_libraries_without_running_code(self):
        source = write(self.root / "native", {
            "main.py": """import ctypes
from ctypes import CDLL as load
raise RuntimeError()
ctypes.cdll.LoadLibrary("libaudio.so.0")
load("/usr/local/lib/libaudio.so.0")
load("libextra.so.2.3")
other.LoadLibrary("foreign.dll")
ctypes.WinDLL(r"C:\\private\\sound.DLL")
ctypes.CDLL("libplayer.1.dylib")
ctypes.CDLL("liblog.so")
ctypes.CDLL(variable)
ctypes.CDLL("bad\\nname.dll")
open("data.dll")
""",
            "old.py": "import ctypes\nprint 'old'",
            ".venv/ignored.py": "import ctypes\nctypes.CDLL('ignored.dll')",
        })
        self.assertEqual(pythonapk.desktop_libraries(source), ["libaudio.so.0", "libextra.so.2.3", "libplayer.1.dylib", "sound.DLL"])

    def test_source_copy_and_direct_zip_exclude_links_and_private_files(self):
        outside = write(self.root / "outside", {"private.py": "import pygame"})
        source = write(self.root / "source", {"app.py": "import tkinter", "data/icon.png": "ok",
                                              ".env": "private", ".git/config": "private", ".venv/a.py": "import pygame",
                                              "keys/debug.JKS": "private", "signing.keystore": "private",
                                              "data/auth.pem": "private", "credentials.json": "private"})
        (source / "main.py").symlink_to(outside / "private.py")
        (source / "alias").symlink_to(outside, target_is_directory=True)
        self.assertEqual(pythonapk.kind(source), "tkinter")
        self.assertEqual(pygame.candidates(source, "tkinter"), ["app.py"])
        game = self.root / "game"
        shutil.copytree(source, game, ignore=pygame.excluded_game_files)
        self.assertEqual({p.relative_to(game).as_posix() for p in game.rglob("*") if p.is_file()},
                         {"app.py", "data/icon.png"})
        target = self.root / "python.zip"
        pygame._python_zip(self.root / "rt", source, "app.py", target)
        with zipfile.ZipFile(target) as archive:
            self.assertEqual(set(archive.namelist()), {"entry.txt", "game/app.py", "game/data/icon.png"})

    def test_unzips_a_folder_the_code_reads(self):
        source = write(self.root / "z", {"main.py": "open('img/a.gif')\n"})
        with zipfile.ZipFile(source / "img.zip", "w") as archive:
            archive.writestr("img/a.gif", "x")
            archive.writestr("__MACOSX/img/._a.gif", "x")
        pythonapk.unpack_data(source)
        self.assertTrue((source / "img/a.gif").is_file())
        self.assertFalse((source / "__MACOSX").exists())

    def test_installs_transitive_python_dependencies_once(self):
        wheel = self.root / "module.whl"
        with zipfile.ZipFile(wheel, "w") as archive:
            archive.writestr("helper.py", "")
        with patch.object(pyrt, "fetch", return_value=wheel) as fetched, patch.object(pyrt, "_pydantic_core") as core:
            modules = pyrt.dependencies(["pydantic", "typing_extensions", "pydantic_core"],
                                        self.root / "site", self.root / "ndk", 3)
        self.assertCountEqual(modules, ["pydantic", "pydantic_core", "annotated_types", "typing_inspection",
                                        "typing_extensions"])
        self.assertEqual(fetched.call_count, 4)
        core.assert_called_once_with(self.root / "site", self.root / "ndk", 3)

    def test_tk_widgets_resolve_image_names(self):
        script = f"""
import sys
from unittest.mock import MagicMock
sys.modules["pygame"] = MagicMock()
sys.path.insert(0, {str(pythonapk.SHIMS)!r})
import tkinter as tk
tk._screen = object()
surface = MagicMock()
surface.get_width.return_value = 48
surface.get_height.return_value = 16
photo = tk.PhotoImage(surface=surface)
assert tk._image(str(photo)) is photo
other = tk.PhotoImage(name="icon", surface=surface)
assert str(other) == "icon"
button = tk.Button.__new__(tk.Button)
button.options = {{"image": str(photo), "bd": 0}}
assert button._content() == (48, 16)
item = MagicMock(kind="image", options={{"image": "icon"}})
assert tk.Canvas._picture(None, item) is surface
del other
try:
    tk._image("icon")
except tk.TclError:
    pass
else:
    raise AssertionError("image name survived its owner")
"""
        result = subprocess.run([sys.executable, "-I", "-B", "-c", script], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_mac_only_tk_widgets_fall_back_to_tk_widgets(self):
        script = f"""
import sys
from unittest.mock import MagicMock
sys.modules["pygame"] = MagicMock()
sys.path.insert(0, {str(pythonapk.SHIMS)!r})
import tkinter as tk
tk._screen = MagicMock()
import tkmacosx as tkm
color = tkm.ColorVar(value="white")
assert str(color) == "white"
color.set("black")
assert str(color) == "black"
button = tkm.Button(text="a", borderless=1, width=40, overbackground="#000000",
                    activebackground=("#ffffff", "#000000"))
assert button["bd"] == 0 and button["activebackground"] == "#7f7f7f", button.options
round_button = tkm.CircleButton(radius=20)
assert round_button["width"] == 40
window = tk.Toplevel()
window.withdraw()
assert window.manager is None
window.wm_overrideredirect(1)
window.deiconify()
assert window.manager == "place"
"""
        result = subprocess.run([sys.executable, "-I", "-B", "-c", script], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_tk_geometry_classes_are_reachable_by_name(self):
        script = (f"import sys; from unittest.mock import MagicMock; sys.modules['pygame'] = MagicMock(); "
                  f"sys.path.insert(0, {str(pythonapk.SHIMS)!r}); import tkinter as tk; "
                  "assert tk.Grid.columnconfigure is tk.Misc.columnconfigure; "
                  "assert tk.Grid.rowconfigure is tk.Misc.rowconfigure; "
                  "assert tk.Pack.pack is tk.Widget.pack and tk.Place.place is tk.Widget.place")
        result = subprocess.run([sys.executable, "-I", "-B", "-c", script], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_downloads_are_pinned(self):
        for url, digest in (*pyrt.ARCHIVES.values(), *((u, d) for u, d, _ in pyrt.WHEELS.values())):
            self.assertTrue(url.startswith("https://"))
            self.assertRegex(digest, "^[0-9a-f]{64}$")
        folder = self.root / "d"
        folder.mkdir()
        (folder / "a.tar.gz").write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "SHA256"):
            pyrt.fetch("https://example.invalid/a.tar.gz", "0" * 64, folder)

    def test_sdl_opens_relative_paths_from_the_current_folder(self):
        path = write(self.root / "sdl", {"src/file/SDL_rwops.c": "if (*file == '/') {\n}\n"})
        pyrt.open_from_current_folder(path)
        pyrt.open_from_current_folder(path)
        self.assertEqual((path / "src/file/SDL_rwops.c").read_text().count("access(file, F_OK)"), 1)

    def test_random_takes_whole_floats_as_older_python_did(self):
        script = (f"import runpy, random; runpy.run_path({str(pythonapk.SHIMS / 'sitecustomize.py')!r}); "
                  "print(random.randint(3, 3.0), random.randrange(4.0, 5.0))")
        result = subprocess.run([sys.executable, "-I", "-c", script], capture_output=True, text=True)
        self.assertEqual(result.stdout.split(), ["3", "4"], result.stderr)


if __name__ == "__main__":
    unittest.main()
