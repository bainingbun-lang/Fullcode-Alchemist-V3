"""Libraries FCA builds from their own sources when a project asks for them."""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tarfile
import urllib.request
import zipfile
from pathlib import Path

_PCSC_STUB = Path(__file__).with_name("compat") / "pcsc_stub.c"
_GL4ES_PATCH = Path(__file__).with_name("compat") / "desktopgl" / "gl4es.patch"
_PIC = "CMAKE_POSITION_INDEPENDENT_CODE=ON"
_PROVIDE = Path(__file__).with_name("compat") / "provide.py"

_STATIC = ("BUILD_SHARED_LIBS=OFF", "CMAKE_POLICY_VERSION_MINIMUM=3.5")
_BOOST = ("system;asio;crc;variant;variant2;optional;pool;multi_index;intrusive;multiprecision;logic;date_time;"
          "beast;circular_buffer;container_hash;dynamic_bitset;parameter;scope;stacktrace;utility")


def _github(name: str, tag: str, *settings: str, commands: tuple[str, ...] = (), archive: str = "",
            url: str = "", needs: tuple[str, ...] = ()) -> dict:
    return {"url": url or f"https://github.com/{name}.git", "tag": tag, "settings": (*_STATIC, *settings),
            "commands": commands, "archive": archive, "needs": needs}


def _provide(kind: str) -> str:
    return 'python3 "' + str(_PROVIDE) + '" ' + kind + ' "{prefix}" "{cc}"'


