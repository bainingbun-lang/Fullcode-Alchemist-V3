"""Build libxml++ 5 without meson: python libxmlxx.py PREFIX CXX, run in its sources."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

prefix, cxx = Path(sys.argv[1]), sys.argv[2].split()
xml2 = next(prefix.parents[1].glob("libxml2-*/prefix"), None)
if not xml2:
    sys.exit("libxml++ needs the libxml2 recipe built first")
version = dict(zip(("MAJOR", "MINOR", "MICRO"), re.search(r"version:\s*'(\d+)\.(\d+)\.(\d+)'", Path("meson.build").read_text()).groups()))

# meson would generate this header from the .meson template
template = Path("libxml++config.h.meson").read_text()
values = {f"LIBXMLXX_{key}_VERSION": value for key, value in version.items()}
config = re.sub(r"#mesondefine (\w+)",
                lambda m: f"#define {m[1]} {values[m[1]]}" if m[1] in values else f"/* #undef {m[1]} */", template)
Path("libxml++config.h").write_text(re.sub(r"@(\w+)@", lambda m: values.get(m[1], ""), config))

flags = ["-std=c++17", "-O2", "-fPIC", "-I.", f"-I{xml2}/include/libxml2"]
objects = []
for number, source in enumerate(sorted(Path("libxml++").rglob("*.cc"))):
    objects.append(f"{number}.o")
    subprocess.run([*cxx, *flags, "-c", str(source), "-o", objects[-1]], check=True)

include, lib = prefix / "include/libxml++-5.0", prefix / "lib"
cmake = lib / "cmake/LibXml++-5.0"
cmake.mkdir(parents=True, exist_ok=True)
for header in [*Path("libxml++").rglob("*.h"), Path("libxml++config.h")]:
    (include / header).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(header, include / header)
subprocess.run(["llvm-ar", "rcs", str(lib / "libxml++-5.0.a"), *objects], check=True)
(cmake / "LibXml++-5.0Config.cmake").write_text(f"""if(NOT TARGET LibXml++-5.0::LibXml++-5.0)
  add_library(LibXml++-5.0::LibXml++-5.0 STATIC IMPORTED)
  set_target_properties(LibXml++-5.0::LibXml++-5.0 PROPERTIES
    IMPORTED_LOCATION "{lib}/libxml++-5.0.a"
    INTERFACE_INCLUDE_DIRECTORIES "{include};{xml2}/include/libxml2"
    INTERFACE_LINK_LIBRARIES "{xml2}/lib/libxml2.a;z")
endif()
""")
