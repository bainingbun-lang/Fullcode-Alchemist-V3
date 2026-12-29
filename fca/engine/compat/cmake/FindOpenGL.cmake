# The OpenGL component is desktop Linux without GLX. Projects ask for it to link OpenGL ES, so that is what
# they get; every other request goes to CMake's own module.
cmake_policy(SET CMP0057 NEW)  # projects with an old minimum version lack IN_LIST
if(NOT "OpenGL" IN_LIST OpenGL_FIND_COMPONENTS)
  include("${CMAKE_ROOT}/Modules/FindOpenGL.cmake")
  return()
endif()
foreach(_fca_pair OpenGL:GLESv3 EGL:EGL)
  string(REPLACE ":" ";" _fca_pair ${_fca_pair})
  list(GET _fca_pair 0 _fca_target)
  list(GET _fca_pair 1 _fca_library)
  if(NOT TARGET OpenGL::${_fca_target})
    add_library(OpenGL::${_fca_target} INTERFACE IMPORTED)
    set_target_properties(OpenGL::${_fca_target} PROPERTIES INTERFACE_LINK_LIBRARIES ${_fca_library})
  endif()
endforeach()
set(OpenGL_FOUND TRUE)
set(OPENGL_FOUND TRUE)
