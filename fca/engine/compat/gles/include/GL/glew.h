#pragma once
#include <GL/gl.h>
#define GLEW_OK 0
#define GLEW_VERSION 1
#define GLEW_VERSION_2_0 1
#define GLEW_VERSION_2_1 1
#define GLEW_VERSION_3_0 1
#define GLEW_VERSION_3_3 1
#ifdef __cplusplus
extern "C" {
#endif
extern unsigned char glewExperimental;
unsigned int glewInit(void);
const unsigned char *glewGetErrorString(unsigned int error);
const unsigned char *glewGetString(unsigned int name);
static inline unsigned char glewIsSupported(const char *name) { (void)name; return 1; }
#ifdef __cplusplus
}
#endif
