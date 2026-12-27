import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from fca.rules.hlsl import translate

SHADER = """
cbuffer C : register(b0) { float4x4 mvp; float4 tint; };
Texture2D tex : register(t0); SamplerState smp : register(s0);
struct V { float3 pos : POSITION; float2 uv : TEXCOORD0; };
struct P { float4 pos : SV_Position; float2 uv : TEXCOORD0; };
P vs(V i) { P o; o.pos = mul(mvp, float4(i.pos, 1)); o.uv = i.uv; return o; }
float4 ps(P i) : SV_Target { return saturate(tex.Sample(smp, i.uv) * tint); }
"""


@unittest.skipUnless(shutil.which("glslang") and shutil.which("spirv-cross"), "needs glslang and spirv-cross")
class TranslateTests(unittest.TestCase):
    def test_output_is_valid_glsl_es(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "s.hlsl"
            path.write_text(SHADER)
            for stage, entry in (("vert", "vs"), ("frag", "ps")):
                out = Path(temp) / f"s.{stage}"
                out.write_text(translate(path, stage, entry))
                self.assertIn("#version 300 es", out.read_text())
                result = subprocess.run(["glslang", str(out)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout)

    def test_reports_shader_errors(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "bad.hlsl"
            path.write_text("float4 ps() : SV_Target { return nothing; }")
            with self.assertRaisesRegex(ValueError, "nothing"):
                translate(path, "frag", "ps")


if __name__ == "__main__":
    unittest.main()
