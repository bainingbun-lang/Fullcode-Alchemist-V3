from __future__ import annotations

import struct
import zipfile
from pathlib import Path

from fca.platform.targets import Target

_ELF = {3: "x86", 8: "mips", 20: "powerpc", 21: "powerpc64", 22: "s390x", 40: "arm", 43: "sparc64",
        62: "x86_64", 83: "avr", 183: "aarch64", 243: "riscv", 258: "loongarch"}
_PE = {0x14C: "x86", 0x8664: "x86_64", 0xAA64: "aarch64", 0x1C4: "arm"}
_MACHO = {0x01000007: "x86_64", 0x0100000C: "aarch64", 7: "x86", 12: "arm"}
_ELF_OS = {3: "linux", 9: "freebsd", 2: "netbsd", 12: "openbsd"}


def _elf(data: bytes) -> dict:
    wide, order = data[4] == 2, "<" if data[5] == 1 else ">"
    kind, machine = struct.unpack_from(order + "HH", data, 16)
    arch = _ELF.get(machine, f"elf-{machine}")
    if arch in ("riscv", "loongarch"):
        arch += "64" if wide else "32"
    elif arch == "mips":
        arch += ("64" if wide else "") + ("el" if order == "<" else "")
    elif arch == "powerpc64" and order == "<":
        arch = "powerpc64le"
    dynamic = False
    offset, = struct.unpack_from(order + ("Q" if wide else "I"), data, 32 if wide else 28)
    size, count = struct.unpack_from(order + "HH", data, 54 if wide else 42)
    interpreter = ""
    for index in range(count):
        start = offset + index * size
        if start + size > len(data):
            break
        if struct.unpack_from(order + "I", data, start)[0] == 3:
            dynamic = True
            begin, = struct.unpack_from(order + ("Q" if wide else "I"), data, start + (8 if wide else 4))
            interpreter = data[begin:begin + 200].split(b"\0")[0].decode("ascii", "replace")
    return {"format": "ELF", "arch": arch, "os": _ELF_OS.get(data[7], ""), "interpreter": interpreter,
            "kind": {1: "object", 2: "executable", 3: "executable" if dynamic else "shared"}.get(kind, "other")}


def identify(path: Path) -> dict:
    with Path(path).open("rb") as stream:
        data = stream.read(1 << 20)
    if data[:4] == b"\x7fELF" and len(data) > 64:
        return _elf(data)
    if data[:2] == b"MZ" and len(data) > 64:
        offset, = struct.unpack_from("<I", data, 60)
        if data[offset:offset + 4] == b"PE\0\0":
            machine, = struct.unpack_from("<H", data, offset + 4)
            optional = struct.unpack_from("<H", data, offset + 24)[0]
            clr = offset + 24 + (208 if optional == 0x10B else 224)
            managed = len(data) > clr + 4 and struct.unpack_from("<I", data, clr)[0] != 0
            return {"format": "CLR" if managed else "PE", "arch": _PE.get(machine, hex(machine)), "os": "windows",
                    "kind": "executable"}
    if data[:4] in (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe"):
        return {"format": "Mach-O", "arch": _MACHO.get(struct.unpack_from("<I", data, 4)[0], "?"), "os": "macos",
                "kind": {2: "executable", 6: "shared", 1: "object"}.get(struct.unpack_from("<I", data, 12)[0], "other")}
    if data[:4] == b"\0asm":
        return {"format": "WebAssembly", "arch": "wasm32", "os": "", "kind": "executable"}
    if data[:8] == b"!<arch>\n":
        return {"format": "archive", "arch": "", "os": "", "kind": "static"}
    if data[:4] == b"\xca\xfe\xba\xbe":
        return {"format": "class", "arch": "", "os": "", "kind": "bytecode"}
    if data[:4] == b"PK\x03\x04":
        with zipfile.ZipFile(path) as bundle:
            java = any(name.endswith(".class") for name in bundle.namelist())
        return {"format": "jar" if java else "zip", "arch": "", "os": "", "kind": "bytecode" if java else "bundle"}
    return {"format": "script" if data[:2] == b"#!" else "data", "arch": "", "os": "", "kind": "data"}


def matches(info: dict, target: Target) -> bool:
    if not info["arch"] or info["format"] == "CLR":
        return True
    if info.get("interpreter") and info["interpreter"].startswith("/system/") != (target.os == "android"):
        return False
    arch = {"thumb": "arm"}.get(target.arch, target.arch)
    formats = {"windows": "PE", "macos": "Mach-O", "ios": "Mach-O"}
    expected = "WebAssembly" if arch == "wasm32" else formats.get(target.os, "ELF")
    return info["arch"] == arch and info["format"] == expected
