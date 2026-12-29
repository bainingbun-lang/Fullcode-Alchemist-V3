from __future__ import annotations

import re
import shutil
from pathlib import Path

_CATEGORIES = (
    ("native-library", r"UnsatisfiedLinkError|dlopen failed"),
    ("python-module", r"ModuleNotFoundError: No module named"),
    ("missing-file", r"FileNotFound(?:Error|Exception)|No such file or directory"),
    ("graphics", r"EGL_BAD_(?:CONFIG|CONTEXT|SURFACE|MATCH)|EGL_NOT_INITIALIZED"),
    ("native-crash", r"Fatal signal [0-9]+|SIGSEGV|SIGABRT"),
    ("java-crash", r"FATAL EXCEPTION:"),
    ("unresponsive", r"ANR in "),
)
_MISSING = re.compile(r"""FileNotFoundError: (?:\[Errno 2\] No such file or directory:|No file) ['"]([^'"\r\n]{1,240})['"]""")
_ASSETS = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp", ".ttf", ".otf", ".wav", ".ogg", ".mp3"}


def diagnose(log: Path) -> dict:
    counts = {}
    missing = set()
    with log.open("rb") as stream:
        while line := stream.readline(65536):
            text = line.decode(errors="replace")
            for name, pattern in _CATEGORIES:
                if re.search(pattern, text):
                    counts[name] = counts.get(name, 0) + 1
            match = _MISSING.search(text)
            if match and len(missing) < 64:
                path = Path(match[1])
                if (not path.is_absolute() and path.suffix.lower() in _ASSETS
                        and all(len(part.encode()) <= 255 and not part.startswith(".") and re.fullmatch(r"[\w .()-]+", part) for part in path.parts)):
                    missing.add(path.as_posix())
    return {"signals": counts, "missing_assets": sorted(missing)}


def repair_assets(game: Path, log: Path) -> list[str]:
    repaired = []
    pending = []
    budget = 64 * 1024 * 1024
    for name in diagnose(log)["missing_assets"]:
        target = game / name
        if target.exists() or target.is_symlink():
            continue
        original = game
        for part in Path(name).parts:
            if not original.is_dir():
                break
            matches = [p for p in original.iterdir() if p.name.casefold() == part.casefold()]
            if len(matches) != 1 or matches[0].is_symlink():
                break
            original = matches[0]
        else:
            if not original.is_file() or original.stat().st_size > budget:
                continue
            budget -= original.stat().st_size
            pending.append((original, target, name))
    for original, target, name in pending:
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original, target)
            repaired.append(name)
    return repaired
