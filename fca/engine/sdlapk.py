from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

from fca.build.android import _LAUNCHER_TEMPLATE, _manifest_xml, _stdio_log_source
from fca.analysis.networking import detect_networking
from fca.engine import qtapk, sdlproject

# the activity loads libmain.so and calls SDL_main; desktop programs read their data from the current folder
# SDL cannot open a folder picker on Android, so the launcher asks for the game's folder and copies it in
_IMPORT = """
    private boolean imported() {
        return new File(getFilesDir(), "fca-import.listo").isFile();
    }

    private void pick() {
        status.setText("Elige la carpeta del juego (la que tiene @MARKER@)");
        startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), 1);
    }

    @Override protected void onActivityResult(int request, int result, final Intent data) {
        if (result != RESULT_OK || data == null) { finish(); return; }
        status.setText("Copiando el juego...");
        new Thread(() -> {
            try {
                File root = new File(getFilesDir(), "fca-data");
                android.net.Uri tree = data.getData();
                String id = android.provider.DocumentsContract.getTreeDocumentId(tree);
                if (holdsMarker(tree, id)) {
                    copyTree(tree, id, root);
                    write(new File(getFilesDir(), "fca-import.listo"), "@MARKER@");
                }
                prepare();
            } catch (Exception error) {
                runOnUiThread(() -> status.setText("No se pudo copiar el juego: " + error));
            }
        }).start();
    }

    private android.database.Cursor list(android.net.Uri tree, String id) throws IOException {
        String[] columns = {"document_id", "_display_name", "mime_type"};
        android.net.Uri children = android.provider.DocumentsContract.buildChildDocumentsUriUsingTree(tree, id);
        android.database.Cursor cursor = getContentResolver().query(children, columns, null, null, null);
        if (cursor == null) throw new IOException("no se puede leer la carpeta");
        return cursor;
    }

    private boolean holdsMarker(android.net.Uri tree, String id) throws IOException {
        try (android.database.Cursor cursor = list(tree, id)) {
            while (cursor.moveToNext())
                if (cursor.getString(1).equalsIgnoreCase("@MARKER@")
                        && !android.provider.DocumentsContract.Document.MIME_TYPE_DIR.equals(cursor.getString(2)))
                    return true;
        }
        return false;
    }

    private void copyTree(android.net.Uri tree, String id, File target) throws IOException {
        target.mkdirs();
        try (android.database.Cursor cursor = list(tree, id)) {
            while (cursor.moveToNext()) {
                String name = cursor.getString(1);
                if (name.contains("/") || name.equals("..")) continue;
                File file = new File(target, name);
                if (android.provider.DocumentsContract.Document.MIME_TYPE_DIR.equals(cursor.getString(2))) {
                    copyTree(tree, cursor.getString(0), file);
                    continue;
                }
                android.net.Uri uri = android.provider.DocumentsContract.buildDocumentUriUsingTree(tree, cursor.getString(0));
                try (InputStream in = getContentResolver().openInputStream(uri); OutputStream out = new FileOutputStream(file)) {
                    byte[] buffer = new byte[65536];
                    for (int n; (n = in.read(buffer)) > 0; ) out.write(buffer, 0, n);
                }
            }
        }
    }
"""


_IMMERSIVE = ("        getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_FULLSCREEN);\n"
              "        new android.os.Handler().post(() -> getWindow().getDecorView().setSystemUiVisibility(5894));\n")


def launcher_source(package: str, marker: str | None = None, sdl: str = "SDL2") -> str:
    text = _LAUNCHER_TEMPLATE.replace("@PACKAGE@", package).replace("@ENV@", "FCA_DATA")
    text = text.replace('System.loadLibrary("SDL2")', f'System.loadLibrary("{sdl}")')
    if marker:
        text = _with_import(text, marker)
    # SDL reads a relative path from the app's files folder, not from the current one, so the game starts there
    return text.replace('new File(getFilesDir(), "fca-data")', "getFilesDir()")


def _with_import(text: str, marker: str) -> str:
    if not re.fullmatch(r"[\w .()-]+", marker):
        raise ValueError(f"--import-data takes a file name, not {marker!r}")
    start = "    private void prepare() {"
    ready = "            Os.setenv("
    if start not in text or ready not in text:
        raise ValueError("the launcher template changed: --import-data no longer applies")
    text = text.replace(start, _IMPORT.replace("@MARKER@", marker) + "\n" + start, 1)
    return text.replace(ready, "            if (!imported()) {\n                runOnUiThread(() -> pick());\n"
                                "                return;\n            }\n" + ready, 1)


