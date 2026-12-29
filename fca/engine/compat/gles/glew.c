#include <GL/glew.h>
unsigned char glewExperimental;
unsigned int glewInit(void) { return GLEW_OK; }
const unsigned char *glewGetErrorString(unsigned int error) { return (const unsigned char *)""; }
const unsigned char *glewGetString(unsigned int name) { return (const unsigned char *)"2.2.0"; }