# commands are for libraries without CMake; {cc}, {cxx} and {prefix} are filled in and they run in the sources
RECIPES = {
    "sdl3": _github("libsdl-org/SDL", "release-3.4.22", "BUILD_SHARED_LIBS=ON"),
    "sdl2": _github("libsdl-org/SDL", "release-2.32.10", "BUILD_SHARED_LIBS=ON"),
    # projects link SDL2_image::SDL2_image and its siblings, which only shared builds define
    "sdl2_image": _github("libsdl-org/SDL_image", "release-2.8.12", "BUILD_SHARED_LIBS=ON", "SDL2IMAGE_VENDORED=OFF", "SDL2IMAGE_SAMPLES=OFF",
                          "SDL2IMAGE_TESTS=OFF", "SDL2IMAGE_AVIF=OFF", "SDL2IMAGE_JXL=OFF", "SDL2IMAGE_TIF=OFF",
                          "SDL2IMAGE_WEBP=OFF", needs=("sdl2",)),
    "sdl2_mixer": _github("libsdl-org/SDL_mixer", "release-2.8.2", "BUILD_SHARED_LIBS=ON", "SDL2MIXER_VENDORED=OFF", "SDL2MIXER_SAMPLES=OFF",
                          "SDL2MIXER_OPUS=OFF", "SDL2MIXER_MOD=OFF", "SDL2MIXER_MIDI=OFF", "SDL2MIXER_WAVPACK=OFF",
                          "SDL2MIXER_GME=OFF", needs=("sdl2",)),
    "sdl2_ttf": _github("libsdl-org/SDL_ttf", "release-2.24.0", "BUILD_SHARED_LIBS=ON", "SDL2TTF_VENDORED=OFF", "SDL2TTF_SAMPLES=OFF",
                        "SDL2TTF_HARFBUZZ=OFF",
                        "CMAKE_C_STANDARD_LIBRARIES=-lz -lm",  # the static FreeType needs zlib
                        needs=("sdl2", "freetype")),
    "sdl3_image": _github("libsdl-org/SDL_image", "release-3.4.10", "SDLIMAGE_VENDORED=OFF", "SDLIMAGE_SAMPLES=OFF", "SDLIMAGE_TESTS=OFF", "SDLIMAGE_AVIF=OFF",
                          "SDLIMAGE_JXL=OFF", "SDLIMAGE_TIF=OFF", "SDLIMAGE_WEBP=OFF"),
    "sdl3_ttf": _github("libsdl-org/SDL_ttf", "release-3.2.2", "SDLTTF_VENDORED=OFF", "SDLTTF_SAMPLES=OFF", "SDLTTF_HARFBUZZ=OFF",
                        "SDLTTF_PLUTOSVG=OFF"),
    "sdl3_mixer": _github("libsdl-org/SDL_mixer", "release-3.2.6", "SDLMIXER_VENDORED=OFF", "SDLMIXER_DEPS_SHARED=OFF",
                          "SDLMIXER_TESTS=OFF", "SDLMIXER_EXAMPLES=OFF", "SDLMIXER_VORBIS_VORBISFILE=OFF",
                          "SDLMIXER_FLAC_LIBFLAC=OFF", "SDLMIXER_OPUS=OFF", "SDLMIXER_MP3_MPG123=OFF",
                          "SDLMIXER_MOD=OFF", "SDLMIXER_MIDI=OFF", "SDLMIXER_WAVPACK=OFF", "SDLMIXER_GME=OFF"),
    "libxml2": _github("GNOME/libxml2", "v2.15.4", "LIBXML2_WITH_PYTHON=OFF", "LIBXML2_WITH_TESTS=OFF",
                       "LIBXML2_WITH_PROGRAMS=OFF", "LIBXML2_WITH_ICONV=OFF"),
    # meson only, and projects look for it through a package configuration file, which is written here
    "libxml++-5.0": _github("libxmlplusplus/libxmlplusplus", "5.6.1", commands=(
        'python3 "' + str(Path(__file__).with_name("compat") / "libxmlxx.py") + '" "{prefix}" "{cxx}"',), needs=("libxml2",)),
    # desktop OpenGL on top of OpenGL ES; sdlapk starts it once SDL has made the context
    "opengl": _github("ptitSeb/gl4es", "v1.1.6", commands=(
        'CC="{cc}" cmake -S . -B fca-build -DCMAKE_BUILD_TYPE=Release -DANDROID=ON -DNOX11=ON -DNOEGL=ON'
        ' -DSTATICLIB=ON -DNO_INIT_CONSTRUCTOR=ON -DDEFAULT_ES=2 -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY',
        "cmake --build fca-build -j 3",
        'mkdir -p "{prefix}/lib" "{prefix}/include" && cp lib/libGL.a "{prefix}/lib/" && cp -r include/GL include/GLES* "{prefix}/include/"')),
    # one instance for every library of a program, so its symbols stay visible; desktopgl.py links it
    "gl4es-shared": _github("ptitSeb/gl4es", "v1.1.6", commands=(
        'patch -p1 -N < "' + str(_GL4ES_PATCH) + '"',
        "sed -i 's/-fvisibility=hidden/-fvisibility=default/' CMakeLists.txt",
        'CC="{cc}" cmake -S . -B fca-build -DCMAKE_BUILD_TYPE=Release -DANDROID=ON -DNOX11=ON -DNOEGL=ON'
        ' -DSTATICLIB=ON -DNO_INIT_CONSTRUCTOR=ON -DDEFAULT_ES=2 -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY',
        "cmake --build fca-build -j 3",
        'mkdir -p "{prefix}/lib" "{prefix}/include" && cp lib/libGL.a "{prefix}/lib/" && cp -r include/GL include/GLES* include/gl4esinit.h "{prefix}/include/"',
        "sed -i 's/const GLchar\\* \\*string/const GLchar *const*string/' \"{prefix}/include/GL/glext.h\"")),
    "glu": _github("", "glu-9.0.3", url="https://gitlab.freedesktop.org/mesa/glu.git", needs=("gl4es-shared",), commands=(
        "for f in src/libutil/*.c src/libtess/*.c; do {cc} -O2 -fPIC -Iinclude -Isrc/include -I../../gl4es-shared-v1.1.6/prefix/include"
        " -DLIBRARYBUILD -include limits.h -c $f -o $(basename $f .c).o || exit 1; done",
        'mkdir -p "{prefix}/lib" "{prefix}/include/GL" && llvm-ar rcs "{prefix}/lib/libGLU.a" *.o && cp include/GL/glu.h "{prefix}/include/GL/"')),
    "lz4": _github("lz4/lz4", "v1.10.0", commands=(
        "cd lib && for f in *.c; do {cc} -O3 -fPIC -c $f || exit 1; done",
        'mkdir -p "{prefix}/lib" "{prefix}/include" && llvm-ar rcs "{prefix}/lib/liblz4.a" lib/*.o && cp lib/lz4*.h "{prefix}/include/"')),
    "lzo": _github("", "2.10", _PIC, url="https://www.oberhumer.com/opensource/lzo/download", archive="lzo-2.10.tar.gz"),
    "turbojpeg": _github("libjpeg-turbo/libjpeg-turbo", "3.1.3", "ENABLE_SHARED=OFF", _PIC),
    # no Fortran and no LAPACK: the BLAS routines SuperLU calls
    "openblas": _github("OpenMathLib/OpenBLAS", "v0.3.30", commands=tuple(
        "make -j3 TARGET=ARMV8 NOFORTRAN=1 NO_LAPACK=1 NO_SHARED=1 USE_THREAD=0 USE_LOCKING=1 HOSTCC=clang OSNAME=Android"
        ' BINARY=64 CC="{cc}" AR=llvm-ar RANLIB=llvm-ranlib PREFIX="{prefix}" ' + goal for goal in ("libs", "install"))),
    # a static library links no BLAS, but the configuration wants one named
    "superlu": _github("xiaoyeli/superlu", "v5.3.0", "XSDK_ENABLE_Fortran=OFF", "enable_internal_blaslib=OFF",
                       "TPL_BLAS_LIBRARIES=blas", "enable_tests=OFF", "enable_examples=OFF", _PIC),
    "jsonc": _github("json-c/json-c", "json-c-0.18-20240915", "BUILD_TESTING=OFF", "BUILD_APPS=OFF", _PIC),
    "mypaint": _github("mypaint/libmypaint", "v1.6.1", archive="releases/download/v1.6.1/libmypaint-1.6.1.tar.xz",
                       needs=("jsonc",), commands=(
        ": > config.h",
        "for f in brushmodes fifo helpers mypaint-brush mypaint-brush-settings mypaint-fixed-tiled-surface mypaint-mapping"
        " mypaint-rectangle mypaint-surface mypaint-tiled-surface mypaint mypaint-symmetry mypaint-matrix operationqueue"
        " rng-double tilemap; do [ -f $f.c ] || continue; {cc} -O3 -fPIC -I. -I../../jsonc-json-c-0.18-20240915/prefix/include/json-c"
        " -I../../jsonc-json-c-0.18-20240915/prefix/include -c $f.c -o $f.o || exit 1; done",
        'mkdir -p "{prefix}/lib" "{prefix}/include/libmypaint" && llvm-ar rcs "{prefix}/lib/libmypaint.a" *.o && cp *.h "{prefix}/include/libmypaint/"')),
    # OpenCV's own Android build, arm64 only
    "opencv": _github("opencv/opencv", "4.10.0", archive="releases/download/4.10.0/opencv-4.10.0-android-sdk.zip", commands=(
        # its CMake files find everything from a folder that has to be called sdk
        'mkdir -p "{prefix}/sdk" && cp -r sdk/native "{prefix}/sdk/"',
        'for a in armeabi-v7a x86 x86_64; do rm -rf "{prefix}/sdk/native/libs/$a" "{prefix}/sdk/native/staticlibs/$a" "{prefix}/sdk/native/3rdparty/libs/$a"; done')),
    # the decoder only: programs that play videos need nothing else
    "theora": _github("xiph/theora", "v1.2.0", needs=("ogg",), commands=(
        "for f in apiwrapper bitpack decapiwrapper decinfo decode dequant fragment huffdec idct info internal quant state;"
        ' do {cc} -O3 -fPIC -Iinclude -Ilib -I../../ogg-v1.3.6/prefix/include -c lib/$f.c -o $f.o || exit 1; done',
        'mkdir -p "{prefix}/lib" "{prefix}/include/theora" && llvm-ar rcs "{prefix}/lib/libtheoradec.a" *.o'
        ' && cp "{prefix}/lib/libtheoradec.a" "{prefix}/lib/libtheora.a" && cp "{prefix}/lib/libtheoradec.a" "{prefix}/lib/libtheoraenc.a"'
        ' && cp include/theora/*.h "{prefix}/include/theora/"')),
    "jpeg": _github("libjpeg-turbo/libjpeg-turbo", "3.2.2", "ENABLE_SHARED=OFF", "WITH_TURBOJPEG=OFF"),
    # no AV1 codec: enough for programs that link it but ship no AVIF images
    "libavif": _github("AOMediaCodec/libavif", "v1.4.2", "AVIF_LIBYUV=OFF", "AVIF_LIBSHARPYUV=OFF", "AVIF_LIBXML2=OFF",
                       "AVIF_BUILD_APPS=OFF", "AVIF_BUILD_TESTS=OFF",
                       "VCPKG_TARGET_TRIPLET=arm64-android"),  # installs the CMake package of a static build
    "flac": _github("xiph/flac", "1.5.0", "BUILD_PROGRAMS=OFF", "BUILD_EXAMPLES=OFF", "BUILD_TESTING=OFF",
                    "BUILD_DOCS=OFF", "INSTALL_MANPAGES=OFF", needs=("ogg",)),
    # the released header is configured for x86
    "mad": _github("", "0.15.1b", url="https://downloads.sourceforge.net/project/mad/libmad/0.15.1b",
                   archive="libmad-0.15.1b.tar.gz", commands=(
        "sed -i 's/define FPM_INTEL/define FPM_64BIT/' mad.h",
        "for f in version fixed bit timer stream frame synth decoder layer12 layer3 huffman;"
        " do {cc} -O3 -fPIC -DFPM_64BIT -include stdlib.h -I. -c $f.c -o $f.o || exit 1; done",
        'mkdir -p "{prefix}/lib" "{prefix}/include" && llvm-ar rcs "{prefix}/lib/libmad.a" *.o'
        ' && cp mad.h "{prefix}/include/"')),
    "uuid": _github("util-linux/util-linux", "v2.42.4", commands=(
        "for f in libuuid/src/clear libuuid/src/compare libuuid/src/copy libuuid/src/gen_uuid libuuid/src/isnull"
        " libuuid/src/pack libuuid/src/parse libuuid/src/unpack libuuid/src/unparse libuuid/src/uuid_time"
        " lib/md5 lib/sha1 lib/randutils;"
        " do {cc} -O2 -fPIC -D_GNU_SOURCE -include sys/file.h -D_PATH_LOCALSTATEDIR='\"/var\"' -DHAVE_NANOSLEEP -DHAVE_SYS_RANDOM_H -DHAVE_GETRANDOM -DHAVE_TLS"
        " -Iinclude -Ilibuuid/src -c $f.c -o $(basename $f).o || exit 1; done",
        'mkdir -p "{prefix}/lib" "{prefix}/include/uuid" && llvm-ar rcs "{prefix}/lib/libuuid.a" *.o'
        ' && cp libuuid/src/uuid.h "{prefix}/include/uuid/"')),
    "png": _github("pnggroup/libpng", "v1.6.59", "PNG_SHARED=OFF", "PNG_TESTS=OFF", "PNG_TOOLS=OFF"),
    "physfs": _github("icculus/physfs", "release-3.2.0", "PHYSFS_BUILD_SHARED=OFF", "PHYSFS_BUILD_TEST=OFF"),
    "fmt": _github("fmtlib/fmt", "12.2.1", "FMT_TEST=OFF"),
    "glm": _github("g-truc/glm", "1.0.3", "GLM_BUILD_TESTS=OFF"),
    "freetype": _github("freetype/freetype", "VER-2-15-0", "FT_DISABLE_HARFBUZZ=ON", "FT_DISABLE_BROTLI=ON",
                        "FT_DISABLE_BZIP2=ON"),
    "curl": _github("curl/curl", "curl-8_24_0", "CURL_ENABLE_SSL=OFF", "CURL_DISABLE_LDAP=ON", "CURL_USE_LIBPSL=OFF", "CURL_USE_LIBSSH2=OFF",
                    "BUILD_CURL_EXE=OFF", "BUILD_TESTING=OFF", "USE_LIBIDN2=OFF", "CURL_BROTLI=OFF",
                    "CURL_ZSTD=OFF", "USE_NGHTTP2=OFF"),
    "openal": _github("kcat/openal-soft", "1.24.3", "LIBTYPE=STATIC", "ALSOFT_UTILS=OFF", "ALSOFT_EXAMPLES=OFF"),
    "ogg": _github("xiph/ogg", "v1.3.6", "BUILD_TESTING=OFF"),
    "vorbis": _github("xiph/vorbis", "v1.3.7"),
    "qrencode": _github("fukuchi/libqrencode", "v4.1.1", "WITH_TOOLS=NO"),
    "minizip": _github("zlib-ng/minizip-ng", "4.0.10", "MZ_COMPAT=ON", "MZ_FETCH_LIBS=OFF", "MZ_ZSTD=OFF",
                       "MZ_LZMA=OFF", "MZ_BZIP2=OFF", "MZ_OPENSSL=OFF"),
    "libtorrentrasterbar": _github("arvidn/libtorrent", "v2.0.16"),
    "boost": _github("boostorg/boost", "boost-1.93.0", f"BOOST_INCLUDE_LIBRARIES={_BOOST}",
                     archive="releases/download/boost-1.93.0/boost-1.93.0-cmake.tar.xz"),
    "openssl": _github("openssl/openssl", "openssl-3.5.10", commands=(
        'perl Configure linux-aarch64 --prefix="{prefix}" --libdir=lib no-shared no-tests no-apps CC="{cc}"',
        "make -j3 build_libs", "make install_dev")),
    "botan": _github("randombit/botan", "3.14.1", commands=(
        'python3 configure.py --os=android --cpu=aarch64 --cc=clang --cc-bin="{cxx}" --prefix="{prefix}"'
        " --build-targets=static --without-documentation",
        "make -j3", "make install")),
    "argon2": _github("P-H-C/phc-winner-argon2", "20190702", commands=(
        "for f in argon2 core encoding thread ref blake2/blake2b;"
        " do {cc} -O3 -fPIC -Iinclude -Isrc -c src/$f.c -o $(basename $f).o || exit 1; done",
        'mkdir -p "{prefix}/lib" "{prefix}/include" && llvm-ar rcs "{prefix}/lib/libargon2.a" *.o'
        ' && cp include/argon2.h "{prefix}/include/"')),
    "pcsc": _github("LudovicRousseau/PCSC", "2.5.5", commands=(
        "sed 's/@VERSION@/2.5.5/' src/PCSC/pcsclite.h.in > src/PCSC/pcsclite.h",
        '{cc} -fPIC -Isrc/PCSC -c "' + str(_PCSC_STUB) + '" -o stub.o',
        'mkdir -p "{prefix}/lib" "{prefix}/include/PCSC" && llvm-ar rcs "{prefix}/lib/libpcsclite.a" stub.o'
        ' && cp src/PCSC/pcsclite.h src/PCSC/winscard.h src/PCSC/wintypes.h src/PCSC/reader.h "{prefix}/include/PCSC/"')),
    "libusb": _github("libusb/libusb", "v1.0.30", commands=(
        "for f in core descriptor hotplug io strerror sync os/linux_usbfs os/linux_netlink os/events_posix"
        " os/threads_posix; do {cc} -O2 -fPIC -Iandroid -Ilibusb -c libusb/$f.c -o $(basename $f).o || exit 1; done",
        'mkdir -p "{prefix}/lib" "{prefix}/include/libusb-1.0" && llvm-ar rcs "{prefix}/lib/libusb-1.0.a" *.o'
        ' && cp libusb/libusb.h "{prefix}/include/libusb-1.0/"')),
    "keyutils": _github("", "v1.6.3", url="https://git.kernel.org/pub/scm/linux/kernel/git/dhowells/keyutils.git",
                        commands=(
        """{cc} -O2 -fPIC -DPKGVERSION='"keyutils"' -DPKGBUILD='"fca"' -c keyutils.c -o keyutils.o""",
        'mkdir -p "{prefix}/lib" "{prefix}/include" && llvm-ar rcs "{prefix}/lib/libkeyutils.a" keyutils.o'
        ' && cp keyutils.h "{prefix}/include/"')),
    "glfw3": _github("glfw/glfw", "3.4", commands=(_provide("glfw"),), needs=("sdl2",)),
    "fca-gles": _github("", "1", url="local", commands=(_provide("gles"),)),
    "glew": _github("", "1", url="local", commands=(_provide("glew"),), needs=("opengl",)),
    "stb": _github("nothings/stb", "21866938dc8288aec83f31bb02e655a0d3847cd7", commands=(_provide("stb"),)),
    "sqlite3": _github("", "3.50.4", url="https://sqlite.org/2025", archive="sqlite-amalgamation-3500400.zip",
                       commands=(_provide("sqlite3"),)),
    "sdl2_gfx": _github("", "1.0.4", url="https://downloads.sourceforge.net/project/sdl2gfx",
                        archive="SDL2_gfx-1.0.4.tar.gz", commands=(_provide("sdl2_gfx"),), needs=("sdl2",)),
    "nlohmann_json": _github("nlohmann/json", "v3.12.0", "JSON_BuildTests=OFF"),
    "spdlog": _github("gabime/spdlog", "v1.15.3", "SPDLOG_BUILD_EXAMPLE=OFF"),
    "tinyxml2": _github("leethomason/tinyxml2", "11.0.0", "tinyxml2_BUILD_TESTING=OFF", _PIC),
    "box2d": _github("erincatto/box2d", "v2.4.1", "BOX2D_BUILD_UNIT_TESTS=OFF", "BOX2D_BUILD_TESTBED=OFF", _PIC),
    "enet": _github("lsalzman/enet", "v1.3.18", _PIC),
    "entt": _github("skypjack/entt", "v3.15.0", "ENTT_INSTALL=ON"),
    "pugixml": _github("zeux/pugixml", "v1.15", _PIC),
    "yaml-cpp": _github("jbeder/yaml-cpp", "0.8.0", "YAML_CPP_BUILD_TESTS=OFF", "YAML_CPP_BUILD_TOOLS=OFF", _PIC),
    "cglm": _github("recp/cglm", "v0.9.6", "CGLM_SHARED=OFF", "CGLM_STATIC=ON", _PIC),
    "assimp": _github("assimp/assimp", "v5.4.3", "ASSIMP_BUILD_TESTS=OFF", "ASSIMP_WARNINGS_AS_ERRORS=OFF",
                      "ASSIMP_BUILD_ZLIB=OFF", "ASSIMP_BUILD_ASSIMP_TOOLS=OFF", _PIC),
    "tomlplusplus": _github("marzer/tomlplusplus", "v3.4.0"),
    "cxxopts": _github("jarro2783/cxxopts", "v3.3.1", "CXXOPTS_BUILD_EXAMPLES=OFF", "CXXOPTS_BUILD_TESTS=OFF"),
    "tinyobjloader": _github("tinyobjloader/tinyobjloader", "v2.0.0rc13", _PIC),
    "libzip": _github("nih-at/libzip", "v1.11.4", "BUILD_TOOLS=OFF", "BUILD_REGRESS=OFF", "BUILD_EXAMPLES=OFF",
                      "BUILD_DOC=OFF", "ENABLE_BZIP2=OFF", "ENABLE_LZMA=OFF", "ENABLE_ZSTD=OFF", "ENABLE_OPENSSL=OFF",
                      "ENABLE_GNUTLS=OFF", "ENABLE_MBEDTLS=OFF", _PIC),
    "glad": _github("Dav1dde/glad", "v0.1.36", "GLAD_INSTALL=ON", "GLAD_PROFILE=core", "GLAD_API=gl=3.3", _PIC),
}
# the commit each tag or archive is expected to be
PINS = {
    "SDL2_gfx-1.0.4.tar.gz": "63e0e01addedc9df2f85b93a248f06e8a04affa014a835c2ea34bfe34e576262",
    "sqlite-amalgamation-3500400.zip": "1d3049dd0f830a025a53105fc79fd2ab9431aea99e137809d064d8ee8356b032",
    "sdl3": "4efb4a0d95e8187a77f2574d197e6843e483c5bf",
    "sdl2": "5d249570393f7a37e037abf22cd6012a4cc56a71",
    "sdl2_image": "12cb2e40330d256d9b1329647be8f366546d715c",
    "sdl2_mixer": "b208916aed9250fe434360e6c6a95f0697bb7b01",
    "sdl2_ttf": "2a891473eaf05ba1707a4b7913e6c4db7de7458a",
    "sdl3_image": "9c8724d8d375b5576571ab1da7dd4ae384406308",
    "sdl3_ttf": "a1ce3670aec736ecbf0936c43f2f0cc53aa61e5b",
    "sdl3_mixer": "53390b72d605efddbd7385e6fcfcef592e9d82c0",
    "opengl": "c9895df34cd466c23bc60c2bd3db3d87e98fcbe7",
    "gl4es-shared": "c9895df34cd466c23bc60c2bd3db3d87e98fcbe7",
    "freetype": "37515cf56ba3349656049edbed89ffc6f6466f2d",
    "png": "cd952f49f95bb27154ae77dbb103032d95f6e580",
    "ogg": "be05b13e98b048f0b5a0f5fa8ce514d56db5f822",
    "vorbis": "0657aee69dec8508a0011f47f3b69d7538e9d262",
    "openal": "dc7d7054a5b4f3bec1dc23a42fd616a0847af948",
    "glm": "8d1fd52e5ab5590e2c81768ace50c72bae28f2ed",
    "fmt": "208219daff58f2a7438f6931cc2ddc358acf33ef",
    "physfs": "eb3383b532c5f74bfeb42ec306ba2cf80eed988c",
    "lz4": "ebb370ca83af193212df4dcbadcc5d87bc0de2f0",
    "jpeg": "1c00544ba99ec151c3f4aa3c93c099f9079950cc",
    "curl": "e84766b621302deca6061aa5687a24e73bfaabbe",
    "glfw3": "7b6aead9fb88b3623e3b3725ebb42670cbe4c579",
    "stb": "21866938dc8288aec83f31bb02e655a0d3847cd7",
    "nlohmann_json": "55f93686c01528224f448c19128836e7df245f72",
    "spdlog": "6fa36017cfd5731d617e1a934f0e5ea9c4445b13",
    "tinyxml2": "9148bdf719e997d1f474be6bcc7943881046dba1",
    "box2d": "9ebbbcd960ad424e03e5de6e66a40764c16f51bc",
    "enet": "2662c0de09e36f2a2030ccc2c528a3e4c9e8138a",
    "entt": "d4014c74dc3793aba95ae354d6e23a026c2796db",
    "pugixml": "ee86beb30e4973f5feffe3ce63bfa4fbadf72f38",
    "yaml-cpp": "f7320141120f720aecc4c32be25586e7da9eb978",
    "cglm": "144d1e7c29b3b0c6dede7917a0476cc95248559c",
    "assimp": "c35200e38ea8f058812b83de2ef32c6093b0ece2",
    "tomlplusplus": "30172438cee64926dc41fdd9c11fb3ba5b2ba9de",
    "cxxopts": "44380e5a44706ab7347f400698c703eb2a196202",
    "tinyobjloader": "2945a967c5303b2c8c14174117c45f3302591150",
    "libzip": "6f8a0cdd24a0dc6cce9dac4a7679da784ab124ea",
    "glad": "1ecd45775d96f35170458e6b148eb0708967e402",
}
_ALIASES = {"glfw": "glfw3", "libpng": "png", "libcurl": "curl", "vorbisfile": "vorbis", "libqrencode": "qrencode",
            "libargon2": "argon2", "libmad": "mad", "libjpeg": "jpeg", "flac++": "flac", "avif": "libavif", "minizip-ng": "minizip", "libtorrent": "libtorrentrasterbar"}
