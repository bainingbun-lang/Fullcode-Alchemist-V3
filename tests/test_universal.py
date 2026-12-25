import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fca.analysis.diagnostics import parse
from fca.build.universal import build
from fca.languages.registry import ADAPTERS, Adapter, Plan, detect, load_adapters, step
from fca.platform.binaries import identify, matches
from fca.platform.targets import KNOWN, Target, host
from fca.platform.runner import executable
from fca.verify.matrix import classify, run_matrix

os.environ["FCA_BUILD_SLOTS"] = "4"


def project(root, files):
    for name, text in files.items():
        path = Path(root) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return Path(root)


class Targets(unittest.TestCase):
    def test_known_targets_survive_a_round_trip(self):
        for name in KNOWN:
            self.assertEqual(Target.parse(str(Target.parse(name))), Target.parse(name))

    def test_dialects_name_the_same_target(self):
        for spelling in ("x86_64-pc-windows-gnu", "x86_64-w64-mingw32", "windows/amd64", "win64"):
            self.assertEqual(str(Target.parse(spelling)), "x86_64-windows-gnu")
        target = Target.parse("linux/arm64")
        self.assertEqual((target.zig, target.rust, target.go["GOARCH"], target.dotnet),
                         ("aarch64-linux-musl", "aarch64-unknown-linux-musl", "arm64", "linux-musl-arm64"))

    def test_unknown_words_are_rejected(self):
        for name in ("x86_64", "potato-linux", "x86_64-potato"):
            with self.assertRaises(ValueError):
                Target.parse(name)


class Diagnostics(unittest.TestCase):
    CASES = (
        ("a.c:3:5: error: expected ';'", ("a.c", 3, 5, "error", "expected ';'")),
        ("error[E0308]: mismatched types\n --> src/main.rs:4:9", ("src/main.rs", 4, 9, "error", "mismatched types")),
        ("App.cs(7,12): error CS1002: ; expected", ("App.cs", 7, 12, "error", "; expected")),
        ("Main.java:9: error: cannot find symbol", ("Main.java", 9, 0, "error", "cannot find symbol")),
        ("PHP Parse error:  syntax error, unexpected end of file in a.php on line 6",
         ("a.php", 6, 0, "error", "syntax error, unexpected end of file")),
        ("luac: a.lua:2: unexpected symbol near 'x'", ("a.lua", 2, 0, "error", "unexpected symbol near 'x'")),
        ("CMake Error at CMakeLists.txt:4 (find_package):\n  Could not find Foo", ("CMakeLists.txt", 4, 0, "error", "Could not find Foo")),
        ("./main.go:5:2: undefined: x", ("main.go", 5, 2, "error", "undefined: x")),
        ("a.cpp:1:2: warning: unused", ("a.cpp", 1, 2, "warning", "unused")),
        ("  File \"a.py\", line 3\n    x = (\n        ^\nSyntaxError: '(' was never closed", ("a.py", 3, 0, "error", "SyntaxError: '(' was never closed")),
    )

    def test_each_tool_gives_the_same_shape(self):
        for output, expected in self.CASES:
            with self.subTest(output=output):
                found = parse(output)
                self.assertEqual([(item.file, item.line, item.column, item.severity, item.message) for item in found], [expected])


class Detection(unittest.TestCase):
    def test_build_systems_in_one_folder_are_alternatives_and_other_languages_stay_apart(self):
        with tempfile.TemporaryDirectory() as temp:
            groups = detect(project(temp, {
                "CMakeLists.txt": "project(a C)\nadd_executable(a main.c)\n", "Makefile": "a: main.c\n",
                "main.c": "int main(void) { return 0; }\n", "tools/gen.lua": "print(1)\n",
                "node_modules/x/index.js": "x\n"}))
        names = [{unit.adapter for unit in group} for group in groups]
        self.assertIn({"cmake", "make"}, names)
        self.assertIn({"lua"}, names)
        self.assertFalse(any("javascript" in item for item in names))

    def test_a_plugin_folder_adds_an_adapter(self):
        with tempfile.TemporaryDirectory() as temp:
            project(temp, {"toy.py": "from fca.languages.registry import Adapter, register\n"
                                     "register(Adapter('toy', 'build-system', (), (), markers=('toy.cfg',)))\n",
                           "app/toy.cfg": ""})
            try:
                load_adapters([temp])
                self.assertEqual(detect(Path(temp) / "app")[0][0].adapter, "toy")
            finally:
                ADAPTERS.pop("toy", None)


