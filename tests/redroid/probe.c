typedef struct {
    int width, height, stride, format;
    unsigned *bits;
    unsigned reserved[6];
} Buffer;

extern int ANativeWindow_setBuffersGeometry(void *, int, int, int);
extern int ANativeWindow_lock(void *, Buffer *, void *);
extern int ANativeWindow_unlockAndPost(void *);

static void draw(void *activity, void *window) {
    Buffer b;
    if (ANativeWindow_setBuffersGeometry(window, 0, 0, 1) ||
        ANativeWindow_lock(window, &b, 0))
        return;
#ifdef __aarch64__
    unsigned color = 0xff72ce20;
#else
    unsigned color = 0xffec7720;
#endif
    for (int y = 0; y < b.height; y++)
        for (int x = 0; x < b.width; x++)
            b.bits[y * b.stride + x] = (x * 3 / b.width == 1) ? color : 0xff23180c;
    ANativeWindow_unlockAndPost(window);
}

typedef struct {
    void (*lifecycle[7])(void);
    void (*created)(void *, void *);
    void (*resized)(void *, void *);
    void (*redraw)(void *, void *);
} Callbacks;

void ANativeActivity_onCreate(Callbacks **activity, void *state, unsigned long size) {
    (*activity)->created = draw;
    (*activity)->resized = draw;
    (*activity)->redraw = draw;
}
