import tempfile
import unittest
from pathlib import Path

from fca.analysis.detect import analyze_project
from fca.analysis.programs import choose_programs
from fca.engine import sdlproject, terminal
from fca.engine.pythonapk import module_entry


def write(root: Path, files: dict) -> Path:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return root


def chosen(root: Path, program=None) -> list[str]:
    report = analyze_project(root, port=True)
    targets = [t for t in report["targets"] if t["type"] == "executable" and t["sources"]]
    return sorted(t["name"] for t in choose_programs(root, targets, program))


def target(name, *sources, **extra):
    return {"name": name, "sources": list(sources), **extra}


class ChoiceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def names(self, targets, **options):
        return sorted(t["name"] for t in choose_programs(self.root, targets, **options))

    def test_tests_go_before_examples_and_several_examples_stay_listed(self):
        targets = [target("load_image", "examples/load_image.c"), target("play_music", "examples/play_music.c"),
                   target("library-test", "test/library-test.c")]
        self.assertEqual(self.names(targets), ["load_image", "play_music"])

    def test_the_only_program_is_kept_even_when_it_looks_auxiliary(self):
        self.assertEqual(self.names([target("demo", "examples/demo.c")]), ["demo"])

    def test_folder_or_project_name_decides_between_equals(self):
        targets = [target("chess", "a.c"), target("helper", "b.c")]
        self.assertEqual(self.names(targets, project="Chess"), ["chess"])
        self.assertEqual(self.names(targets, project="other"), ["chess", "helper"])

    def test_program_matches_the_name_or_the_file_name(self):
        targets = [target("build/emu", "a.c"), target("build/bench", "b.c")]
        self.assertEqual(self.names(targets, program="bench"), ["build/bench"])
        self.assertEqual(self.names(targets, program="build/emu"), ["build/emu"])
        self.assertEqual(self.names(targets, program="nothing"), [])

    def test_make_default_goal_leaves_out_programs_it_does_not_build(self):
        write(self.root, {
            "Makefile": "BIN = board\nall: $(BIN)\nboard: board.o\n\t$(CC) $^ -o $@\n"
                        "engine: engine.o\n\t$(CC) $^ -o $@\n%.o: %.c\n\t$(CC) -c $< -o $@\n",
            "board.c": "int main(void) { return 0; }\n",
            "engine.c": "int main(void) { return 0; }\n",
        })
        self.assertEqual(chosen(self.root), ["board"])
        self.assertEqual(chosen(self.root, "engine"), ["engine"])

    def test_default_goal_written_as_a_relative_path(self):
        link = "\t$(CC) $^ -o $@\n"
        write(self.root, {"Makefile": "./game: game.o\n" + link + "editor: editor.o\n" + link,
                          "game.c": "int main(void) { return 0; }\n", "editor.c": "int main(void) { return 0; }\n"})
        self.assertEqual(chosen(self.root), ["./game"])

    def test_rules_behind_a_condition_leave_the_choice_to_the_user(self):
        link = "\t$(CC) $^ -o $@\n"
        write(self.root, {"Makefile": "ifdef EDITOR\nall: editor\nendif\ngame: game.o\n" + link + "editor: editor.o\n" + link,
                          "game.c": "int main(void) { return 0; }\n", "editor.c": "int main(void) { return 0; }\n"})
        self.assertEqual(chosen(self.root), ["editor", "game"])

    def test_bench_built_by_default_does_not_hide_the_app(self):
        write(self.root, {
            "Makefile": "OUT ?= build\nBIN = $(OUT)/emu $(OUT)/bench\nall: $(BIN)\n"
                        "$(OUT)/%.o: %.c\n\t$(CC) -c $< -o $@\n$(OUT)/emu: $(OUT)/main.o\n\t$(CC) -o $@ $^\n"
                        "$(OUT)/bench: bench.c\n\t$(CC) -o $@ bench.c\n",
            "main.c": "#include <SDL.h>\nint main(int c, char **v) { SDL_Init(0); return 0; }\n",
            "bench.c": "int main(void) { return 0; }\n",
        })
        self.assertEqual(chosen(self.root), ["build/emu"])
        described = sdlproject.describe(self.root)
        self.assertEqual(described["sources"], ["main.c"])
        self.assertIn("build/bench", described["note"])
        self.assertIsNone(sdlproject.describe(self.root, "emu")["note"])

    def test_terminal_game_with_a_second_program_builds_without_its_main(self):
        write(self.root, {
            "Makefile": "all: game\ngame: src/game.o\n\t$(CC) $^ -o $@\nserver: src/server.o\n\t$(CC) $^ -o $@\n"
                        "src/%.o: src/%.c\n\t$(CC) -c $< -o $@\n",
            "src/game.c": "#include <ncurses.h>\nint main(void) { initscr(); return 0; }\n",
            "src/server.c": "int main(void) { return 0; }\n",
        })
        self.assertTrue(terminal.matches(self.root))
        self.assertEqual(terminal.other_programs(self.root), {Path("src/server.c")})
        self.assertFalse(terminal.matches(self.root, "server") and not terminal.other_programs(self.root, "server"))

    def test_a_main_no_build_file_lists_keeps_the_terminal_route_undecided(self):
        game = "#include <ncurses.h>\nint main(void) { initscr(); return 0; }\n"
        rule = "game: main.o\n\t$(CC) $^ -o $@\n%.o: %.c\n\t$(CC) -c $< -o $@\n"
        write(self.root, {"a/Makefile": rule, "a/main.c": game, "b/Makefile": rule, "b/main.c": game})
        self.assertEqual(terminal.other_programs(self.root), set())
        self.assertFalse(terminal.matches(self.root))

    def test_visual_studio_sources_above_the_project_stay_inside_the_root(self):
        project = ('<Project xmlns="http://schemas.microsoft.com/developer/msbuild/2003">'
                   '<PropertyGroup><ConfigurationType>Application</ConfigurationType></PropertyGroup><ItemGroup>'
                   '<ClCompile Include="..\\..\\src\\main.cpp"/><ClCompile Include="..\\..\\..\\outside.cpp"/>'
                   '<ClCompile Include="C:\\abs.cpp"/></ItemGroup></Project>')
        root = write(self.root / "repo", {"build/vs/app.vcxproj": project, "src/main.cpp": "int main(){}\n"})
        (self.root / "outside.cpp").write_text("int x;\n")
        found = analyze_project(root, port=True)["targets"]
        self.assertEqual([t["sources"] for t in found], [["src/main.cpp"]])


class PackageEntryTests(unittest.TestCase):
    def test_package_init_with_relative_imports_runs_as_a_module(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = write(Path(temporary), {"a/game/__init__.py": "from .board import Board\n",
                                           "a/plain/__init__.py": "import board\n"})
            self.assertEqual(module_entry(root, "a/game/__init__.py"), "-m a.game.__init__")
            self.assertEqual(module_entry(root, "a/plain/__init__.py"), "a/plain/__init__.py")
            self.assertEqual(module_entry(root, "main.py"), "main.py")


if __name__ == "__main__":
    unittest.main()