_MISSING = tuple(map(re.compile, (
    r'package configuration file provided by\s+"([\w.+-]+)"',
    r'Package "([\w.+-]+)" couldn\'t be found',
    r"Could NOT find ([\w.+-]+)",
    r"Package ([\w.+-]+)(?: >= [\d.]+)? not found",
    r"No package '([\w.+-]+)' found",
    r"cmake_pkg_config Could not find pkg-config: '([\w.+-]+)'",
    r"(\w+?)_(?:INCLUDE_DIR|LIB)\w*(?: \(ADVANCED\))?\n\s+(?:used as include directory|linked by target)",
    r"Could not find ([A-Za-z0-9]+)_(?:INCLUDE|LIBRAR)\w* using",
    r"Could not find \w+ using the following names: ([\w.+-]+)",
)))


def missing(output: str) -> list[str]:
    """Recipes for the packages a configuration says it cannot find, in the order it says so."""
    found = sorted((match.start(), match[1].lower()) for pattern in _MISSING for match in pattern.finditer(output))
    return list(dict.fromkeys(name for name in (_ALIASES.get(name, name) for _, name in found) if name in RECIPES))


def unfound(cache: str) -> list[str]:
    """Recipes for the libraries a successful configuration looked for without requiring, and did not find."""
    found = re.findall(r"^(\w+?)_(?:LIB|LIBRARY)(?:_RELEASE|_DEBUG)?:\w+=\S*-NOTFOUND$", cache, re.M)
    # SDL is asked for as a package: only one that found neither version is left without
    if not re.search(r"^SDL[23]_DIR:PATH=(?!SDL)", cache, re.M):
        found += re.findall(r"^(SDL[23])_DIR:PATH=SDL[23]_DIR-NOTFOUND$", cache, re.M)
    names = (name.lower() for name in found)
    return list(dict.fromkeys(name for name in (_ALIASES.get(name, name) for name in names) if name in RECIPES))