def _c_string(text: str) -> str:
    if "\0" in text:
        raise ValueError("--env values cannot hold a NUL")
    return '"' + "".join(chr(byte) if 32 <= byte < 127 and chr(byte) not in '"\\?' else f"\\{byte:03o}"
                         for byte in text.encode()) + '"'


def entry_source(env: tuple[str, ...] = (), function: str = "SDL_main") -> str:
    lines = ""
    for item in env:
        name, separator, value = item.partition("=")
        if not separator or not re.fullmatch(r"[A-Za-z_]\w*", name):
            raise ValueError(f"--env takes NAME=VALUE, not {item!r}")
        lines += f"    setenv({_c_string(name)}, {_c_string(value)}, 1);\n"
    source = _ENTRY.replace("    return main(argc, argv);", lines + "    return main(argc, argv);")
    if function != "SDL_main":
        source = (source.replace("int main(int, char **);",
                                 "int main(int, char **) __attribute__((weak));\n"
                                 "int SDL_main(int, char **) __attribute__((weak));")
                  .replace("int SDL_main(int argc, char **argv)", f"int {function}(int argc, char **argv)")
                  .replace("return main(argc, argv);", "return SDL_main ? SDL_main(argc, argv) : main(argc, argv);"))
    return source


_ENTRY = """#include <pwd.h>
#include <stdlib.h>
#include <unistd.h>
__attribute__((weak)) void *_Znwm(size_t size) { void *data = calloc(1, size ? size : 1); if (!data) abort(); return data; }
__attribute__((weak)) void *_Znam(size_t size) { void *data = calloc(1, size ? size : 1); if (!data) abort(); return data; }
int main(int, char **);
void SDL_SetMainReady(void);
const char *SDL_AndroidGetInternalStoragePath(void) __attribute__((weak));
__attribute__((visibility("default"))) int SDL_main(int argc, char **argv)
{
    SDL_SetMainReady();
    setenv("SDL_ACCELEROMETER_AS_JOYSTICK", "0", 0);  // tilting the phone must not steer a desktop game
    const char *data = getenv("FCA_DATA");
    if (!data && SDL_AndroidGetInternalStoragePath) data = SDL_AndroidGetInternalStoragePath();
    if (data) { setenv("HOME", data, 1); chdir(data); }
    struct passwd *account = getpwuid(getuid());
    const char *user = account && account->pw_name ? account->pw_name : "player";
    setenv("USER", user, 0);
    setenv("LOGNAME", user, 0);
    return main(argc, argv);
}
"""


_SLACK = """#include <stddef.h>
#include <stdint.h>
static size_t room(size_t size) { return size >= 65536 && size < SIZE_MAX - 4096 ? size + 4096 : size; }
void *__real_malloc(size_t);
void *__real_calloc(size_t, size_t);
void *__real_realloc(void *, size_t);
void *__real__Znwm(size_t);
void *__real__Znam(size_t);
void *__wrap_malloc(size_t size) { return __real_malloc(room(size)); }
void *__wrap_calloc(size_t count, size_t size)
{
    size_t total;
    if (__builtin_mul_overflow(count, size, &total)) return __real_calloc(count, size);
    return __real_calloc(1, room(total));
}
void *__wrap_realloc(void *data, size_t size) { return __real_realloc(data, room(size)); }
void *__wrap__Znwm(size_t size) { return __real__Znwm(room(size)); }
void *__wrap__Znam(size_t size) { return __real__Znam(room(size)); }
"""
_SLACK_WRAPS = tuple(f"-Wl,--wrap={name}" for name in ("malloc", "calloc", "realloc", "_Znwm", "_Znam"))


