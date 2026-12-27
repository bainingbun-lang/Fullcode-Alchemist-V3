import os
import tempfile
import unittest
from pathlib import Path

from fca.engine import d3d


class PatchTests(unittest.TestCase):
    def source(self, temp):
        root = Path(temp)
        for name, old, _ in d3d.PATCHES:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(f"before\n{old}\nafter\n")
        return root

    def test_patching_twice_changes_nothing_more(self):
        with tempfile.TemporaryDirectory() as temp:
            root = self.source(temp)
            d3d.patch(root)
            first = {name: (root / name).read_text() for name, _, _ in d3d.PATCHES}
            d3d.patch(root)
            self.assertEqual(first, {name: (root / name).read_text() for name, _, _ in d3d.PATCHES})
            self.assertNotIn("CHECK_FEATURE_NEED(core.features.textureCompressionBC)", first["src/dxvk/dxvk_adapter.cpp"])
            self.assertIn('"libSDL2.so"', first["src/wsi/sdl2/wsi_platform_sdl2.cpp"])

    def test_a_changed_upstream_file_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            root = self.source(temp)
            (root / "src/d3d9/d3d9_device.cpp").write_text("something else")
            with self.assertRaisesRegex(ValueError, "d3d9_device"):
                d3d.patch(root)


PREFIX = Path(os.environ.get("PREFIX", "/usr"))


@unittest.skipUnless((PREFIX / "opt/hangover-wine/bin/wine").is_file(), "needs Wine and llvm-mingw")
class ShaderTests(unittest.TestCase):
    def test_hlsl_becomes_direct3d_bytecode(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "s.hlsl"
            source.write_text("float4 main() : COLOR { return float4(TINT, 0, 0, 1); }")
            header = d3d.compile_dxbc(source, Path(temp) / "s.h", entry="main", profile="ps_3_0", name="s_f",
                                      defines=["TINT=1"])
            # ps_3_0 bytecode starts with its version token
            self.assertIn("const BYTE s_f[] =\n{\n0,3,255,255,", header.read_text())


if __name__ == "__main__":
    unittest.main()
