# GLEW loads desktop OpenGL, which Android does not have. Projects that build for OpenGL ES still ask for it
# without using it; code that does use it then fails on its header, naming the real problem.
find_library(FCA_GLEW_LIBRARY NAMES GLEW)
if(NOT TARGET GLEW::GLEW)
  add_library(GLEW::GLEW INTERFACE IMPORTED)
  if(FCA_GLEW_LIBRARY)
    set_target_properties(GLEW::GLEW PROPERTIES INTERFACE_LINK_LIBRARIES "${FCA_GLEW_LIBRARY}")
  endif()
endif()
if(FCA_GLEW_LIBRARY)
  set(GLEW_LIBRARIES "${FCA_GLEW_LIBRARY}")
  set(GLEW_LIBRARY "${FCA_GLEW_LIBRARY}")
endif()
set(GLEW_FOUND TRUE)