# desktop games draw at the size of the window they ask for, which on a phone is a corner of the screen: the
# window goes full screen and that size is stretched over it, keeping its shape
_SCREEN = """typedef struct SDL_Window SDL_Window;
typedef struct SDL_Renderer SDL_Renderer;
SDL_Window *__real_SDL_CreateWindow(const char *, int, int, int, int, unsigned);
SDL_Renderer *__real_SDL_CreateRenderer(SDL_Window *, int, unsigned);
void __real_SDL_SetWindowSize(SDL_Window *, int, int);
SDL_Renderer *SDL_GetRenderer(SDL_Window *);
int SDL_RenderSetLogicalSize(SDL_Renderer *, int, int);
int SDL_SetHintWithPriority(const char *, const char *, int);
void SDL_RenderWindowToLogical(SDL_Renderer *, int, int, float *, float *);
unsigned __real_SDL_GetMouseState(int *, int *);
static int width, height;
static SDL_Window *shown;

unsigned __wrap_SDL_GetMouseState(int *x, int *y)
{
    int window_x, window_y;
    unsigned buttons = __real_SDL_GetMouseState(&window_x, &window_y);
    SDL_Renderer *renderer = shown ? SDL_GetRenderer(shown) : 0;
    if (renderer && width > 0 && height > 0) {
        float logical_x, logical_y;
        SDL_RenderWindowToLogical(renderer, window_x, window_y, &logical_x, &logical_y);
        window_x = (int)logical_x;
        window_y = (int)logical_y;
    }
    if (x) *x = window_x;
    if (y) *y = window_y;
    return buttons;
}

SDL_Window *__wrap_SDL_CreateWindow(const char *title, int x, int y, int w, int h, unsigned flags)
{
    width = w;
    height = h;
#ifdef FCA_ORIENT
    if (w != h)
        SDL_SetHintWithPriority("SDL_IOS_ORIENTATIONS",
                                w > h ? "LandscapeLeft LandscapeRight" : "Portrait PortraitUpsideDown", 0);
#endif
    shown = __real_SDL_CreateWindow(title, x, y, w, h, flags | 0x1001u);  /* SDL_WINDOW_FULLSCREEN_DESKTOP */
    return shown;
}

SDL_Renderer *__wrap_SDL_CreateRenderer(SDL_Window *window, int index, unsigned flags)
{
    SDL_Renderer *renderer = __real_SDL_CreateRenderer(window, index, flags);
    if (renderer && width > 0 && height > 0) SDL_RenderSetLogicalSize(renderer, width, height);
    return renderer;
}

void __wrap_SDL_SetWindowSize(SDL_Window *window, int w, int h)
{
    __real_SDL_SetWindowSize(window, w, h);
    SDL_Renderer *renderer = SDL_GetRenderer(window);
    width = w;
    height = h;
    if (renderer && w > 0 && h > 0) SDL_RenderSetLogicalSize(renderer, w, h);
}
"""
_GLES_WRAPS = tuple(f"-Wl,--wrap={name}" for name in
                    ("SDL_GL_CreateContext", "SDL_GL_GetProcAddress", "glShaderSource"))


_VIEWPORT = """
void SDL_GL_GetDrawableSize(void *, int *, int *);
void *SDL_GL_GetCurrentWindow(void);
void __real_glViewport(int, int, int, int);

void __wrap_glViewport(int x, int y, int w, int h)
{
    if (!x && !y && w == width && h == height && SDL_GL_GetCurrentWindow())
        SDL_GL_GetDrawableSize(SDL_GL_GetCurrentWindow(), &w, &h);
    __real_glViewport(x, y, w, h);
}
"""


