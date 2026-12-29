from fca.analysis.logcat import diagnose, repair_assets
from fca.cli.main import main


def test_diagnosis(tmp_path, capsys):
    log = tmp_path / "log"
    log.write_text("private FATAL EXCEPTION: main\nUnsatisfiedLinkError: dlopen failed\nANR in example\n")
    assert main(["diagnose", str(log)]) == 0
    assert "private" not in capsys.readouterr().out
    assert diagnose(log)["signals"] == {"java-crash": 1, "native-library": 1, "unresponsive": 1}


def test_asset_case(tmp_path):
    game = tmp_path / "game"
    assets = game / "Images"
    assets.mkdir(parents=True)
    (assets / "ball.png").write_bytes(b"image")
    (assets / "a.png").touch()
    (assets / "A.png").touch()
    (game / "link").symlink_to(tmp_path)
    (tmp_path / "secret.png").touch()
    log = tmp_path / "log"
    names = ["images/Ball.PNG", "../secret.png", "/a.png", "link/SECRET.png", "Images/a.PNG",
             "key.py", ".env/file.png", "images/Ball.PNG"]
    log.write_text("".join(f"FileNotFoundError: [Errno 2] No such file or directory: '{s}'\n" for s in names))
    assert repair_assets(game, log) == ["images/Ball.PNG"]
    assert (game / "images/Ball.PNG").read_bytes() == b"image"
    assert not (tmp_path / "SECRET.png").exists()
    assert repair_assets(game, log) == []


def test_repair_cli(tmp_path):
    from unittest.mock import patch
    log = tmp_path / "log"
    log.touch()
    with patch("fca.cli.apk.choose", return_value="pygame"), patch("fca.cli.apk.pythonapk.package") as build:
        assert main(["apk", str(tmp_path), "--repair-log", str(log)]) == 0
    assert build.call_args.kwargs["repair_log"] == log


def test_pygame_missing_file(tmp_path):
    log = tmp_path / "log"
    log.write_text("FileNotFoundError: No file 'ICON.PNG' found in working directory '/tmp'\n"
                   + "FileNotFoundError: No file '" + "雪" * 100 + ".png' found in working directory '/tmp'\n")
    assert diagnose(log)["missing_assets"] == ["ICON.PNG"]
