# arm64 unless the caller asks for another architecture
if(NOT DEFINED FCA_ABI)
  set(FCA_ABI arm64-v8a)
  set(FCA_TRIPLE aarch64-linux-android)
  set(FCA_CLANG aarch64-linux-android)
  set(FCA_ARCH aarch64)
endif()
# CMake's own compile tests include this file again without the variables set above
list(APPEND CMAKE_TRY_COMPILE_PLATFORM_VARIABLES FCA_API FCA_APP_FLAGS FCA_SYSROOT FCA_LIBRARIES FCA_ABI FCA_TRIPLE FCA_CLANG FCA_ARCH)

set(CMAKE_SYSTEM_NAME Android)
set(CMAKE_SYSTEM_VERSION ${FCA_API})
if(FCA_ARCH STREQUAL "arm")
  set(CMAKE_SYSTEM_PROCESSOR armv7-a)
else()
  set(CMAKE_SYSTEM_PROCESSOR ${FCA_ARCH})
endif()
set(CMAKE_ANDROID_ARCH_ABI ${FCA_ABI})
set(ANDROID TRUE)
# a sysroot alone has no NDK sources, and SDL2 asks for one of them
if(NOT DEFINED ANDROID_NDK)
  set(ANDROID_NDK "${CMAKE_CURRENT_LIST_DIR}/ndk")
endif()
set(ANDROID_ABI ${FCA_ABI})
set(ANDROID_PLATFORM android-${FCA_API})
set(CMAKE_HOST_SYSTEM_NAME Linux)

# the compiler is already chosen here, so CMake must not look for an NDK or a gcc toolchain
set(__ANDROID_DETERMINE_COMPILER 1)
macro(__android_determine_compiler lang)
endmacro()

set(CMAKE_C_COMPILER clang)
set(CMAKE_CXX_COMPILER clang++)
set(CMAKE_C_COMPILER_TARGET ${FCA_CLANG}${FCA_API})
set(CMAKE_CXX_COMPILER_TARGET ${FCA_CLANG}${FCA_API})
set(CMAKE_ASM_COMPILER_TARGET ${FCA_CLANG}${FCA_API})
set(CMAKE_SYSROOT "${FCA_SYSROOT}")

set(_fca_bionic "-isystem ${CMAKE_CURRENT_LIST_DIR}/bionic -include ${CMAKE_CURRENT_LIST_DIR}/bionic/fca_bionic.h")
set(CMAKE_C_FLAGS_INIT "${_fca_bionic} -UBUILD_APPIMAGE ${FCA_APP_FLAGS}")
set(CMAKE_CXX_FLAGS_INIT "${_fca_bionic} -fno-strict-return -UBUILD_APPIMAGE ${FCA_APP_FLAGS}")

file(GLOB _fca_unwind "${FCA_SYSROOT}/../lib/clang/*/lib/linux/${FCA_ARCH}/libunwind.a")
set(CMAKE_EXE_LINKER_FLAGS_INIT "--unwindlib=none ${_fca_unwind} -L${FCA_LIBRARIES}")
set(CMAKE_SHARED_LINKER_FLAGS_INIT "--unwindlib=none ${_fca_unwind} -L${FCA_LIBRARIES}")
set(CMAKE_MODULE_LINKER_FLAGS_INIT "--unwindlib=none ${_fca_unwind} -L${FCA_LIBRARIES}")

set(CMAKE_LIBRARY_ARCHITECTURE ${FCA_TRIPLE})
# the API level stubs must win over the static libc and libz one directory up
list(PREPEND CMAKE_LIBRARY_PATH "${FCA_SYSROOT}/usr/lib/${FCA_TRIPLE}/${FCA_API}")
set(CMAKE_SYSTEM_LIBRARY_PATH /usr/lib/${FCA_TRIPLE}/${FCA_API} /usr/lib/${FCA_TRIPLE})

# appended: a dependency build passes its own roots, which must survive
list(APPEND CMAKE_FIND_ROOT_PATH ${FCA_PREFIXES})
# stand-ins for desktop packages that Android replaces
list(APPEND CMAKE_MODULE_PATH "${CMAKE_CURRENT_LIST_DIR}/cmake")
# desktop projects use headers they never link to, because there everything lives in /usr/include
foreach(_fca_prefix IN LISTS FCA_PREFIXES)
  list(APPEND CMAKE_C_STANDARD_INCLUDE_DIRECTORIES "${_fca_prefix}/include")
  list(APPEND CMAKE_CXX_STANDARD_INCLUDE_DIRECTORIES "${_fca_prefix}/include")
  # some name the library alone, as if it sat in /usr/lib
  foreach(_fca_kind EXE SHARED MODULE)
    string(APPEND CMAKE_${_fca_kind}_LINKER_FLAGS_INIT " -L${_fca_prefix}/lib")
  endforeach()
endforeach()
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY BOTH)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE BOTH)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE BOTH)
# pkg-config would answer with the libraries of the machine that builds
set(ENV{PKG_CONFIG_LIBDIR} "${FCA_LIBRARIES}/pkgconfig")
set(ENV{PKG_CONFIG_PATH} "")
# cmake_pkg_config does not look in CMAKE_PREFIX_PATH
foreach(_fca_prefix IN LISTS FCA_PREFIXES)
  set(ENV{PKG_CONFIG_PATH} "$ENV{PKG_CONFIG_PATH}:${_fca_prefix}/lib/pkgconfig")
endforeach()
if(DEFINED ENV{PREFIX})
  set(CMAKE_IGNORE_PREFIX_PATH "$ENV{PREFIX}")
  set(CMAKE_IGNORE_PATH "$ENV{PREFIX}/include;$ENV{PREFIX}/lib")
else()
  # on a desktop host, keep its own libraries out of the Android build
  set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
  set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
  set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
endif()


if(FCA_STATIC_DEPS AND CMAKE_BINARY_DIR MATCHES "/_deps/(${FCA_STATIC_DEPS})/")
  get_property(_fca_static GLOBAL PROPERTY FCA_STATIC_LIBRARIES)
  if(NOT _fca_static)
    set_property(GLOBAL PROPERTY FCA_STATIC_LIBRARIES ON)
    function(add_library name)
      set(_args ${ARGN})
      # IN_LIST is unavailable under the old policies some dependencies ask for
      list(FIND _args "IMPORTED" _imported)
      if(_imported EQUAL -1)
        list(TRANSFORM _args REPLACE "^SHARED$" "STATIC")
      endif()
      _add_library(${name} ${_args})
    endfunction()
  endif()
endif()
