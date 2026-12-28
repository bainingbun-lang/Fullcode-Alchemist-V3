# GLEW loads desktop OpenGL, which Android does not have. Projects that build for OpenGL ES still ask for it
# without using it; code that does use it then fails on its header, naming the real problem.
if(NOT TARGET GLEW::GLEW)
  add_library(GLEW::GLEW INTERFACE IMPORTED)
endif()
set(GLEW_FOUND TRUE)
