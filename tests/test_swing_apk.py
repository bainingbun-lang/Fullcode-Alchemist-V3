import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from fca.cli.apk import choose
from fca.engine import swing
from fca.engines import find_android_jar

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

PROBE = """import java.awt.*;
import java.io.*;
import javax.sound.sampled.*;
import javax.swing.*;

public class Probe {
    public static void main(String[] args) throws Exception {
        Clip clip = AudioSystem.getClip();
        clip.open(AudioSystem.getAudioInputStream(new File("a.wav")));
        ((FloatControl) clip.getControl(FloatControl.Type.MASTER_GAIN)).setValue(-6f);
        ((BooleanControl) clip.getControl(BooleanControl.Type.MUTE)).setValue(false);
        clip.addLineListener(e -> { if (e.getType() == LineEvent.Type.STOP) clip.close(); });
        clip.loop(Clip.LOOP_CONTINUOUSLY);
        AudioFormat format = new AudioFormat(44100, 16, 2, true, false);
        SourceDataLine line = (SourceDataLine) AudioSystem.getLine(new DataLine.Info(SourceDataLine.class, format));
        line.open(format);
        line.start();
        line.write(new byte[4], 0, 4);
        line.drain();
        MenuBar bar = new MenuBar();
        Menu menu = new Menu("Game");
        menu.add(new MenuItem("New", new MenuShortcut(78)));
        menu.add(new CheckboxMenuItem("Sound", true));
        menu.addSeparator();
        bar.add(menu);
        JFrame frame = new JFrame();
        frame.setMenuBar(bar);
        Font font = Font.createFont(Font.TRUETYPE_FONT, new File("a.ttf")).deriveFont(20f);
        GraphicsEnvironment.getLocalGraphicsEnvironment().registerFont(font);
        try (FileWriter out = new FileWriter("score.txt", true); InputStream in = new FileInputStream(new File("a.wav"));
             RandomAccessFile data = new RandomAccessFile("data", "rw"); FileReader read = new FileReader("score.txt")) {
            new FileOutputStream(new File(new File("saves"), "one")).close();
        }
    }
}
"""


FILES_PROBE = """package fca.desktop;
public class Probe {
    public static void main(String[] args) throws Exception {
        java.io.File files = new java.io.File(args[0]);
        Env.init(files);
        Disk.unpack(files);
        System.out.print(new String(Env.open(Disk.file("only.txt").getPath()).readAllBytes()));
    }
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

    def test_relative_files_are_opened_in_the_private_folder(self):
        text = ('class A { void f() throws Exception { new FileInputStream("res/a"); new java.io.File("b", "c"); '
                'new Scanner(new File("d")); new File("e") { }; String s = "new File("; } }')
        renamed = swing.rewrite(text, swing._IGNORED.sub(swing._blank, text))
        self.assertIn('fca.desktop.Disk.input("res/a")', renamed)
        self.assertIn('fca.desktop.Disk.file("b", "c")', renamed)
        self.assertIn('new Scanner(fca.desktop.Disk.file("d"))', renamed)
        self.assertIn('new File("e") { }', renamed)
        self.assertIn('"new File("', renamed)
        self.assertEqual(swing.rewrite("new File(1)", "new File(1)", frozenset({"File"})), "new File(1)")

    def test_sampled_sound_is_renamed_and_midi_is_not(self):
        text = ("import javax.sound.sampled.*;\nimport javax.sound.midi.Sequencer;\n"
                "class A { javax.sound.sampled.Clip clip; }")
        renamed = swing.rewrite(text, text)
        self.assertIn("import fca.sound.sampled.*;", renamed)
        self.assertIn("fca.sound.sampled.Clip clip", renamed)
        self.assertIn("import javax.sound.midi.Sequencer;", renamed)

    @unittest.skipUnless(find_android_jar() and shutil.which("javac"), "needs javac and android.jar")
    def test_the_runtime_compiles_sound_menus_and_fonts(self):
        source = self.project({"Probe.java": PROBE})
        work = Path(tempfile.mkdtemp(dir=self.temp.name))
        swing.prepare(source, work)
        built = subprocess.run(
            ["javac", "-proc:none", "-nowarn", "--release", "17", "--limit-modules", "java.base,java.logging,java.sql,java.xml",
             "-classpath", find_android_jar(), "-d", work / "classes", *work.rglob("*.java")],
            capture_output=True, text=True)
        self.assertEqual(built.returncode, 0, built.stderr)

    @unittest.skipUnless(shutil.which("javac") and shutil.which("java"), "needs a JDK")
    def test_unpacked_resources_are_found_updated_and_saves_are_kept(self):
        source = self.project({"Probe.java": FILES_PROBE, "res/a.txt": "one", "res/save.txt": "new game"})
        work = Path(tempfile.mkdtemp(dir=self.temp.name))
        runtime = Path(swing.__file__).with_name("swingrt") / "fca" / "desktop"
        classes, private = work / "classes", work / "files"
        private.mkdir()
        subprocess.run(["javac", "-d", classes, runtime / "Env.java", runtime / "Disk.java", source / "Probe.java"],
                       check=True, capture_output=True)

        def launch(version):
            packed = {name: source / name for name in ("res/a.txt", "res/save.txt")}
            (source / "res/a.txt").write_text(version)
            (classes / "res").mkdir(exist_ok=True)
            for name, path in packed.items():
                shutil.copy(path, classes / name)
            (classes / "fca-files.txt").write_bytes(swing.file_index(source, packed))
            (classes / "only.txt").write_text("classpath")
            return subprocess.run(["java", "-cp", classes, "fca.desktop.Probe", private],
                                  check=True, capture_output=True, text=True).stdout

        self.assertEqual(launch("one"), "classpath")
        (private / "res/save.txt").write_text("level 7")
        launch("two")
        self.assertEqual((private / "res/a.txt").read_text(), "two")
        self.assertEqual((private / "res/save.txt").read_text(), "level 7")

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

    def test_a_package_that_reaches_above_the_project_packs_nothing_outside(self):
        outer = self.project({"private.txt": "p", "proj/Game.java": GAME.replace("package game;", "package OUTER.proj;"),
                              "proj/a.png": "x", "proj/.env": "k"})
        root = outer / "proj"
        (root / "Game.java").write_text(GAME.replace("package game;", f"package {outer.name}.proj;"))
        packed = swing.resources(root, swing.sources(root))
        self.assertTrue(all(path.is_relative_to(root) for path in packed.values()))
        self.assertIn(f"{outer.name}/proj/a.png", packed)
        self.assertFalse(any(name.endswith(".env") for name in packed))

    def test_a_download_from_a_web_address_asks_for_internet(self):
        code = 'class A { void f() throws Exception { new URL("https://example.org/a").openStream(); } }'
        online = self.project({"A.java": code})
        self.assertIn("android.permission.INTERNET", swing.manifest(online, ["A"], swing.sources(online)))

    def test_a_gradle_project_with_an_android_manifest_stays_gradle(self):
        source = self.project({"build.gradle": "plugins { alias(libs.plugins.agp) }", "Game.java": GAME,
                               "app/src/main/AndroidManifest.xml": "<manifest/>"})
        self.assertEqual(choose(source), "gradle")


if __name__ == "__main__":
    unittest.main()