_SCREEN3 = """#include <stdbool.h>
typedef struct SDL_Window SDL_Window;
typedef struct SDL_Renderer SDL_Renderer;
typedef union SDL_Event SDL_Event;
SDL_Window *__real_SDL_CreateWindow(const char *, int, int, unsigned long long);
SDL_Renderer *__real_SDL_CreateRenderer(SDL_Window *, const char *);
bool __real_SDL_CreateWindowAndRenderer(const char *, int, int, unsigned long long, SDL_Window **, SDL_Renderer **);
bool SDL_SetRenderLogicalPresentation(SDL_Renderer *, int, int, int);
bool SDL_ConvertEventToRenderCoordinates(SDL_Renderer *, SDL_Event *);
bool SDL_AddEventWatch(bool (*)(void *, SDL_Event *), void *);
bool SDL_RenderCoordinatesFromWindow(SDL_Renderer *, float, float, float *, float *);
unsigned __real_SDL_GetMouseState(float *, float *);
static int width, height;
static SDL_Renderer *shown;

static bool convert(void *renderer, SDL_Event *event)
{
    if (renderer == shown) SDL_ConvertEventToRenderCoordinates(renderer, event);
    return true;
}

static void scale(SDL_Renderer *renderer)
{
    if (!renderer || width <= 0 || height <= 0) return;
    shown = renderer;
    SDL_SetRenderLogicalPresentation(renderer, width, height, 2);
    SDL_AddEventWatch(convert, renderer);
}

SDL_Window *__wrap_SDL_CreateWindow(const char *title, int w, int h, unsigned long long flags)
{
    width = w;
    height = h;
    return __real_SDL_CreateWindow(title, w, h, flags | 1u);
}

SDL_Renderer *__wrap_SDL_CreateRenderer(SDL_Window *window, const char *name)
{
    SDL_Renderer *renderer = __real_SDL_CreateRenderer(window, name);
    scale(renderer);
    return renderer;
}

bool __wrap_SDL_CreateWindowAndRenderer(const char *title, int w, int h, unsigned long long flags,
                                        SDL_Window **window, SDL_Renderer **renderer)
{
    width = w;
    height = h;
    bool done = __real_SDL_CreateWindowAndRenderer(title, w, h, flags | 1u, window, renderer);
    if (done) scale(*renderer);
    return done;
}

unsigned __wrap_SDL_GetMouseState(float *x, float *y)
{
    float window_x, window_y;
    unsigned buttons = __real_SDL_GetMouseState(&window_x, &window_y);
    if (shown) SDL_RenderCoordinatesFromWindow(shown, window_x, window_y, &window_x, &window_y);
    if (x) *x = window_x;
    if (y) *y = window_y;
    return buttons;
}
"""
_SCREEN3_WRAPS = tuple(f"-Wl,--wrap=SDL_{name}" for name in
                       ("CreateWindow", "CreateRenderer", "CreateWindowAndRenderer", "GetMouseState"))
_SIZES_ITSELF = re.compile(r"\bSDL_(?:SetRenderLogicalPresentation|ConvertEventToRenderCoordinates|SetRenderScale|"
                           r"GetWindowSize(?:InPixels)?|GetRenderOutputSize|GetCurrentRenderOutputSize)\b")


def sizes_itself(source: Path) -> bool:
    return any(_SIZES_ITSELF.search(path.read_text(errors="replace")) for path in source.rglob("*")
               if path.suffix.lower() in (".c", ".cc", ".cpp", ".cxx", ".h", ".hpp") and path.is_file())


_SCREEN_WRAPS = tuple(f"-Wl,--wrap=SDL_{name}" for name in ("CreateWindow", "CreateRenderer", "SetWindowSize", "GetMouseState"))


_FONT = """#include <string.h>
typedef struct _TTF_Font TTF_Font;
TTF_Font *__real_TTF_OpenFont(const char *, int);

TTF_Font *__wrap_TTF_OpenFont(const char *file, int size)
{
    static const char *const desktop[] = {"/usr/share/fonts/", "/usr/local/share/fonts/", "/Library/Fonts/",
                                          "/System/Library/Fonts/", "C:/Windows/Fonts/", "C:\\\\Windows\\\\Fonts\\\\"};
    if (!file) return 0;
    TTF_Font *font = __real_TTF_OpenFont(file, size);
    for (unsigned i = 0; !font && i < sizeof desktop / sizeof *desktop; i++)
        if (!strncmp(file, desktop[i], strlen(desktop[i])))
            font = __real_TTF_OpenFont("/system/fonts/Roboto-Regular.ttf", size);
    return font;
}
"""
_FONT_WRAPS = ("-Wl,--wrap=TTF_OpenFont",)


def _uses_ttf(words: list[str]) -> bool:
    return any(word == "-lSDL2_ttf" or Path(word).name.startswith("libSDL2_ttf") for word in words)


