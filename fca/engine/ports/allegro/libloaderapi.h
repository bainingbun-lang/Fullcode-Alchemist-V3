#pragma once
#include <stdio.h>
#include <string.h>
#include <unistd.h>
static inline unsigned GetModuleFileNameA(void *module, char *buffer, unsigned size) {
    char cwd[4096];
    if (module || !getcwd(cwd,sizeof cwd)) return 0;
    int n = snprintf(buffer,size,"%s\\main",cwd);
    return n < 0 ? 0 : (unsigned)n < size ? (unsigned)n : size;
}
