from __future__ import annotations

import platform
import sys
from dataclasses import dataclass

ARCHES = {
    "x86_64": ("amd64", "x64", "x86-64"),
    "x86": ("i386", "i486", "i586", "i686", "386", "ia32", "win32"),
    "aarch64": ("arm64", "arm64-v8a", "armv8"),
    "arm": ("armv7", "armv7a", "armv7l", "armhf", "armeabi-v7a", "armv6"),
    "riscv64": ("riscv64gc",),
    "riscv32": ("riscv32imac", "riscv32imc"),
    "mips": (),
    "mipsel": ("mipsle",),
    "mips64": (),
    "mips64el": ("mips64le",),
    "powerpc": ("ppc",),
    "powerpc64": ("ppc64",),
    "powerpc64le": ("ppc64le", "ppc64el"),
    "s390x": (),
    "loongarch64": ("loong64",),
    "sparc64": ("sparcv9",),
    "wasm32": ("wasm",),
    "thumb": ("thumbv6m", "thumbv7m", "thumbv7em", "cortex-m"),
    "avr": (),
}
OSES = {
    "linux": (),
    "windows": ("win", "mingw32", "mingw"),
    "macos": ("darwin", "osx"),
    "ios": (),
    "android": ("androideabi", "termux"),
    "freebsd": (),
    "netbsd": (),
    "openbsd": (),
    "dragonfly": (),
    "illumos": (),
    "wasi": ("wasip1",),
    "emscripten": (),
    "freestanding": ("none", "embedded", "baremetal"),
}
ABIS = ("gnu", "musl", "msvc", "gnueabihf", "musleabihf", "gnueabi", "musleabi", "eabi", "eabihf")
VENDORS = ("unknown", "pc", "apple", "w64", "alpine")
ALIASES = {
    "linux": "x86_64-linux-musl", "windows": "x86_64-windows-gnu", "win64": "x86_64-windows-gnu",
    "win32": "x86-windows-gnu", "macos": "aarch64-macos", "android": "aarch64-android",
    "termux": "aarch64-android", "freebsd": "x86_64-freebsd", "netbsd": "x86_64-netbsd",
    "openbsd": "x86_64-openbsd", "wasm": "wasm32-wasi", "wasi": "wasm32-wasi",
    "web": "wasm32-emscripten", "embedded": "thumb-freestanding-eabi",
}
KNOWN = (
    "x86_64-linux-gnu", "x86_64-linux-musl", "x86-linux-gnu", "x86-linux-musl",
    "aarch64-linux-gnu", "aarch64-linux-musl", "arm-linux-gnueabihf", "arm-linux-musleabihf",
    "riscv64-linux-gnu", "riscv64-linux-musl", "mips-linux-musl", "mipsel-linux-musl",
    "mips64-linux-musl", "mips64el-linux-musl", "powerpc-linux-musl", "powerpc64-linux-musl",
    "powerpc64le-linux-musl", "s390x-linux-musl", "loongarch64-linux-musl",
    "x86_64-windows-gnu", "x86-windows-gnu", "aarch64-windows-gnu", "x86_64-windows-msvc",
    "x86_64-macos", "aarch64-macos", "aarch64-ios",
    "aarch64-android", "arm-android", "x86_64-android", "x86-android",
    "x86_64-freebsd", "aarch64-freebsd", "x86_64-netbsd", "aarch64-netbsd",
    "x86_64-openbsd", "aarch64-openbsd", "x86_64-dragonfly",
    "wasm32-wasi", "wasm32-emscripten", "wasm32-freestanding",
    "thumb-freestanding-eabi", "riscv32-freestanding", "avr-freestanding",
)
_GO_ARCH = {"x86_64": "amd64", "x86": "386", "aarch64": "arm64", "arm": "arm", "riscv64": "riscv64",
            "mips": "mips", "mipsel": "mipsle", "mips64": "mips64", "mips64el": "mips64le",
            "powerpc64": "ppc64", "powerpc64le": "ppc64le", "s390x": "s390x", "loongarch64": "loong64",
            "wasm32": "wasm"}
_GO_OS = {"macos": "darwin", "wasi": "wasip1"}
_RUST_ARCH = {"x86": "i686", "arm": "armv7", "riscv64": "riscv64gc", "riscv32": "riscv32imac", "thumb": "thumbv7m"}
_QEMU_ARCH = {"x86": "i386", "powerpc": "ppc", "powerpc64": "ppc64", "powerpc64le": "ppc64le"}
_RID_ARCH = {"x86_64": "x64", "x86": "x86", "aarch64": "arm64", "arm": "arm", "riscv64": "riscv64",
             "s390x": "s390x", "powerpc64le": "ppc64le", "loongarch64": "loongarch64"}


def _lookup(table: dict, word: str) -> str | None:
    if word in table:
        return word
    return next((name for name, aliases in table.items() if word in aliases), None)


