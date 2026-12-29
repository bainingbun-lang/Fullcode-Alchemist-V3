from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

_CODE = {".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".hxx", ".inl"}
_SHADERS = {".glsl", ".vs", ".fs", ".gs", ".vert", ".frag", ".geom", ".shader", ".vsh", ".fsh"}
_INCLUDE = re.compile(r'^[ \t]*#[ \t]*include[ \t]*[<"]([^>"\n]+)[>"]', re.M)
_HEADERS = (
    (r"(?:SDL2/)?SDL2?_(?:gfxPrimitives|framerate|rotozoom|imageFilter)\.h", "sdl2_gfx"),
    (r"(?:stb/)?stb_\w+\.h", "stb"),
    (r"glm/.+", "glm"),
    (r"cglm/.+", "cglm"),
    (r"nlohmann/.+", "nlohmann_json"),
    (r"spdlog/.+", "spdlog"),
    (r"fmt/.+", "fmt"),
    (r"tinyxml2\.h", "tinyxml2"),
    (r"box2d/box2d\.h", "box2d"),
    (r"enet/enet\.h", "enet"),
    (r"entt/.+", "entt"),
    (r"pugixml\.hpp", "pugixml"),
    (r"yaml-cpp/.+", "yaml-cpp"),
    (r"assimp/.+", "assimp"),
    (r"toml\+\+/.+", "tomlplusplus"),
    (r"cxxopts\.hpp", "cxxopts"),
    (r"tiny_obj_loader\.h", "tinyobjloader"),
    (r"sqlite3\.h", "sqlite3"),
    (r"ft2build\.h", "freetype"),
    (r"png\.h", "png"),
    (r"jpeglib\.h", "jpeg"),
    (r"(?:AL/)?al(?:c)?\.h", "openal"),
    (r"vorbis/.+", "vorbis"),
    (r"physfs\.h", "physfs"),
    (r"lz4\.h", "lz4"),
    (r"curl/curl\.h", "curl"),
)
LINKS = {"sdl2_gfx": ("SDL2_gfx",), "box2d": ("box2d",), "enet": ("enet",), "tinyxml2": ("tinyxml2",),
         "pugixml": ("pugixml",), "yaml-cpp": ("yaml-cpp",), "assimp": ("assimp",), "sqlite3": ("sqlite3",),
         "freetype": ("freetype", "z"), "png": ("png16", "z"), "jpeg": ("jpeg",), "openal": ("openal",),
         "vorbis": ("vorbisfile", "vorbis", "ogg"), "physfs": ("physfs", "z"), "lz4": ("lz4",), "curl": ("curl", "z"),
         "fmt": ("fmt",)}
_NAMES = {"glfw": "glfw3", "nlohmann-json": "nlohmann_json", "libpng": "png", "libjpeg-turbo": "jpeg",
          "libjpeg": "jpeg", "openal-soft": "openal", "libvorbis": "vorbis", "vorbisfile": "vorbis",
          "libogg": "ogg", "libflac": "flac", "libcurl": "curl", "sdl": "sdl2", "sdl_image": "sdl2_image",
          "sdl_ttf": "sdl2_ttf", "sdl_mixer": "sdl2_mixer", "sdl_gfx": "sdl2_gfx", "sdl1": "sdl2",
          "sdl2-image": "sdl2_image", "sdl2-ttf": "sdl2_ttf", "sdl2-mixer": "sdl2_mixer", "sdl2-gfx": "sdl2_gfx",
          "sdl3-image": "sdl3_image", "sdl3-ttf": "sdl3_ttf", "sdl3-mixer": "sdl3_mixer"}
_GL_HEADER = re.compile(r"(?:GL/(?:glew|gl|glu|glext|glcorearb)\.h|GL/gl3w\.h|OpenGL/gl3?\.h|(?:SDL2/)?SDL_opengl\.h"
                        r"|glad/(?:glad|gl)\.h)")
_MODERN = re.compile(r"#version\s+(?:1[345]0|[34]\d0)\b(?!\s+es)|"
                     r"(?:GLFW_CONTEXT_VERSION_MAJOR|SDL_GL_CONTEXT_MAJOR_VERSION)\s*,\s*[34]\b|"
                     r"GLFW_OPENGL_CORE_PROFILE|SDL_GL_CONTEXT_PROFILE_CORE")
_GLFW_SCRIPT = re.compile(r"(?i)find_package\s*\(\s*glfw3?\b|pkg_(?:check_modules|search_module)\s*\([^)]*\bglfw3\b|"
                          r"fetchcontent_declare\s*\(\s*glfw\w*\b|add_subdirectory\s*\([^)]*glfw")


def _files(source: Path, suffixes):
    for path in sorted(source.rglob("*")):
        if path.suffix.lower() in suffixes and path.is_file() and not path.is_symlink():
            yield path


def _texts(source: Path, suffixes=_CODE):
    return [path.read_text(errors="replace") for path in _files(source, suffixes)]


def scripts(source: Path) -> str:
    return "\n".join(re.sub(r"#[^\n]*", "", path.read_text(errors="replace"))
                     for path in sorted(source.rglob("CMakeLists.txt")) if path.is_file() and not path.is_symlink())


def includes(source: Path) -> set[str]:
    return {name.replace("\\", "/") for text in _texts(source) for name in _INCLUDE.findall(text)}


def uses_glfw(source: Path) -> bool:
    return bool(_GLFW_SCRIPT.search(scripts(source))) or "GLFW/glfw3.h" in includes(source)


def uses_gl(source: Path) -> bool:
    return any(_GL_HEADER.fullmatch(name) for name in includes(source))


def modern_gl(source: Path) -> bool:
    own = [path for path in _files(source, _CODE | _SHADERS)
           if not {"glad", "glew", "glfw", "khr"} & {part.lower() for part in path.relative_to(source).parts[:-1]}
           and path.name.lower() not in ("glad.c", "glad.h", "gl.h", "glew.h", "glext.h", "glfw3.h")]
    return any(_MODERN.search(path.read_text(errors="replace")) for path in own)


def _manifest_names(source: Path) -> list[str]:
    names = []
    for path in sorted(source.rglob("vcpkg.json")):
        try:
            listed = json.loads(path.read_text(errors="replace")).get("dependencies", [])
        except (ValueError, AttributeError):
            continue
        names += [item if isinstance(item, str) else str(item.get("name", "")) for item in listed
                  if isinstance(item, (str, dict))]
    for path in sorted(source.rglob("conanfile.txt")):
        section = re.search(r"^\[requires\](.*?)(?=^\[|\Z)", path.read_text(errors="replace"), re.M | re.S)
        if section:
            names += re.findall(r"^\s*([\w.+-]+)/", section[1], re.M)
    for path in sorted(source.rglob("conanfile.py")):
        for line in path.read_text(errors="replace").splitlines():
            if "requires" in line and "tool_requires" not in line and "build_requires" not in line:
                names += re.findall(r"""["']([\w.+-]+)/[\w.\[\]<>=* ]+""", line)
    return names


def declared(source: Path) -> list[str]:
    found = (name.lower() for name in _manifest_names(source))
    return list(dict.fromkeys(_NAMES.get(name, name) for name in found))


def included(source: Path) -> list[str]:
    own = [path.relative_to(source).as_posix() for path in _files(source, _CODE)]
    missing = [name for name in sorted(includes(source))
               if not any(path == name or path.endswith("/" + name) for path in own)]
    return list(dict.fromkeys(recipe for name in missing for pattern, recipe in _HEADERS if re.fullmatch(pattern, name)))


def shim_glfw(source: Path, shim: Path, headers: Path) -> list[str]:
    text = "find_package(glfw3 CONFIG REQUIRED)\n"
    for path in sorted(source.rglob("CMakeLists.txt")):
        if not path.is_symlink() and re.search(r"(?im)^\s*project\s*\(\s*GLFW\b", path.read_text(errors="replace")):
            path.write_text(text)
    names = re.findall(r"(?i)fetchcontent_declare\s*\(\s*(glfw\w*)\b", scripts(source))
    if not names:
        return []
    shim.mkdir(parents=True, exist_ok=True)
    (shim / "CMakeLists.txt").write_text(text)
    link = shim / "include"
    if not link.exists():
        link.symlink_to(headers)
    return [f"FETCHCONTENT_SOURCE_DIR_{name.upper()}={shim}" for name in dict.fromkeys(names)]


def _url(value: str, base: str) -> str | None:
    if value.startswith(("./", "../")):
        if not base:
            return None
        parts = base.removesuffix(".git").split("/")
        for piece in value.removesuffix(".git").split("/"):
            if piece == "..":
                if len(parts) <= 3:
                    return None
                parts.pop()
            elif piece != ".":
                parts.append(piece)
        value = "/".join(parts)
    value = re.sub(r"^(?:git@|ssh://git@)([\w.-]+)[:/]", r"https://\1/", value)
    value = re.sub(r"^git://", "https://", value)
    return value if re.fullmatch(r"https://[\w.-]+(?::\d+)?/[\w./+~-]+", value) else None


def _git(*arguments: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-c", "protocol.file.allow=never", "-c", "core.hooksPath=/dev/null", *arguments],
                          cwd=cwd, capture_output=True, text=True, errors="replace", timeout=900,
                          env={"PATH": __import__("os").environ["PATH"], "HOME": str(Path.home()),
                               "GIT_TERMINAL_PROMPT": "0"})


def _recorded(original: Path, path: str) -> str | None:
    listed = _git("ls-tree", "HEAD", "--", path, cwd=original)
    found = re.match(r"160000 commit ([0-9a-f]{40})", listed.stdout) if not listed.returncode else None
    return found[1] if found else None


def submodules(copy: Path, original: Path, *, origin: str | None = None,
               ancestors: tuple[tuple[str, str], ...] = ()) -> list[str]:
    listing = copy / ".gitmodules"
    if not listing.is_file() or listing.is_symlink():
        return []
    if origin is None:
        origin = _git("config", "--get", "remote.origin.url", cwd=original).stdout.strip()
    done = []
    for block in re.split(r"^\s*\[submodule[^\]]*\]\s*$", listing.read_text(errors="replace"), flags=re.M)[1:]:
        entry = dict(re.findall(r"^\s*(path|url|branch)\s*=\s*(.+?)\s*$", block, re.M))
        path, url = entry.get("path", ""), _url(entry.get("url", ""), _url(origin, "") or "")
        if Path(path).is_absolute() or set(Path(path).parts) & {".git", ".."}:
            continue
        target = (copy / path).resolve()
        if not path or not url or not target.is_relative_to(copy.resolve()) or target == copy.resolve():
            continue
        if target.is_dir() and any(item.name != ".git" for item in target.iterdir()):
            continue
        commit = _recorded(original, path)
        branch = entry.get("branch", "")
        branch = branch if re.fullmatch(r"[\w./-]+", branch) and not branch.startswith("-") and branch != "." else "HEAD"
        key = (url.removesuffix(".git"), commit or branch)
        if key in ancestors or len(ancestors) >= 8:
            raise ValueError(f"cyclic or too deeply nested submodule: {path}")
        target.mkdir(parents=True, exist_ok=True)
        if _git("init", "-q", cwd=target).returncode:
            raise ValueError(f"cannot initialize the submodule {path}")
        fetched = _git("fetch", "-q", "--depth", "1", url, commit or branch, cwd=target)
        if fetched.returncode or _git("checkout", "-q", "FETCH_HEAD", cwd=target).returncode:
            raise ValueError(f"cannot download the submodule {path} from {url}: {fetched.stderr[-300:]}")
        head = _git("rev-parse", "HEAD", cwd=target).stdout.strip()
        done.append(f"submodule:{path}@{head[:12]}{'' if commit else ' (not recorded in the source: ' + branch + ')'}")
        done += [item.replace("submodule:", f"submodule:{path}/") for item in
                 submodules(target, target, origin=url, ancestors=(*ancestors, key))]
    return done