class Builds(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        load_adapters()

    def tearDown(self):
        ADAPTERS.pop("fake", None)
        self.temp.cleanup()

    def fake(self, *plans, trusted=False):
        ADAPTERS["fake"] = Adapter("fake", "build-system", (), plans, markers=("fake.cfg",), runs_project_code=trusted)
        project(self.root / "src", {"fake.cfg": "one"})
        return self.root / "src", self.root / "out"

    def test_falls_back_and_then_uses_the_cache_until_the_source_changes(self):
        def broken(context, unit):
            return Plan("broken", (step("sh", "-c", "echo 'a.c:1:2: error: no'; exit 3"),), ("x",))

        def works(context, unit):
            return Plan("works", (step("sh", "-c", f"cp fake.cfg {context.out}/result"),), (f"{context.out}/result",))

        source, output = self.fake(broken, works)
        first = build(source, output)["results"][0]
        self.assertEqual((first["status"], first["plan"]), ("built", "works"))
        self.assertEqual(first["attempts"][0]["diagnostics"][0]["message"], "no")
        self.assertEqual(build(source, output)["results"][0]["status"], "cached")
        (source / "fake.cfg").write_text("other")
        self.assertEqual(build(source, output)["results"][0]["status"], "built")
        self.assertEqual([path.name for path in source.iterdir()], ["fake.cfg"])

    def test_project_scripts_need_trust(self):
        source, output = self.fake(trusted=True)
        self.assertEqual(build(source, output)["results"][0]["status"], "untrusted")

    def test_languages_that_run_code_while_compiling_need_trust(self):
        source = project(self.root / "lisp", {"main.lisp": "(defun main () 1)\n"})
        self.assertEqual(build(source, self.root / "out")["results"][0]["status"], "untrusted")

    def test_a_binary_for_another_machine_is_a_failure(self):
        def native(context, unit):
            return Plan("native", (step("cp", shutil.which("env"), context.out / "tool"),), (str(context.out / "tool"),))

        source, output = self.fake(native)
        result = build(source, output, ("s390x-linux-musl",))["results"][0]
        self.assertEqual(result["status"], "failed")
        self.assertIn("instead of s390x-linux-musl", result["attempts"][0]["reason"])

    def test_links_that_leave_the_project_are_skipped_and_reported(self):
        def works(context, unit):
            return Plan("works", (step("cp", "fake.cfg", context.out / "result"),), (str(context.out / "result"),))

        source, output = self.fake(works)
        project(self.root, {"secret": "x"})
        (source / "link").symlink_to(self.root / "secret")
        report = build(source, output)
        self.assertEqual((report["skipped_links"], report["results"][0]["status"]), (["link"], "built"))
        self.assertFalse((output / "work" / str(host()) / "link").exists())

    def test_output_inside_the_source_is_rejected(self):
        source, _ = self.fake()
        with self.assertRaises(ValueError):
            build(source, source / "out")


class Cancel(unittest.TestCase):
    def test_stopping_fca_stops_the_build(self):
        with tempfile.TemporaryDirectory() as temp:
            root = project(temp, {"src/Makefile": "all:\n\tsleep 61.7\n"})
            process = subprocess.Popen([sys.executable, "-m", "fca", "build", str(root / "src"), "--output", str(root / "out"),
                                        "--trust"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            def sleeping():
                listing = subprocess.run(["ps", "-eo", "args"], text=True, capture_output=True).stdout
                return any(line.strip() == "sleep 61.7" for line in listing.splitlines())

            deadline = time.monotonic() + 90
            while not sleeping() and time.monotonic() < deadline and process.poll() is None:
                time.sleep(0.2)
            self.assertTrue(sleeping())
            process.terminate()
            process.wait(20)
            time.sleep(0.3)
            self.assertFalse(sleeping())


class Shebang(unittest.TestCase):
    def test_a_missing_interpreter_is_looked_up_by_name(self):
        with tempfile.TemporaryDirectory() as temp:
            script = project(temp, {"tool": "#!/no/such/bin/env sh\necho hi\n"}) / "tool"
            script.chmod(0o755)
            self.assertEqual(executable([str(script), "x"]), [shutil.which("sh"), str(script), "x"])
            self.assertEqual(executable(["sh", "-c", "true"]), ["sh", "-c", "true"])


class Evidence(unittest.TestCase):
    def test_only_the_expected_output_counts_as_verified(self):
        base = {"status": "built"}
        self.assertEqual(classify(base, "x"), "compilado")
        self.assertEqual(classify({**base, "run": {"status": "passed", "stdout": "x\n"}}, "x"), "verificado")
        self.assertEqual(classify({**base, "run": {"status": "passed", "stdout": "y\n"}}, "x"), "fallo")
        self.assertEqual(classify({"status": "unavailable"}, "x"), "sin herramienta")

    def test_the_shell_is_a_host_binary(self):
        info = identify(Path(shutil.which("env")).resolve())
        self.assertTrue(matches(info, host()))
        self.assertFalse(matches(info, Target.parse("windows")))

    def test_an_android_program_is_not_a_linux_program(self):
        info = {"format": "ELF", "arch": "aarch64", "interpreter": "/system/bin/linker64"}
        self.assertTrue(matches(info, Target.parse("aarch64-android")))
        self.assertFalse(matches(info, Target.parse("aarch64-linux-gnu")))

    def test_another_adapter_winning_is_not_a_verification(self):
        with tempfile.TemporaryDirectory() as temp, patch("fca.verify.matrix.build") as fake:
            fake.return_value = {"results": [{"status": "built", "adapter": "npm", "target": "aarch64-android", "artifacts": [],
                                              "run": {"status": "passed", "stdout": "fca bun 42\n"},
                                              "attempts": [{"adapter": "bun", "status": "failed", "reason": "exit code 1"}]}]}
            row = run_matrix(Path(temp), Path(temp), Path(temp) / "record.json", [("bun", "host")])[0]
        self.assertEqual((row["level"], row["reason"]), ("alternativa", "exit code 1"))
