import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from fca.languages.registry import detect

HEADER = Path(__file__).resolve().parents[1] / "fca/engine/compat/fca_libc.h"


def project(root: Path, files: dict) -> Path:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    return root


class DetectionTests(unittest.TestCase):
    def adapters(self, files):
        with tempfile.TemporaryDirectory() as temp:
            return sorted(group[0].adapter for group in detect(project(Path(temp), files)))

    def test_helper_scripts_and_a_bare_swift_manifest_are_not_projects(self):
        self.assertEqual(self.adapters({"CMakeLists.txt": "project(a C)", "a.c": "int main(void){return 0;}",
                                        "tests/run.py": "if __name__ == '__main__':\n    pass\n",
                                        "scripts/check.sh": "#!/bin/sh\n", "Package.swift": "// manifest"}), ["cmake"])

    def test_scripts_alone_are_still_detected(self):
        self.assertEqual(self.adapters({"main.py": "if __name__ == '__main__':\n    pass\n"}).__len__(), 1)


@unittest.skipUnless(shutil.which("clang") and shutil.which("getprop"), "needs clang on Android")
class StrverscmpTests(unittest.TestCase):
    def test_orders_like_the_manual_page(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "t.c"
            source.write_text("""int main(void) {
                const char *v[] = {"000", "00", "01", "010", "09", "0", "1", "9", "10", "a9", "a10"};
                for (int i = 0; i + 1 < 11; i++)
                    if (!(strverscmp(v[i], v[i + 1]) < 0 && strverscmp(v[i + 1], v[i]) > 0)) return i + 1;
                return strverscmp("x1", "x1") != 0;
            }""")
            subprocess.run(["clang", "-include", str(HEADER), str(source), "-o", str(source.with_suffix(""))], check=True)
            self.assertEqual(subprocess.run([str(source.with_suffix(""))]).returncode, 0)


if __name__ == "__main__":
    unittest.main()
