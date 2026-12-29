import argparse
from pathlib import Path
from unittest.mock import patch

import pytest

from fca.cli.apk import add_apk, choose, project_subdir, run_apk


def test_select_one_terminal_program(tmp_path):
    source = tmp_path / "project"
    for name in ("variant-a", "variant-b"):
        folder = source / name
        folder.mkdir(parents=True)
        (folder / "main.c").write_text("#include <curses.h>\nint main(void) {initscr();return endwin();}")
    assert choose(source) == "port"
    parser = argparse.ArgumentParser()
    add_apk(parser.add_subparsers())
    args = parser.parse_args(["apk", str(source), "--subdir", "variant-a"])
    with patch("fca.cli.apk.terminal.build", return_value="ok.apk") as build:
        assert run_apk(args) == 0
        assert build.call_args.args[0] == source / "variant-a"


def test_subdir_rejects_escapes_and_links(tmp_path):
    source = tmp_path / "src"
    source.mkdir()
    (source / "real").mkdir()
    (source / "link").symlink_to(source / "real", target_is_directory=True)
    (source / "outside").symlink_to(tmp_path, target_is_directory=True)
    (source / "file").touch()
    for invalid in (Path(".."), Path("real/../../src"), source, Path("link"), Path("outside/src"),
                    Path("missing"), Path("file")):
        with pytest.raises(ValueError, match="subdir"):
            project_subdir(source, invalid)