def sources(name: str, root: Path) -> Path:
    recipe, target = RECIPES[name], root / "src"
    if (root / "fetched").is_file():
        return target
    shutil.rmtree(target, ignore_errors=True)
    root.mkdir(parents=True, exist_ok=True)
    pin = PINS.get(recipe["archive"] or name)
    if recipe["url"].startswith("local"):
        target.mkdir()
    elif recipe["archive"]:
        archive = root / "source.archive"
        urllib.request.urlretrieve(recipe["url"].removesuffix(".git") + "/" + recipe["archive"], archive)
        if pin and hashlib.sha256(archive.read_bytes()).hexdigest() != pin:
            raise ValueError(f"the download of {name} is not the expected file")
        if recipe["archive"].endswith(".zip"):
            with zipfile.ZipFile(archive) as package:
                package.extractall(root / "unpacked")
        else:
            with tarfile.open(archive) as package:
                package.extractall(root / "unpacked", filter="data")
        next((root / "unpacked").iterdir()).rename(target)
        archive.unlink()
    else:
        quiet = ["git", "-c", "advice.detachedHead=false"]
        by_commit = recipe["tag"] == pin
        steps = ([["init", "-q", str(target)], ["-C", str(target), "fetch", "-q", "--depth", "1", recipe["url"], pin],
                  ["-C", str(target), "checkout", "-q", "FETCH_HEAD"]] if by_commit else
                 [["clone", "-q", "--depth", "1", "--recurse-submodules", "--shallow-submodules", "--branch",
                   recipe["tag"], recipe["url"], str(target)]])
        for step in steps:
            done = subprocess.run([*quiet, *step], capture_output=True, text=True, errors="replace")
            if done.returncode:
                raise ValueError(f"cannot download {name}: {done.stderr[-500:]}")
        if pin and subprocess.run([*quiet, "-C", str(target), "rev-parse", "HEAD"], capture_output=True,
                                  text=True).stdout.strip() != pin:
            raise ValueError(f"the tag of {name} no longer is the expected commit")
    (root / "fetched").touch()
    return target