# gl4es translates desktop OpenGL; it needs an OpenGL ES context and has to be told how to reach it
_GL = """void initialize_gl4es(void);
void set_getprocaddress(void *(*)(const char *));
void set_getmainfbsize(void (*)(int *, int *));
void *gl4es_GetProcAddress(const char *);
int SDL_GL_SetAttribute(int, int);
void SDL_GL_GetDrawableSize(void *, int *, int *);
void *SDL_GL_GetCurrentWindow(void);
void *__real_SDL_GL_CreateContext(void *);
void *__real_SDL_GL_GetProcAddress(const char *);

static void size(int *width, int *height)
{
    SDL_GL_GetDrawableSize(SDL_GL_GetCurrentWindow(), width, height);
}

void *__wrap_SDL_GL_CreateContext(void *window)
{
    static int started;
    SDL_GL_SetAttribute(21, 4);  /* SDL_GL_CONTEXT_PROFILE_MASK: ES */
    SDL_GL_SetAttribute(17, 2);  /* SDL_GL_CONTEXT_MAJOR_VERSION */
    SDL_GL_SetAttribute(18, 0);  /* SDL_GL_CONTEXT_MINOR_VERSION */
    void *context = __real_SDL_GL_CreateContext(window);
    if (context && !started) {
        started = 1;
        set_getprocaddress(__real_SDL_GL_GetProcAddress);
        set_getmainfbsize(size);
        initialize_gl4es();
    }
    return context;
}

void *__wrap_SDL_GL_GetProcAddress(const char *name)
{
    return gl4es_GetProcAddress(name);
}

int __real_SDL_GL_SetAttribute(int, int);

int __wrap_SDL_GL_SetAttribute(int attribute, int value)
{
    if (attribute == 17) value = 2;
    if (attribute == 18) value = 0;
    if (attribute == 21) value = 4;
    return __real_SDL_GL_SetAttribute(attribute, value);
}

void gl4es_pre_swap(void);
void gl4es_post_swap(void);
void __real_SDL_GL_SwapWindow(void *);

void __wrap_SDL_GL_SwapWindow(void *window)
{
    gl4es_pre_swap();
    __real_SDL_GL_SwapWindow(window);
    gl4es_post_swap();
}
"""
_GL_WRAPS = ("-Wl,--wrap=SDL_GL_CreateContext", "-Wl,--wrap=SDL_GL_GetProcAddress",
             "-Wl,--wrap=SDL_GL_SwapWindow", "-Wl,--wrap=SDL_GL_SetAttribute")


def link_command(build: Path, library: str = "libSDL") -> list[str]:
    """The line that links the one executable of the project that uses the library, tests aside."""
    commands = subprocess.run(["ninja", "-C", str(build), "-t", "commands"], check=True, text=True,
                              capture_output=True).stdout.splitlines()
    found = {}
    for line in commands:
        words = shlex.split(line.removeprefix(": && ").split(" && ")[0])
        if library == "libSDL" and "-pie" in words and any(
                word in ("-lglut", "-lfreeglut") or Path(word).name in ("libglut.a", "libfreeglut.a")
                for word in words):
            if any((folder / "libfcaglut.a").is_file() for folder in _search_folders(build, words)):
                words.extend(["-lSDL2", "-lGL"])
        uses = library in line or library == "libSDL" and any(re.fullmatch(r"-lSDL[23]", word) for word in words)
        if " -pie " in line and uses and "-o" in words:
            name = words[words.index("-o") + 1]
            if not re.search(r"tests?$", name, re.I):
                found[name] = words
    if len(found) > 1:
        # the game is far bigger than the tools shipped next to it
        size = {name: sum(word.endswith(".o") for word in words) for name, words in found.items()}
        first, second = sorted(size.values(), reverse=True)[:2]
        if first > 2 * second:
            found = {name: words for name, words in found.items() if size[name] == first}
    if len(found) != 1:
        raise ValueError(f"expected one executable using {library}, found {sorted(found) or 'none'}")
    return next(iter(found.values()))


def _search_folders(build: Path, words: list[str]) -> list[Path]:
    paths = [word[2:] or following for word, following in zip(words, words[1:] + [""]) if word.startswith("-L")]
    return [(build / path).resolve() for path in paths if path]


def _sdl_library(build: Path, words: list[str]) -> Path:
    for word in words:
        if re.search(r"libSDL[23](-2\.0)?\.so", word):
            return build / word
    for word in words:
        if re.fullmatch(r"-lSDL[23]", word):
            for folder in _search_folders(build, words):
                if (folder / f"lib{word[2:]}.so").is_file():
                    return folder / f"lib{word[2:]}.so"
    raise ValueError("the SDL library of the link was not found")


def linked_folders(words: list[str]) -> list[Path]:
    return [Path(word).parent for word in words if word.endswith((".a", ".so")) and Path(word).is_absolute()]


def _draws_gl(words: list[str]) -> bool:
    return any(word == "-lGL" or Path(word).name == "libGL.a" for word in words)


def _mentions(folder: Path, text: bytes) -> bool:
    return any(text in path.read_bytes() for path in folder.rglob("*.cpp"))


