#pragma once
#include <errno.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>

#define OPTION_ARG_OPTIONAL 1
#define ARGP_KEY_ARG 0
#define ARGP_KEY_END 0x1000001
#define ARGP_KEY_NO_ARGS 0x1000002
#define ARGP_KEY_INIT 0x1000003
#define ARGP_KEY_SUCCESS 0x1000004
#define ARGP_KEY_FINI 0x1000007
#define ARGP_ERR_UNKNOWN E2BIG

struct argp_option {
    const char *name;
    int key;
    const char *arg;
    int flags;
    const char *doc;
    int group;
};
struct argp_state {
    void *input;
    int argc;
    char **argv;
};
struct argp {
    const struct argp_option *options;
    int (*parser)(int, char *, struct argp_state *);
    const char *args_doc, *doc;
};

static inline void argp_failure(const struct argp_state *state, int status, int err, const char *fmt, ...)
{
    (void)state;
    va_list args;
    va_start(args,fmt);
    vfprintf(stderr,fmt,args);
    va_end(args);
    if (err) fprintf(stderr," (%d)",err);
    fputc('\n',stderr);
    if (status) exit(status);
}

static inline int argp_parse(const struct argp *spec, int argc, char **argv, unsigned flags, int *index, void *input)
{
    if (argc>1 || flags) return ENOTSUP;
    struct argp_state state={input,argc,argv};
    int events[]={ARGP_KEY_INIT,ARGP_KEY_NO_ARGS,ARGP_KEY_END,ARGP_KEY_SUCCESS,ARGP_KEY_FINI};
    if (spec->parser) {
        for (unsigned i=0; i<sizeof(events)/sizeof(events[0]); ++i) {
            int result=spec->parser(events[i],NULL,&state);
            if (result && result!=ARGP_ERR_UNKNOWN) return result;
        }
    }
    if (index) *index=argc;
    return 0;
}
