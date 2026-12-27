import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from fca.engine import ndk
from fca.engine.abi import ARM32


class EnsureAbiTests(unittest.TestCase):
    def test_takes_the_32_bit_files_and_fixes_the_header(self):
        root = "android-ndk-r26d/toolchains/llvm/prebuilt/linux-x86_64/"
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as package:
            for name in ("libc++_shared.so", "libc++_static.a", "libc++abi.a", "24/libc.so"):
                package.writestr(f"{root}sysroot/usr/lib/{ARM32.triple}/{name}", name)
            for name in ("libunwind.a", "libatomic.a"):
                package.writestr(f"{root}lib/clang/17/lib/linux/arm/{name}", name)
            for name in ("cpu-features.c", "cpu-features.h"):
                package.writestr(f"android-ndk-r26d/sources/android/cpufeatures/{name}", name)
        with tempfile.TemporaryDirectory() as temp:
            sysroot = Path(temp) / "sysroot"
            header = sysroot / "usr/include/android/hardware_buffer.h"
            header.parent.mkdir(parents=True)
            header.write_text("FRONT = 1UL << 32,\n")
            ndk.ensure_abi(sysroot, 24, ARM32, archive)
            self.assertTrue((sysroot / f"usr/lib/{ARM32.triple}/24/libc.so").is_file())
            self.assertTrue((Path(temp) / "sources/android/cpufeatures/cpu-features.c").is_file())
            self.assertTrue((Path(temp) / "lib/clang/17/lib/linux/arm/libunwind.a").is_file())
            self.assertEqual(header.read_text(), "FRONT = 1ULL << 32,\n")


if __name__ == "__main__":
    unittest.main()
