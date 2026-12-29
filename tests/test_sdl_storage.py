import os
import shutil
import subprocess

import pytest

from fca.engine.sdlapk import entry_source


@pytest.mark.skipif(not shutil.which("cc"), reason="requires cc")
def test_sdl_storage_without_launcher_environment(tmp_path):
    source = tmp_path / "entry.c"
    source.write_text("#define main desktop_main\n" + entry_source() + """
#undef main
#include <stdio.h>
void SDL_SetMainReady(void) {}
const char *SDL_AndroidGetInternalStoragePath(void) { return getenv("PRIVATE_DIR"); }
int desktop_main(int argc, char **argv) {
    puts(getenv("HOME"));
    puts(getcwd(NULL, 0));
    return 0;
}
int main(int argc, char **argv) { return SDL_main(argc, argv); }
""")
    binary = tmp_path / "entry"
    subprocess.run(["cc", source, "-o", binary], check=True)
    env = dict(os.environ, PRIVATE_DIR=str(tmp_path))
    env.pop("FCA_DATA", None)
    for folder in (tmp_path, tmp_path.parent):
        output = subprocess.check_output([binary], env=env, text=True)
        assert output.splitlines() == [str(folder)] * 2
        env["FCA_DATA"] = str(tmp_path.parent)