def project_activity(source: Path) -> tuple[str, Path] | None:
    """The SDL activity a project brings for Android, which its native code may call back into."""
    for path in sorted(source.rglob("*.java")) if source.is_dir() else ():
        text = path.read_text(errors="replace")
        found = re.search(r"class\s+(\w+)\s+extends\s+SDLActivity\b", text)
        package = re.search(r"^package\s+([\w.]+);", text, re.M)
        if found and package and "libsdl" not in path.parts:
            return f"{package[1]}.{found[1]}", path.parent
    return None


# what a Gradle build would download and FCA's javac does not have
_ABSENT_JAVA = re.compile(r"^import\s+(?:static\s+)?(?:androidx|android\.support|com\.google|org\.jetbrains|kotlin)\.", re.M)


def buildable_java(folder: Path) -> list[Path]:
    """The project's Java files, without those that need a downloaded library or a class left out for that."""
    texts = {path: path.read_text(errors="replace") for path in sorted(folder.glob("*.java"))}
    out = {path for path, text in texts.items() if _ABSENT_JAVA.search(text)}
    while more := {path for path, text in texts.items() if path not in out
                   and any(re.search(rf"\b{gone.stem}\b", text) for gone in out)}:
        out |= more
    return [path for path in texts if path not in out]


def android_library(build: Path) -> Path | None:
    """The library of a project that already builds itself as one when it sees Android."""
    commands = subprocess.run(["ninja", "-C", str(build), "-t", "commands"], check=True, text=True,
                              capture_output=True).stdout.splitlines()
    found = {word for line in commands if " -shared " in line and "libSDL" in line
             for word in re.findall(r" -o (\S+\.so) ", line) if not Path(word).name.startswith("libSDL")}
    return build / found.pop() if len(found) == 1 else None


def shared_link(words: list[str], objects: list[str], output: str) -> list[str]:
    command = []
    for word in words:
        if word.startswith("--dependency-file"):
            command.pop()
        elif word not in ("-pie", "-fPIE"):
            command.append(word)
    command[command.index("-o") + 1] = output
    # static libpng and friends leave zlib and libm to the program; a symbol still missing must fail here, not on start
    return [*command, *objects, "-shared", "-Wl,-Bsymbolic", "-llog", "-Wl,--as-needed", "-lz", "-lm",
            "-Wl,--no-undefined"]


_AMBIGUOUS_CALLS = {"connect", "bind", "listen"}


def uses_network(source: Path, words: list[str]) -> bool:
    if any(re.search(r"(?:^-l|/lib)(?:curl|enet|SDL[23]_net|ssl)\b", word) for word in words):
        return True
    return any(path.suffix.lower() in (".c", ".cc", ".cpp", ".cxx") and path.is_file()
               and set(detect_networking(path.read_text(errors="replace"))["apis"]) - _AMBIGUOUS_CALLS
               for path in source.rglob("*"))


def data_folder(stage: Path) -> Path:
    found = sorted(path for pattern in ("share/games/*", "share/*") for path in stage.glob(pattern)
                   if path.is_dir() and path.name not in ("games", "doc", "man", "icons", "applications", "pixmaps",
                                                          "metainfo"))
    return found[0] if found else stage


def stage_assets(build: Path, stage: Path) -> None:
    source = build / "assets"
    if stage.is_symlink() or any(path.is_symlink() for path in stage.rglob("*")):
        raise ValueError("Refusing symbolic links in installed data")
    destination = data_folder(stage) / "assets"
    if not source.is_dir() or destination.exists():
        return
    if source.is_symlink() or any(path.is_symlink() for path in source.rglob("*")):
        raise ValueError("Refusing symbolic links in generated assets")
    shutil.copytree(source, destination)


def install_data(build: Path, stage: Path, log) -> None:
    """Run the install rules for their data: the programs they also list are not built, so blanks stand in."""
    blanks = []
    try:
        while True:
            done = subprocess.run(["cmake", "--install", str(build), "--prefix", str(stage)], capture_output=True,
                                  text=True, errors="replace")
            log.write(done.stdout + done.stderr)
            if not done.returncode:
                return
            found = re.search(r'file INSTALL cannot find\s+"([^"]+)"', done.stderr)
            missing = Path(found[1]).resolve() if found else None
            if not missing or missing.exists() or not missing.is_relative_to(build.resolve()):
                raise ValueError(f"cmake failed, see {log.name}")
            missing.parent.mkdir(parents=True, exist_ok=True)
            missing.touch()
            blanks.append(missing)
    finally:
        for blank in blanks:
            blank.unlink(missing_ok=True)