@dataclass(frozen=True)
class Target:
    arch: str
    os: str
    abi: str = ""

    @classmethod
    def parse(cls, text: str) -> "Target":
        text = text.strip().lower()
        if text in ("host", "native"):
            return host()
        text = ALIASES.get(text, text)
        if "/" in text:
            system, _, arch = text.partition("/")
            text = f"{arch.split('/')[0]}-{system}"
        words = text.replace("x86-64", "x86_64").replace("arm64-v8a", "arm64").split("-")
        arch = _lookup(ARCHES, words[0])
        system = abi = ""
        for word in words[1:]:
            plain = word.rstrip("0123456789.") if not word.startswith("wasip") else word
            found = _lookup(OSES, word) or _lookup(OSES, plain)
            if found:
                if found == "windows" and plain == "mingw32":
                    abi = "gnu"
                system = found
            elif word in ABIS:
                abi = word
            elif word not in VENDORS:
                raise ValueError(f"unknown word {word!r} in target {text!r}")
        if arch == "wasm32" and (not system or words[1:] == ["unknown", "unknown"]):
            system = "freestanding"
        if not arch or not system:
            raise ValueError(f"unknown target {text!r}; see 'fca targets'")
        if not abi:
            abi = {"linux": "musl", "windows": "gnu"}.get(system, "")
        if arch == "arm" and system == "linux" and abi in ("gnu", "musl"):
            abi += "eabihf"
        return cls(arch, system, abi)

    def __str__(self) -> str:
        return "-".join(part for part in (self.arch, self.os, self.abi) if part)

    @property
    def is_host(self) -> bool:
        return (self.arch, self.os) == (host().arch, host().os)

    @property
    def zig(self) -> str:
        abi = self.abi
        if self.os == "linux":
            family = "gnu" if abi.startswith("gnu") else "musl"
            suffix = {"arm": "eabihf", "mips": "eabihf", "mipsel": "eabihf", "mips64": "abi64",
                      "mips64el": "abi64", "powerpc": "eabihf"}.get(self.arch, "")
            abi = family + (abi[len(family):] or suffix if self.arch == "arm" else suffix)
        if self.os == "android":
            abi = "androideabi" if self.arch == "arm" else "android"
            return f"{self.arch}-linux-{abi}"
        return "-".join(part for part in (self.arch, self.os, abi) if part)

    @property
    def rust(self) -> str:
        arch = _RUST_ARCH.get(self.arch, self.arch)
        if self.os == "android":
            return "armv7-linux-androideabi" if self.arch == "arm" else f"{arch}-linux-android"
        if self.os == "macos" or self.os == "ios":
            return f"{arch}-apple-{'darwin' if self.os == 'macos' else 'ios'}"
        if self.os == "windows":
            return f"{arch}-pc-windows-{self.abi}"
        if self.arch == "wasm32":
            return {"wasi": "wasm32-wasip1", "emscripten": "wasm32-unknown-emscripten"}.get(self.os, "wasm32-unknown-unknown")
        if self.os == "freestanding":
            return f"{arch}-none-eabi" if self.arch == "thumb" else f"{arch}-unknown-none-elf"
        return "-".join(part for part in (arch, "unknown", self.os, self.abi) if part)

    @property
    def go(self) -> dict[str, str] | None:
        if self.arch not in _GO_ARCH or self.os in ("emscripten", "freestanding", "ios"):
            return None
        env = {"GOOS": _GO_OS.get(self.os, self.os), "GOARCH": _GO_ARCH[self.arch], "CGO_ENABLED": "0"}
        if self.arch == "arm":
            env["GOARM"] = "7"
        return env

    @property
    def llvm(self) -> str:
        if self.os == "android":
            return {"arm": "armv7a-linux-androideabi24", "x86": "i686-linux-android24"}.get(
                self.arch, f"{self.arch}-linux-android24")
        if self.os == "windows" and self.abi == "gnu":
            return f"{'i686' if self.arch == 'x86' else self.arch}-w64-mingw32"
        return self.zig

    @property
    def dotnet(self) -> str | None:
        arch = _RID_ARCH.get(self.arch)
        system = {"windows": "win", "macos": "osx", "android": "linux-bionic", "freebsd": "freebsd",
                  "linux": "linux-musl" if self.abi.startswith("musl") else "linux"}.get(self.os)
        return f"{system}-{arch}" if arch and system else None

    @property
    def qemu(self) -> str:
        return f"qemu-{_QEMU_ARCH.get(self.arch, self.arch)}"

    @property
    def executable_suffix(self) -> str:
        if self.os == "windows":
            return ".exe"
        return ".wasm" if self.arch == "wasm32" else ""


def host() -> Target:
    arch = _lookup(ARCHES, platform.machine().lower()) or platform.machine().lower()
    if hasattr(sys, "getandroidapilevel") or sys.platform == "android":
        return Target(arch, "android")
    system = {"linux": "linux", "darwin": "macos", "win32": "windows"}.get(sys.platform, sys.platform.rstrip("0123456789"))
    abi = ""
    if system == "linux":
        abi = "gnu" if platform.libc_ver()[0] == "glibc" else "musl"
        if arch == "arm":
            abi += "eabihf"
    elif system == "windows":
        abi = "msvc"
    return Target(arch, system, abi)
