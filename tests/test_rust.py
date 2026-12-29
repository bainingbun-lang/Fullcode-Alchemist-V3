import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fca.cli.apk import choose, make_apk
from fca.engine import rustapk


class RustTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "game"
        self.out = self.base / "out"

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode())
        return path

    def test_detects_supported_dependencies_only(self):
        self.write("Cargo.toml", '[package]\nname="a"\n[dependencies]\nserde="1"\n')
        self.assertIsNone(rustapk.project_root(self.root))
        for table in ("dependencies", "workspace.dependencies", "target.'cfg(unix)'.dependencies"):
            self.write("Cargo.toml", f'[{table}]\ngfx = {{ package = "sdl2", version = "0.38" }}\n')
            self.assertEqual(rustapk.project_root(self.root), self.root)
        self.write("Cargo.toml", '[dependencies]\nmacroquad="0.4"\n')
        self.assertEqual(choose(self.root), "rust")

    def test_a_rust_tool_inside_another_project_does_not_take_it_over(self):
        self.write("tools/x/Cargo.toml", '[dependencies]\nsdl2="1"\n')
        self.write("CMakeLists.txt", "project(a)")
        self.assertIsNone(rustapk.project_root(self.root))
        (self.root / "CMakeLists.txt").unlink()
        self.write("Makefile", "all:")
        self.assertEqual(rustapk.project_root(self.root), self.root / "tools/x")
        self.write("main.c", "int main(void) { return 0; }")
        self.assertIsNone(rustapk.project_root(self.root))

    def test_nested_project_and_vendored_copies(self):
        self.write("vendor/x/Cargo.toml", '[dependencies]\nsdl2="1"\n')
        self.assertIsNone(rustapk.project_root(self.root))
        self.write("game/Cargo.toml", '[dependencies]\nmacroquad="0.4"\n')
        self.assertEqual(rustapk.project_root(self.root), self.root / "game")

    def test_build_scripts_need_trust(self):
        self.write("Cargo.toml", '[dependencies]\nmacroquad="0.4"\n')
        with patch.object(rustapk, "package") as build:
            with self.assertRaisesRegex(ValueError, "--trust"):
                make_apk(self.root, self.out)
            build.assert_not_called()
            make_apk(self.root, self.out, trust=True, arguments=["rom"])
            self.assertEqual(build.call_args.kwargs["arguments"], ("rom",))

    def test_selects_the_program(self):
        def crate(name, bins, folder, default=None):
            return {"id": name, "name": name, "default_run": default, "manifest_path": f"{folder}/Cargo.toml",
                    "targets": [{"name": item, "kind": ["bin"]} for item in bins]}

        metadata = {
            "workspace_root": "/w", "workspace_members": ["game", "tool"],
            "packages": [crate("game", ["helper", "game"], "/w"), crate("tool", ["tool"], "/w/bin"),
                         {"id": "miniquad", "name": "miniquad", "targets": []}],
            "resolve": {"nodes": [{"id": name, "deps": [{"pkg": "miniquad", "dep_kinds": [{"kind": None}]}]}
                                  for name in ("game", "tool")] + [{"id": "miniquad", "deps": []}]},
        }
        package, program, engine = rustapk.select(metadata)
        self.assertEqual((package["name"], program, engine), ("game", "game", "miniquad"))
        metadata["packages"][0]["default_run"] = "helper"
        self.assertEqual(rustapk.select(metadata)[1], "helper")

    def test_assets_skip_sources_hidden_files_binaries_and_links(self):
        for name in ("assets/a.png", "rom", "src/main.rs", "Cargo.toml", ".env", "target/debug/x"):
            self.write(name, "data")
        self.write("game.exe", b"MZ\x90\x00")
        self.write("game", b"\x7fELF\x02")
        outside = self.base / "secret"
        outside.write_text("no")
        (self.root / "link").symlink_to(outside)
        destination = self.base / "assets"
        rustapk.copy_assets(self.root, destination)
        self.assertEqual(sorted(p.relative_to(destination).as_posix() for p in destination.rglob("*") if p.is_file()),
                         ["assets/a.png", "rom"])

    def test_internet_only_when_the_program_uses_the_network(self):
        self.write("src/main.rs", "fn main() {}")
        metadata = {"packages": [{"id": "a", "name": "a", "manifest_path": str(self.root / "Cargo.toml")}],
                    "resolve": {"nodes": [{"id": "a", "deps": []}]}}
        self.assertFalse(rustapk.needs_network(metadata, "a"))
        self.write("src/net.rs", "use std::net::TcpStream;")
        self.assertTrue(rustapk.needs_network(metadata, "a"))

    def test_old_sdl2_crate_is_patched_for_unsigned_char(self):
        self.write("Cargo.toml", '[dependencies.sdl2-sys]\npath = "sdl2-sys"\nversion = "0.29"\n')
        metadata = {"packages": [{"name": "sdl2", "manifest_path": str(self.root / "Cargo.toml")}]}
        self.assertEqual(rustapk.signed_char_patch(metadata, self.base / "no"), [])
        self.write("src/sdl2/gfx/primitives.rs", "f(buf as *mut i8)")
        options = rustapk.signed_char_patch(metadata, self.base / "copy")
        self.assertIn("patch.crates-io.sdl2.path=", options[1])
        self.assertEqual((self.base / "copy/src/sdl2/gfx/primitives.rs").read_text(), "f(buf as *mut _)")
        self.assertNotIn("path =", (self.base / "copy/Cargo.toml").read_text())

    def test_macroquad_manifest_asks_for_nothing(self):
        text = rustapk._quad_manifest("org.fca.rust.ga", "a", "")
        self.assertIn('android:name="org.fca.rust.ga.MainActivity"', text)
        self.assertIn('android:exported="true"', text)
        self.assertNotIn("uses-permission", text)


if __name__ == "__main__":
    unittest.main()