def package(build: Path, output: Path, sysroot: Path, data: tuple[Path, ...] = (), touch: Path | None = None,
            env: tuple[str, ...] = (), marker: str | None = None, *, internet: bool | None = None) -> Path:
    library = android_library(build)
    if library and (env or marker):
        raise ValueError("--env and --import-data only apply to projects FCA links itself")
    if library:
        words, name = [], library.stem.removeprefix("lib")
        sdl = next(build.rglob("CMakeCache.txt")).read_text(errors="replace")
        found = re.search(r"^SDL([23])_DIR:\w+=(.+)$", sdl, re.M)
        sdl = Path(found[2]).parents[1] / f"libSDL{found[1]}.so"
    else:
        words = link_command(build)
        name = Path(words[words.index("-o") + 1]).name
        sdl = _sdl_library(build, words)
    sdl = sdl.resolve()
    if internet is None:
        internet = bool(library) or uses_network(output / "source", words)
    java = sdl.parents[2] / "src/android-project/app/src/main/java"
    if not java.is_dir():
        raise ValueError(f"SDL3 Java sources not found next to {sdl}")
    platform_jar = Path(os.environ.get("ANDROID_JAR", qtapk.deps() / "android.jar"))

    project = output / "android"
    shutil.rmtree(project, ignore_errors=True)
    native, assets = project / "libs" / qtapk.ABI, project / "assets"
    for directory in (native, assets, project / "classes", project / "dex"):
        directory.mkdir(parents=True)
    identifier = re.sub(r"[^a-z0-9]", "", name.lower())
    identifier = "org.fca." + (identifier if identifier[:1].isalpha() else "app" + identifier)
    package_dir = project / "java" / identifier.replace(".", "/")
    package_dir.mkdir(parents=True)
    base, own = "org.libsdl.app.SDLActivity", []
    overrides = "" if library else '\n    @Override protected String getMainFunction() { return "fca_main"; }\n'
    if library and (activity := project_activity(output / "source")):
        base, own = activity[0], buildable_java(activity[1])
        if base.rpartition(".")[2] not in {path.stem for path in own}:
            raise ValueError(f"the activity {base} needs Java libraries FCA does not download")
        stem = library.stem.removeprefix("lib")
        overrides = (f'\n    @Override protected String[] getLibraries() {{ return new String[] {{"{sdl.stem.removeprefix('lib').split('-')[0]}", "{stem}"}}; }}'
                     f'\n    @Override protected String getMainSharedObject() {{ return "{library.name}"; }}\n')
    if not touch and not library and (layout := sdlproject.arrow_layout(output / "source")):
        touch = project / "touch.json"
        touch.write_text(json.dumps(layout))
    pad_line = ("        if (mSurface != null) addContentView(new FcaTouchPad(this, mSurface),\n"
                "                new android.view.ViewGroup.LayoutParams(-1, -1));\n") if touch else ""
    if touch or not library:
        immersive = "" if library else _IMMERSIVE
        overrides += ("\n    @Override protected void onCreate(android.os.Bundle state) {\n"
                      "        super.onCreate(state);\n" + immersive + pad_line + "    }\n")
    if touch:
        pad = (Path(__file__).parent / "jmert/org/fca/jme/FcaTouchPad.java").read_text()
        pad = pad.replace("key = code == KeyEvent.KEYCODE_ESCAPE ? KeyEvent.KEYCODE_BACK : code;", "key = code;")
        (package_dir / "FcaTouchPad.java").write_text(pad.replace("package org.fca.jme;", f"package {identifier};"))
        shutil.copy2(touch, assets / "fca-touch.json")
    (package_dir / "FcaSDLActivity.java").write_text(
        f"package {identifier};\npublic class FcaSDLActivity extends {base} {{{overrides}}}\n")
    (package_dir / "FcaLauncherActivity.java").write_text(
        launcher_source(identifier, marker, "SDL3" if "SDL3" in sdl.name else "SDL2"))

    stage = output / "stage"
    shutil.rmtree(stage, ignore_errors=True)
    with (output / "package.log").open("w") as log:
        def run(*command, cwd=None) -> None:
            if subprocess.run([str(part) for part in command], cwd=cwd, stdout=log,
                              stderr=subprocess.STDOUT).returncode:
                raise ValueError(f"{Path(command[0]).name} failed, see {output / 'package.log'}")

        if library:
            shutil.copy2(library, native / (library.name if own else "libmain.so"))
            if (output / "source/data").is_dir() and _mentions(output / "source/src", b'"data.zip"'):
                shutil.make_archive(str(assets / "data"), "zip", output / "source/data")
        else:
            objects = []
            sources = [("fca_entry", entry_source(env, "fca_main")), ("fca_log", _stdio_log_source()),
                       ("fca_slack", _SLACK)]
            wraps = _SLACK_WRAPS
            if "SDL2" in sdl.name:
                sources.append(("fca_screen", _SCREEN))
                wraps += _SCREEN_WRAPS
                if any((folder / "libfcagles.a").is_file() for folder in _search_folders(build, words) + linked_folders(words)):
                    wraps += _GLES_WRAPS
                elif any(word == "-lGL" or Path(word).name == "libGL.a" for word in words):
                    sources.append(("fca_gl", _GL))
                    wraps += _GL_WRAPS
                if _draws_gl(words) and "-Wl,--wrap=glViewport" not in words:
                    sources = [(stem, text + _VIEWPORT if stem == "fca_screen" else text) for stem, text in sources]
                    wraps += ("-Wl,--wrap=glViewport",)
            elif "SDL3" in sdl.name and not sizes_itself(output / "source"):
                sources.append(("fca_screen", _SCREEN3))
                wraps += _SCREEN3_WRAPS
            if "SDL2" in sdl.name and _uses_ttf(words):
                sources.append(("fca_font", _FONT))
                wraps += _FONT_WRAPS
            for stem, source in sources:
                (project / f"{stem}.c").write_text(source)
                objects.append(str(project / f"{stem}.o"))
                run("clang", "--target=aarch64-linux-android28", f"--sysroot={sysroot}", "-fPIC", "-O2", "-c",
                    project / f"{stem}.c", "-o", objects[-1])
            run(*shared_link(words, objects, str(native / "libmain.so")), *wraps, cwd=build)
            install_data(build, stage, log)
            stage_assets(build, stage)
            if stage.is_dir():  # a project without install rules ships no data this way
                shutil.copytree(data_folder(stage), assets / "fca-data")
            if not data and not (assets / "fca-data").exists():
                sdlproject.stage_data(output / "source", assets / "fca-data")
        for extra in data:
            shutil.copytree(extra, assets / "fca-data", dirs_exist_ok=True)
        shutil.copy2(sdl, native)
        # SDL's satellite libraries are installed apart from it, each in its own prefix
        linked = {Path(word).parent for word in words if word.endswith(".so") and Path(word).is_absolute()}
        linked |= {folder for folder in _search_folders(build, words)
                   if folder.is_dir() and not folder.is_relative_to(sysroot.resolve())
                   and folder.name != "bionic"}
        for folder in (sdl.parent, *sorted(linked - {sdl.parent})):
            qtapk.bundle_needed(native, folder)
        shutil.copy2(sysroot / "usr/lib/aarch64-linux-android/libc++_shared.so", native)
        for shared in native.glob("*.so"):
            run("llvm-strip", "--strip-unneeded", shared)
        manifest = project / "AndroidManifest.xml"
        manifest.write_text(_manifest_xml(
            identifier, name, '  <uses-permission android:name="android.permission.INTERNET" />\n' if internet else "",
            "sensorLandscape", not library).replace('minSdkVersion="24"', 'minSdkVersion="28"')
            .replace("<application ", '<application android:extractNativeLibs="true" ')
            .replace("Theme.Material.NoActionBar", "Theme.Material.NoActionBar" if library else
                     "Theme.Material.NoActionBar.Fullscreen"))
        run("javac", "--release", "11", "-classpath", platform_jar, "-d", project / "classes",
            *sorted(java.rglob("*.java")), *own,
            *sorted(package_dir.glob("*.java")))
        run("d8", "--min-api", "28", "--lib", platform_jar, "--output", project / "dex",
            *sorted((project / "classes").rglob("*.class")))
        apk = output / f"{name}.apk"
        qtapk.assemble(run, output, apk, manifest, platform_jar, project / "dex", native, assets)
    return apk
