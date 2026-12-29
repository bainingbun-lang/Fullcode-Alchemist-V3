"""Which executable of a project that builds several is the app."""
from __future__ import annotations

import re
from pathlib import Path

from fca.analysis.detect import _GRAPHICAL_INCLUDE

_TESTS = {"test", "tests", "testing", "unittest", "unittests", "bench", "benchmark", "benchmarks"}
_EXTRAS = {"example", "examples", "sample", "samples", "demo", "demos", "tool", "tools"}
_CURSES = re.compile(r'^[ \t]*#[ \t]*include[ \t]*[<"](?:ncursesw?/)?n?curses\.h', re.M)


def _marked(target: dict, words: set[str]) -> bool:
    if words & set(re.split(r"[^a-z]+", Path(target["name"]).name.lower())):
        return True
    folders = [{part.lower() for part in Path(source).parts[:-1]} for source in target["sources"]]
    return bool(folders) and all(words & parts for parts in folders)


def _draws(root: Path, target: dict) -> bool:
    for name in target["sources"]:
        path = root / name
        if path.is_file() and path.resolve().is_relative_to(root.resolve()):
            text = path.read_text(errors="replace")
            if _GRAPHICAL_INCLUDE.search(text) or _CURSES.search(text):
                return True
    return False


def _plain(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def choose_programs(root: Path, targets: list[dict], program: str | None = None,
                    project: str | None = None) -> list[dict]:
    """The candidates left after ranking: one when the app is clear, several when the user has to say."""
    root = Path(root)
    targets = list({(t["name"], tuple(t["sources"])): t for t in targets}.values())
    if program:
        named = [t for t in targets if t["name"] == program]
        return named or [t for t in targets if Path(t["name"]).name == program]
    wanted = _plain(project or root.resolve().name)
    for keep in (
        lambda t: not _marked(t, _TESTS),
        lambda t: t.get("default"),
        lambda t: not _marked(t, _EXTRAS),
        lambda t: not t.get("missing_objects"),
        lambda t: _draws(root, t),
        lambda t: _plain(Path(t["name"]).name) == wanted,
    ):
        if len(targets) < 2:
            break
        targets = [t for t in targets if keep(t)] or targets
    return targets


def choice_note(chosen: dict, targets: list[dict]) -> str | None:
    others = sorted({t["name"] for t in targets} - {chosen["name"]})
    if not others:
        return None
    return f"building {chosen['name']}; choose another with --program: {', '.join(others)}"
