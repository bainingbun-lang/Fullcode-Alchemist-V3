from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path

_FILE = r"(?P<file>(?:[A-Za-z]:)?[^\s:()\"'][^:()\n\"']*?)"
_SEVERITY = r"(?P<severity>fatal error|internal error|error|warning|ERROR|WARNING|Error|Warning|Fatal|SyntaxError|TypeError)"
_PATTERNS = tuple((tool, re.compile(pattern, re.M)) for tool, pattern in (
    ("rustc", r"^(?P<severity>error|warning)(?:\[(?P<code>\w+)\])?: (?P<message>.+)\n(?:\s*\|?\n)*\s*--> (?P<file>.+?):(?P<line>\d+):(?P<column>\d+)"),
    ("scala", r"^-- (?:\[(?P<code>E\d+)\] )?(?P<message>[^:\n]*?)(?P<severity>Error|Warning): (?P<file>\S+?):(?P<line>\d+):(?P<column>\d+)"),
    ("cmake", r"^CMake (?P<severity>Error|Warning)[^\n]*? at (?P<file>[^:\n]+):(?P<line>\d+)[^\n]*\n+\s+(?P<message>.+)"),
    ("maven", r"^\[(?P<severity>ERROR|WARNING)\] (?P<file>/[^\[\n]+):\[(?P<line>\d+),(?P<column>\d+)\] (?P<message>.+)"),
    ("kotlin", r"^(?P<severity>[ew]): (?:file://)?(?P<file>/[^:\n]+):(?P<line>\d+):(?P<column>\d+):? (?P<message>.+)"),
    ("msbuild", rf"^\s*{_FILE}\((?P<line>\d+)(?:, ?(?P<column>\d+))?[^)\n]*\):? {_SEVERITY}(?: (?P<code>[A-Z]+\d+))?: (?P<message>.+)"),
    ("gnu", rf"^{_FILE}:(?P<line>\d+):(?:(?P<column>\d+):)? ?{_SEVERITY}: (?P<message>.+)"),
    ("php", r"^(?:PHP )?(?P<severity>Parse error|Fatal error|Warning): +(?P<message>.+?) in (?P<file>.+?) on line (?P<line>\d+)"),
    ("python", r"^\s*File \"(?P<file>[^\"\n]+)\", line (?P<line>\d+)[^\n]*(?:\n(?!\s*File |\w)[^\n]*)*\n(?P<message>\w*(?:Error|Exception|Interrupt|Exit)[^\n]*)"),
    ("node", r"^(?P<file>(?:file://)?/[^\n:]+):(?P<line>\d+)\n(?:[^\n]*\n){1,4}?\s*(?P<message>\w*Error: .+)"),
    ("lua", r"^(?:lua\S*|luajit): (?P<file>[^:\n]+):(?P<line>\d+): (?P<message>.+)"),
    ("perl", r"^(?P<message>.+?) at (?P<file>\S+) line (?P<line>\d+)[.,]"),
    ("shell", r"^(?P<file>[^:\n]+): (?:line )?(?P<line>\d+): (?P<message>(?:Syntax|syntax) .+)"),
    ("crystal", r"^In (?P<file>[^:\n]+):(?P<line>\d+):(?P<column>\d+)\n(?:.*\n)+?Error: (?P<message>.+)"),
    ("go", r"^(?:vet: )?(?P<file>\S+\.go):(?P<line>\d+):(?P<column>\d+): (?P<message>.+)"),
    ("ruby", r"^(?:\S*ruby: )?(?P<file>[^:\n]+\.rb):(?P<line>\d+): (?P<message>.+)"),
    ("linker", r"(?P<severity>error): (?P<message>undefined symbol: .+|undefined reference to .+|unable to find library .+)"),
    ("build", r"^(?:(?P<file>\S+?):(?P<line>\d+): )?(?:\w+: )?\*\*\* (?P<message>.+)"),
    ("generic", r"^(?P<severity>error|Error|ERROR|fatal|FATAL|FAILURE)(?:\[\w+\])?: (?P<message>.+)"),
))
_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


@dataclass(frozen=True)
class Diagnostic:
    tool: str
    severity: str
    message: str
    file: str = ""
    line: int = 0
    column: int = 0
    code: str = ""

    def as_dict(self) -> dict:
        return asdict(self)


def _level(word: str) -> str:
    return "warning" if word.lower() in ("warning", "w") else "error"


def parse(output: str, root: Path | None = None) -> list[Diagnostic]:
    output = _ANSI.sub("", output).replace("\r\n", "\n")
    base = Path(root).resolve() if root else None
    found: dict[tuple, tuple[int, Diagnostic]] = {}
    taken: list[tuple[int, int]] = []
    for tool, pattern in _PATTERNS:
        for match in pattern.finditer(output):
            if any(start < match.end() and match.start() < end for start, end in taken):
                continue
            taken.append(match.span())
            data = match.groupdict()
            name = (data.get("file") or "").strip().removeprefix("file://")
            if base and name.startswith("/"):
                try:
                    name = Path(name).resolve().relative_to(base).as_posix()
                except ValueError:
                    pass
            item = Diagnostic(tool, _level(data.get("severity") or "error"), data["message"].strip(),
                              name.removeprefix("./"), int(data.get("line") or 0), int(data.get("column") or 0),
                              data.get("code") or "")
            found.setdefault((item.file, item.line, item.column, item.message), (match.start(), item))
    return [item for _, item in sorted(found.values(), key=lambda pair: pair[0])]
