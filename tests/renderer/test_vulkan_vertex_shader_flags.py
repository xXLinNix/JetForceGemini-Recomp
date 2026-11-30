"""Project vertex shaders must be compiled for Vulkan like RT64's own.

RT64 adds -fvk-invert-y to every vertex shader through DXC_VS_OPTS, but its
build_shader_spirv_impl helper does not. Project shaders that write D3D-style
clip space therefore have to pass the flag themselves, or their Vulkan output
is mirrored vertically. See docs/development/issues/vulkan-enhanced-shadow-flip.md.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CMAKE = ROOT / "cmake"


class VulkanVertexShaderFlagTests(unittest.TestCase):
    def shader_build_files(self):
        return [p for p in sorted(CMAKE.rglob("*.cmake"))
                if "build_shader_spirv_impl(" in p.read_text(encoding="utf-8")]

    def test_vertex_shader_files_set_invert_y(self):
        checked = 0
        for path in self.shader_build_files():
            text = path.read_text(encoding="utf-8")
            if "vs_6_3" not in text:
                continue
            checked += 1
            with self.subTest(path=path.name):
                self.assertRegex(text, r"set\(spirv_vertex_opts -fvk-invert-y\)")
                calls = re.findall(r"build_shader_spirv_impl\([^\n]*\)", text)
                self.assertTrue(calls)
                for call in calls:
                    # A literal pixel/compute profile never needs the flag;
                    # a variable or vertex profile might.
                    if re.search(r"-T (ps|cs)_\d", call):
                        continue
                    self.assertIn("${spirv_vertex_opts}", call)
        # Enhanced shadows and the rain/reticle brush both have vertex shaders.
        self.assertGreaterEqual(checked, 2)

    def test_flag_is_reset_for_each_shader(self):
        # A stale value would apply -fvk-invert-y to a pixel shader.
        for path in self.shader_build_files():
            text = path.read_text(encoding="utf-8")
            if "spirv_vertex_opts" not in text:
                continue
            with self.subTest(path=path.name):
                self.assertIn("set(spirv_vertex_opts)", text)


if __name__ == "__main__":
    unittest.main()
