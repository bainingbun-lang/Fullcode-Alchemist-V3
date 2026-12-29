import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from fca.engine import sdlapk

_PROGRAM = r"""
#include <assert.h>
#include <malloc.h>
#include <stdint.h>
#include <stdlib.h>
int main(void)
{
    size_t big = 480000 * 4;
    char *a = malloc(big), *b = calloc(480000, 4), *c = realloc(malloc(16), big);
    assert(a && b && c);
    assert(malloc_usable_size(a) >= big + 4096);
    assert(malloc_usable_size(b) >= big + 4096);
    assert(malloc_usable_size(c) >= big + 4096);
    assert(b[big - 1] == 0 && b[big] == 0);
    assert(!calloc(SIZE_MAX / 2, 4));
    assert(!malloc(SIZE_MAX - 8));
    free(a); free(b); free(c);
    return 0;
}
"""


class SlackTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("cc"), "needs a C compiler")
    def test_large_blocks_get_room_behind_them(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "slack.c").write_text(sdlapk._SLACK)
            (root / "program.c").write_text(_PROGRAM)
            stubs = "#include <stdlib.h>\nvoid *_Znwm(size_t s) { return malloc(s); }\nvoid *_Znam(size_t s) { return malloc(s); }\n"
            (root / "cxx.c").write_text(stubs)
            subprocess.run(["cc", "-fno-builtin", "program.c", "slack.c", "cxx.c", "-o", "program",
                            *sdlapk._SLACK_WRAPS], cwd=root, check=True)
            subprocess.run([root / "program"], check=True, timeout=10)


if __name__ == "__main__":
    unittest.main()
