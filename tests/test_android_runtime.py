from subprocess import CompletedProcess
from unittest.mock import patch

import pytest

from fca.build.android import _bundle_runtime


@pytest.mark.parametrize("consumer", ["libmain.so", "libSDL2.so", "libextra.so", None])
def test_runtime_dependencies(tmp_path, consumer):
    native = tmp_path / "native"
    native.mkdir()
    for name in ("libmain.so", "libSDL2.so", "libextra.so"):
        (native / name).touch()
    runtime = "libc++_shared.so"
    (tmp_path / runtime).write_bytes(b"ndk")

    def inspect(args, **kwargs):
        needed = runtime if consumer and args[-1].endswith(consumer) else "libc.so"
        return CompletedProcess(args, 0, f"(NEEDED) Shared library: [{needed}]")

    with patch("subprocess.run", inspect):
        _bundle_runtime(native, tmp_path)
    assert (native / runtime).exists() == bool(consumer)
    if consumer:
        assert (native / runtime).read_bytes() == b"ndk"


def test_launcher_sets_translated_environment_before_main():
    from fca.build.android import _launcher_source
    java = _launcher_source("org.fca.test", "DATA")
    assert java.index('loadLibrary("SDL2")') < java.index('nativeSetenv("DATA"') < java.index("startActivity(")
