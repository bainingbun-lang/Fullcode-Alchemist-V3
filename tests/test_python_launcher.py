from fca.engines.pygame import candidates


def test_root_wrapper_imports_nested_graphics_module(tmp_path):
    pkg = tmp_path / "viewer"
    pkg.mkdir()
    (pkg / "__init__.py").touch()
    (pkg / "main.py").write_text("from . import config\nimport pyglet\ndef main(): pyglet.app.run()")
    (tmp_path / "viewer.py").write_text("from viewer.main import main\nif __name__ == '__main__': main()")
    (tmp_path / "admin.py").write_text("if __name__ == '__main__': print(1)")
    assert candidates(tmp_path, "pyglet") == ["viewer.py"]


def test_root_main_is_a_script(tmp_path):
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "main.py").write_text("import pygame")
    for statement in ("from pkg import main", "import pkg.main"):
        (tmp_path / "__main__.py").write_text(statement + "\nif __name__ == '__main__': pass")
        assert candidates(tmp_path) == ["__main__.py"]


def test_package_entry_precedes_auxiliary_importer(tmp_path):
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "__main__.py").write_text("from .view import start\nstart()")
    (pkg / "view.py").write_text("import pygame\ndef start(): pygame.init()")
    (tmp_path / "inspect_assets.py").write_text("from pkg.view import start\nif __name__ == '__main__': print(start)")
    assert candidates(tmp_path) == ["-m pkg"]
