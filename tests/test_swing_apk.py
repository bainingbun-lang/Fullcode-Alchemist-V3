import re
import tempfile
import unittest
from pathlib import Path

from fca.cli.apk import choose
from fca.engine import swing

GAME = """package game;
import java.awt.event.*;
import javax.swing.*;
// import javax.swing.JTable;
public class Game extends JPanel implements KeyListener {
    String kept = "javax.swing.plaf.nimbus.NimbusLookAndFeel";
    public void keyPressed(KeyEvent e) { if (e.getKeyCode() == KeyEvent.VK_LEFT) repaint(); }
    public void keyTyped(KeyEvent e) {}
    public void keyReleased(KeyEvent e) {}
    public static void main(String[] args) { javax.swing.SwingUtilities.invokeLater(Game::new); }
}
"""


class SwingApkTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def project(self, files: dict[str, str]) -> Path:
        root = Path(tempfile.mkdtemp(dir=self.temp.name))
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text)
        return root

    def test_swing_projects_get_the_swing_route(self):
        self.assertEqual(choose(self.project({"src/game/Game.java": GAME})), "swing")
        self.assertEqual(choose(self.project({"build.gradle": "plugins { id 'application' }", "Game.java": GAME})), "swing")
        android = {"build.gradle": "plugins { id 'com.android.application' }", "Game.java": GAME}
        self.assertEqual(choose(self.project(android)), "gradle")

    def test_java_without_a_window_toolkit_or_a_main_is_not_taken(self):
        self.assertFalse(swing.detect(self.project({"A.java": "class A { public static void main(String[] a) {} }"})))
        self.assertFalse(swing.detect(self.project({"A.java": "import javax.swing.*; class A {}"})))

    def test_only_code_is_renamed(self):
        source = self.project({"src/game/Game.java": GAME})
        (path, text, code), = swing.sources(source)
        renamed = swing.rewrite(text, code)
        self.assertIn("import fca.swing.*;", renamed)
        self.assertIn("import fca.awt.event.*;", renamed)
        self.assertIn("fca.swing.SwingUtilities.invokeLater", renamed)
        self.assertIn("// import javax.swing.JTable;", renamed)
        self.assertIn('"javax.swing.plaf.nimbus.NimbusLookAndFeel"', renamed)

    def test_the_location_of_the_jar_becomes_the_private_folder(self):
        text = "class A { Object u = A.class.getProtectionDomain().getCodeSource().getLocation(); }"
        self.assertIn("u = fca.desktop.Env.codeLocation();", swing.rewrite(text, text))

    def test_controls_follow_the_keys_the_code_reads(self):
        source = self.project({"src/game/Game.java": GAME})
        self.assertEqual(swing.controls(swing.sources(source)), {"keys": [37], "typing": False, "right_click": False})
        clicks = self.project({"A.java": "class A { boolean f(E e) { return isRightMouseButton(e) || e.VK_Q > 0; } }"})
        self.assertEqual(swing.controls(swing.sources(clicks)), {"keys": [], "typing": False, "right_click": True})

    def test_resources_keep_both_classpath_and_project_paths(self):
        source = self.project({"src/game/Game.java": GAME, "src/game/res/a.png": "x", "data/level.txt": "y",
                               "build/old.png": "z", "lib/x.jar": "j"})
        names = set(swing.resources(source, swing.sources(source)))
        self.assertTrue({"game/res/a.png", "src/game/res/a.png", "data/level.txt"} <= names)
        self.assertFalse({"build/old.png", "lib/x.jar", "game/Game.java"} & names)

    def test_tests_are_left_out_and_every_main_is_listed(self):
        source = self.project({
            "a/a/One.java": "package a; import javax.swing.*; class One { public static void main(String[] s) {} }",
            "b/b/Two.java": "package b; class Two { public static void main(String[] s) {} }",
            "t/T.java": "import org.junit.Test; class T { public static void main(String[] s) {} }",
        })
        self.assertEqual(swing.entries(swing.sources(source)), ["a.One", "b.Two"])

    def test_the_same_class_twice_is_refused(self):
        one = "import javax.swing.*; class One { public static void main(String[] s) {} }"
        with self.assertRaisesRegex(ValueError, "several folders"):
            swing.entries(swing.sources(self.project({"a/One.java": one, "b/One.java": one})))

    def test_internet_is_only_asked_for_programs_that_open_sockets(self):
        plain = self.project({"src/game/Game.java": GAME})
        self.assertNotIn("uses-permission", swing.manifest(plain, ["game.Game"], swing.sources(plain)))
        online = self.project({"A.java": "class A { void f() { new Socket(); } }"})
        self.assertIn("android.permission.INTERNET", swing.manifest(online, ["A"], swing.sources(online)))

    def test_runtime_files_sit_in_the_folder_of_their_package(self):
        runtime = Path(swing.__file__).with_name("swingrt")
        files = list(runtime.rglob("*.java"))
        self.assertGreater(len(files), 100)
        for path in files:
            package = re.match(r"package ([\w.]+);", path.read_text())[1]
            self.assertEqual(path.parent.relative_to(runtime).as_posix(), package.replace(".", "/"), path.name)


if __name__ == "__main__":
    unittest.main()