def folder(name: str) -> str:
    """Where a library is built; FCA's own parts are rebuilt when they change."""
    recipe = RECIPES[name]
    stamp = ""
    if any(str(_PROVIDE) in command for command in recipe["commands"]):
        compat = _PROVIDE.parent
        own = sorted(path for part in ("glfw", "gles") for path in (compat / part).rglob("*") if path.is_file())
        stamp = "-" + hashlib.sha256(b"".join(path.read_bytes() for path in (_PROVIDE, *own))).hexdigest()[:8]
    return f"{name}-{recipe['tag']}{stamp}"


def build(name: str, sysroot: Path, configuration) -> Path:
    recipe = RECIPES[name]
    root = Path(os.environ.get("FCA_DEPS", Path.home() / "fca-deps")) / "source-deps" / folder(name)
    prefix, done = root / "prefix", root / "installed"
    if done.is_file():
        return prefix
    needs = [build(needed, sysroot, configuration) for needed in recipe["needs"]]
    source = sources(name, root)
    with (root / "recipe.log").open("w") as log:
        def run(command, **options) -> None:
            if subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, **options).returncode:
                raise ValueError(f"cannot build {name}: see {root / 'recipe.log'}")

        if recipe["commands"]:
            compiler = f"--target=aarch64-linux-android28 --sysroot={sysroot}"
            for command in recipe["commands"]:
                run(command.format(cc=f"clang {compiler}", cxx=f"clang++ {compiler}", prefix=prefix),
                    shell=True, cwd=source)
        else:
            (root / "build").mkdir(exist_ok=True)
            dependency = configuration(source, root / "build", sysroot,
                                       (*recipe["settings"], f"CMAKE_INSTALL_PREFIX={prefix}"))
            dependency.prefixes += needs
            if not dependency.run():
                raise ValueError(f"cannot configure {name}: see {root / 'configure.log'}")
            run(["cmake", "--build", str(root / "build"), "-j", "3"])
            run(["cmake", "--install", str(root / "build")])
    done.touch()
    return prefix
