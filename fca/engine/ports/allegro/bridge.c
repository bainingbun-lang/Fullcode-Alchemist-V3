#include "allegro5/allegro.h"
#include <stdarg.h>
#include <stdlib.h>

static SDL_Renderer *renderer;
static SDL_Window *window;
static int flags, width, height;
static ALLEGRO_MOUSE_STATE mouse;

bool al_init(void) {
    SDL_SetHint(SDL_HINT_TOUCH_MOUSE_EVENTS, "1");
    return SDL_Init(SDL_INIT_VIDEO | SDL_INIT_TIMER) == 0;
}
void al_uninstall_system(void) { SDL_Quit(); }
double al_get_time(void) { return (double)SDL_GetPerformanceCounter()/SDL_GetPerformanceFrequency(); }
void al_rest(double sec) { if (sec > 0) SDL_Delay(ceil(sec*1000)); }
void al_set_new_display_flags(int f) { flags=f; }
ALLEGRO_DISPLAY *al_create_display(int w,int h) {
    if (window) return NULL;
    window=SDL_CreateWindow("Allegro",SDL_WINDOWPOS_CENTERED,SDL_WINDOWPOS_CENTERED,w,h,flags);
    if (!window) return NULL;
    renderer=SDL_CreateRenderer(window,-1,0);
    if (!renderer) {
        SDL_DestroyWindow(window);
        window=NULL;
        return NULL;
    }
    SDL_RenderSetLogicalSize(renderer,w,h);
    SDL_SetRenderDrawBlendMode(renderer,SDL_BLENDMODE_BLEND);
    width=w;
    height=h;
    return window;
}
void al_destroy_display(ALLEGRO_DISPLAY *d) {
    if (!d || d!=window) return;
    SDL_DestroyRenderer(renderer);
    SDL_DestroyWindow(window);
    renderer=NULL;
    window=NULL;
}
int al_get_display_width(ALLEGRO_DISPLAY *d) { return d ? width : 0; }
int al_get_display_height(ALLEGRO_DISPLAY *d) { return d ? height : 0; }
void al_flip_display(void) { SDL_RenderPresent(renderer); }
ALLEGRO_COLOR al_map_rgba(unsigned char r,unsigned char g,unsigned char b,unsigned char a) {
    return (SDL_Color){r,g,b,a};
}
static void color(SDL_Color c) { SDL_SetRenderDrawColor(renderer,c.r,c.g,c.b,c.a); }
void al_clear_to_color(SDL_Color c) { color(c); SDL_RenderClear(renderer); }
bool al_init_primitives_addon(void) { return true; }
void al_draw_pixel(float x,float y,SDL_Color c) {
    color(c);
    SDL_RenderDrawPointF(renderer,x,y);
}
void al_draw_line(float x,float y,float u,float v,SDL_Color c,float t) {
    color(c);
    int n=t>1 ? ceilf(t) : 1;
    float len=hypotf(v-y,u-x);
    for (int i=0;i<n;i++) {
        float k=len ? (i-(n-1)*.5f)/len : 0;
        float dx=(v-y)*k,dy=(x-u)*k;
        SDL_RenderDrawLineF(renderer,x+dx,y+dy,u+dx,v+dy);
    }
}
void al_draw_rectangle(float x,float y,float u,float v,SDL_Color c,float t) {
    al_draw_line(x,y,u,y,c,t);
    al_draw_line(x,v,u,v,c,t);
    al_draw_line(x,y,x,v,c,t);
    al_draw_line(u,y,u,v,c,t);
}
void al_draw_filled_rectangle(float x,float y,float u,float v,SDL_Color c) {
    SDL_FRect r={fminf(x,u),fminf(y,v),fabsf(u-x),fabsf(v-y)};
    color(c);
    SDL_RenderFillRectF(renderer,&r);
}
void al_draw_circle(float x,float y,float r,SDL_Color c,float t) {
    int n=ceilf(2*M_PI*r);
    for (int i=0;i<n;i++) {
        float a=i*2*M_PI/n,b=(i+1)*2*M_PI/n;
        al_draw_line(x+r*cosf(a),y+r*sinf(a),x+r*cosf(b),y+r*sinf(b),c,t);
    }
}
void al_draw_filled_circle(float x,float y,float r,SDL_Color c) {
    color(c);
    for (int i=-floorf(r);i<=r;i++) {
        float w=sqrtf(r*r-i*i);
        SDL_RenderDrawLineF(renderer,x-w,y+i,x+w,y+i);
    }
}
int al_get_bitmap_width(SDL_Texture *b) {
    int w=0;
    SDL_QueryTexture(b,NULL,NULL,&w,NULL);
    return w;
}
int al_get_bitmap_height(SDL_Texture *b) {
    int h=0;
    SDL_QueryTexture(b,NULL,NULL,NULL,&h);
    return h;
}
void al_draw_scaled_bitmap(SDL_Texture *b,float sx,float sy,float sw,float sh,
                           float x,float y,float w,float h,int flip) {
    SDL_Rect src={sx,sy,sw,sh};
    SDL_FRect dst={x,y,w,h};
    SDL_RenderCopyExF(renderer,b,&src,&dst,0,NULL,flip);
}
void al_draw_bitmap(SDL_Texture *b,float x,float y,int flip) {
    if (!b) return;
    SDL_FRect dst={x,y,al_get_bitmap_width(b),al_get_bitmap_height(b)};
    SDL_RenderCopyExF(renderer,b,NULL,&dst,0,NULL,flip);
}
void al_draw_tinted_bitmap(SDL_Texture *b,SDL_Color c,float x,float y,int flip) {
    if (!b) return;
    SDL_SetTextureColorMod(b,c.r,c.g,c.b);
    SDL_SetTextureAlphaMod(b,c.a);
    al_draw_bitmap(b,x,y,flip);
    SDL_SetTextureColorMod(b,255,255,255);
    SDL_SetTextureAlphaMod(b,255);
}
#ifdef FCA_SDL2_IMAGE
#include <SDL_image.h>
bool al_init_image_addon(void) { return (IMG_Init(IMG_INIT_PNG)&IMG_INIT_PNG)!=0; }
void al_shutdown_image_addon(void) { IMG_Quit(); }
ALLEGRO_BITMAP *al_load_bitmap(const char *file) { return IMG_LoadTexture(renderer,file); }
#endif
#ifdef FCA_SDL2_TTF
#include <SDL_ttf.h>
bool al_init_font_addon(void) { return TTF_WasInit() || TTF_Init()==0; }
bool al_init_ttf_addon(void) { return al_init_font_addon(); }
void al_shutdown_ttf_addon(void) { TTF_Quit(); }
ALLEGRO_FONT *al_load_ttf_font(const char *file,int size,int options) {
    return TTF_OpenFont(file,abs(size));
}
void al_destroy_font(ALLEGRO_FONT *font) { if (font) TTF_CloseFont(font); }
int al_get_font_line_height(const ALLEGRO_FONT *font) { return font ? TTF_FontLineSkip(font) : 0; }
int al_get_text_width(const ALLEGRO_FONT *font,const char *s) {
    int w=0;
    if (font) TTF_SizeUTF8((TTF_Font *)font,s,&w,NULL);
    return w;
}
void al_draw_text(const ALLEGRO_FONT *font,SDL_Color c,float x,float y,int align,const char *s) {
    if (!font || !s || !*s) return;
    SDL_Surface *surface=TTF_RenderUTF8_Blended((TTF_Font *)font,s,c);
    if (!surface) return;
    SDL_Texture *tex=SDL_CreateTextureFromSurface(renderer,surface);
    if (align&ALLEGRO_ALIGN_RIGHT) x-=surface->w;
    else if (align&ALLEGRO_ALIGN_CENTER) x-=surface->w*.5f;
    al_draw_bitmap(tex,x,y,0);
    SDL_DestroyTexture(tex);
    SDL_FreeSurface(surface);
}
void al_draw_textf(const ALLEGRO_FONT *font,SDL_Color c,float x,float y,int align,const char *fmt,...) {
    va_list args,copy;
    va_start(args,fmt);
    va_copy(copy,args);
    int n=vsnprintf(NULL,0,fmt,copy);
    va_end(copy);
    char *s=n>0 ? malloc((size_t)n+1) : NULL;
    if (s) {
        vsnprintf(s,(size_t)n+1,fmt,args);
        al_draw_text(font,c,x,y,align,s);
        free(s);
    }
    va_end(args);
}
void al_draw_multiline_text(const ALLEGRO_FONT *font,SDL_Color c,float x,float y,
                            float w,float step,int align,const char *s) {
    if (!font || !s) return;
    if (step<=0) step=al_get_font_line_height(font);
    char *buffer=SDL_strdup(s);
    if (!buffer) return;
    char *line=buffer;
    while (*line) {
        char *end=line;
        for (;;) {
            char *next=end+strcspn(end," \n");
            char sep=*next;
            *next=0;
            int length=al_get_text_width(font,line);
            *next=sep;
            if (end!=line && length>w) {
                end--;
                break;
            }
            end=next;
            if (sep!=' ') break;
            end++;
        }
        bool last=!*end;
        *end=0;
        al_draw_text(font,c,x,y,align,line);
        if (last) break;
        y+=step;
        line=end+1;
    }
    SDL_free(buffer);
}
#endif

struct ALLEGRO_EVENT_SOURCE { ALLEGRO_TIMER *timer; };
struct ALLEGRO_TIMER {
    ALLEGRO_EVENT_SOURCE source;
    double period,next;
    Sint64 count;
    bool running;
    ALLEGRO_TIMER *link;
};
typedef struct Subscription {
    ALLEGRO_EVENT_SOURCE *source;
    struct Subscription *next;
} Subscription;
typedef struct Pending {
    ALLEGRO_EVENT event;
    struct Pending *next;
} Pending;
struct ALLEGRO_EVENT_QUEUE {
    Subscription *sources;
    Pending *first,*last;
    ALLEGRO_EVENT_QUEUE *link;
};
static ALLEGRO_EVENT_QUEUE *queues;
static ALLEGRO_TIMER *timers;
static ALLEGRO_EVENT_SOURCE keyboard_source,mouse_source,display_source;
static ALLEGRO_KEYBOARD_STATE keys;

bool al_install_keyboard(void) { return SDL_WasInit(SDL_INIT_VIDEO)!=0; }
bool al_install_mouse(void) { return SDL_WasInit(SDL_INIT_VIDEO)!=0; }
ALLEGRO_EVENT_SOURCE *al_get_display_event_source(ALLEGRO_DISPLAY *d) { return d ? &display_source : NULL; }
ALLEGRO_EVENT_SOURCE *al_get_keyboard_event_source(void) { return &keyboard_source; }
ALLEGRO_EVENT_SOURCE *al_get_mouse_event_source(void) { return &mouse_source; }
ALLEGRO_EVENT_SOURCE *al_get_timer_event_source(ALLEGRO_TIMER *t) { return &t->source; }
ALLEGRO_EVENT_QUEUE *al_create_event_queue(void) {
    ALLEGRO_EVENT_QUEUE *q=calloc(1,sizeof *q);
    if (q) {
        q->link=queues;
        queues=q;
    }
    return q;
}
void al_register_event_source(ALLEGRO_EVENT_QUEUE *q,ALLEGRO_EVENT_SOURCE *s) {
    if (!q || !s) return;
    for (Subscription *p=q->sources;p;p=p->next) if (p->source==s) return;
    Subscription *p=malloc(sizeof *p);
    if (p) {
        *p=(Subscription){s,q->sources};
        q->sources=p;
    }
}
void al_unregister_event_source(ALLEGRO_EVENT_QUEUE *q,ALLEGRO_EVENT_SOURCE *s) {
    for (Subscription **p=&q->sources;*p;p=&(*p)->next) {
        if ((*p)->source!=s) continue;
        Subscription *old=*p;
        *p=old->next;
        free(old);
        break;
    }
    if (!s->timer) return;
    q->last=NULL;
    for (Pending **p=&q->first;*p;) {
        Pending *item=*p;
        if (item->event.type==ALLEGRO_EVENT_TIMER && item->event.timer.source==s->timer) {
            *p=item->next;
            free(item);
        } else {
            q->last=item;
            p=&item->next;
        }
    }
}
static void clear(ALLEGRO_EVENT_QUEUE *q) {
    while (q->first) {
        Pending *p=q->first;
        q->first=p->next;
        free(p);
    }
    q->last=NULL;
}
void al_destroy_event_queue(ALLEGRO_EVENT_QUEUE *q) {
    if (!q) return;
    for (ALLEGRO_EVENT_QUEUE **p=&queues;*p;p=&(*p)->link) {
        if (*p!=q) continue;
        *p=q->link;
        clear(q);
        while (q->sources) al_unregister_event_source(q,q->sources->source);
        free(q);
        return;
    }
}
static void emit(ALLEGRO_EVENT_SOURCE *s,ALLEGRO_EVENT e) {
    for (ALLEGRO_EVENT_QUEUE *q=queues;q;q=q->link) {
        for (Subscription *p=q->sources;p;p=p->next) {
            if (p->source!=s) continue;
            Pending *item=calloc(1,sizeof *item);
            if (!item) return;
            item->event=e;
            if (q->last) q->last->next=item;
            else q->first=item;
            q->last=item;
            break;
        }
    }
}
ALLEGRO_TIMER *al_create_timer(double sec) {
    if (!(sec>0)) return NULL;
    ALLEGRO_TIMER *t=calloc(1,sizeof *t);
    if (t) {
        t->period=sec;
        t->source.timer=t;
        t->link=timers;
        timers=t;
    }
    return t;
}
void al_destroy_timer(ALLEGRO_TIMER *t) {
    if (!t) return;
    for (ALLEGRO_EVENT_QUEUE *q=queues;q;q=q->link) al_unregister_event_source(q,&t->source);
    for (ALLEGRO_TIMER **p=&timers;*p;p=&(*p)->link) {
        if (*p!=t) continue;
        *p=t->link;
        free(t);
        return;
    }
}
void al_start_timer(ALLEGRO_TIMER *t) {
    if (!t->running) t->next=al_get_time()+t->period;
    t->running=true;
}
void al_stop_timer(ALLEGRO_TIMER *t) { t->running=false; }
void al_set_timer_speed(ALLEGRO_TIMER *t,double sec) {
    if (!(sec>0)) return;
    t->period=sec;
    t->next=al_get_time()+sec;
}
static double tick(void) {
    double now=al_get_time(),delay=1;
    for (ALLEGRO_TIMER *t=timers;t;t=t->link) {
        if (!t->running) continue;
        if (now>=t->next) {
            double ticks=1+floor((now-t->next)/t->period);
            t->count+=(Sint64)ticks;
            t->next+=ticks*t->period;
            ALLEGRO_EVENT e={.timer={ALLEGRO_EVENT_TIMER,t,t->count}};
            emit(&t->source,e);
        }
        delay=fmin(delay,t->next-now);
    }
    return delay;
}
Sint64 al_get_timer_count(const ALLEGRO_TIMER *t) { tick(); return t->count; }
static void dispatch(SDL_Event *s) {
    ALLEGRO_EVENT e={0};
    switch (s->type) {
    case SDL_WINDOWEVENT:
        if (s->window.event!=SDL_WINDOWEVENT_CLOSE) return;
        break;
    case SDL_QUIT:
        break;
    case SDL_KEYDOWN:
    case SDL_KEYUP: {
        int k=s->key.keysym.scancode;
        if (k==SDL_SCANCODE_AC_BACK) k=SDL_SCANCODE_ESCAPE;
        if (k<0 || k>=SDL_NUM_SCANCODES || s->key.repeat) return;
        keys.keys[k]=s->type==SDL_KEYDOWN;
        e.keyboard.type=keys.keys[k] ? ALLEGRO_EVENT_KEY_DOWN : ALLEGRO_EVENT_KEY_UP;
        e.keyboard.display=window;
        e.keyboard.keycode=k;
        e.keyboard.modifiers=s->key.keysym.mod;
        emit(&keyboard_source,e);
        return;
    }
    case SDL_MOUSEBUTTONDOWN:
    case SDL_MOUSEBUTTONUP:
    case SDL_MOUSEMOTION:
    case SDL_MOUSEWHEEL:
        e.mouse.display=window;
        e.mouse.type=ALLEGRO_EVENT_MOUSE_AXES;
        if (s->type==SDL_MOUSEWHEEL) {
            e.mouse.dz=s->wheel.y;
            mouse.z+=e.mouse.dz;
        } else if (s->type==SDL_MOUSEMOTION) {
            e.mouse.dx=s->motion.x-mouse.x;
            e.mouse.dy=s->motion.y-mouse.y;
            mouse.x=s->motion.x;
            mouse.y=s->motion.y;
        } else {
            bool down=s->type==SDL_MOUSEBUTTONDOWN;
            int b=s->button.button;
            if (b<1 || b>31) return;
            e.mouse.type=down ? ALLEGRO_EVENT_MOUSE_BUTTON_DOWN : ALLEGRO_EVENT_MOUSE_BUTTON_UP;
            e.mouse.button=b==SDL_BUTTON_RIGHT ? 2 : b==SDL_BUTTON_MIDDLE ? 3 : b;
            mouse.x=s->button.x;
            mouse.y=s->button.y;
            if (down) mouse.buttons|=SDL_BUTTON(e.mouse.button);
            else mouse.buttons&=~SDL_BUTTON(e.mouse.button);
        }
        e.mouse.x=mouse.x;
        e.mouse.y=mouse.y;
        e.mouse.z=mouse.z;
        emit(&mouse_source,e);
        return;
    default:
        return;
    }
    e.display.type=ALLEGRO_EVENT_DISPLAY_CLOSE;
    e.display.source=window;
    emit(&display_source,e);
}
static double pump(void) {
    SDL_Event s;
    while (SDL_PollEvent(&s)) dispatch(&s);
    return tick();
}
void al_get_keyboard_state(ALLEGRO_KEYBOARD_STATE *k) { pump(); *k=keys; }
bool al_key_down(const ALLEGRO_KEYBOARD_STATE *k,int code) {
    return code>=0 && code<SDL_NUM_SCANCODES && k->keys[code];
}
void al_get_mouse_state(ALLEGRO_MOUSE_STATE *m) { pump(); *m=mouse; }
bool al_mouse_button_down(const ALLEGRO_MOUSE_STATE *m,int b) {
    return b>0 && b<=31 && (m->buttons&SDL_BUTTON(b));
}
bool al_set_mouse_z(int z) { mouse.z=z; return true; }
bool al_is_event_queue_empty(ALLEGRO_EVENT_QUEUE *q) { pump(); return !q->first; }
void al_flush_event_queue(ALLEGRO_EVENT_QUEUE *q) { pump(); clear(q); }
static bool take(ALLEGRO_EVENT_QUEUE *q,ALLEGRO_EVENT *e,double deadline) {
    for (;;) {
        double delay=pump();
        if (q->first) {
            Pending *p=q->first;
            if (e) *e=p->event;
            q->first=p->next;
            if (!q->first) q->last=NULL;
            free(p);
            return true;
        }
        delay=fmin(delay,deadline-al_get_time());
        if (deadline<=al_get_time()) return false;
        if (delay<=0) continue;
        SDL_Event s;
        if (SDL_WaitEventTimeout(&s,ceil(delay*1000))) dispatch(&s);
    }
}
bool al_get_next_event(ALLEGRO_EVENT_QUEUE *q,ALLEGRO_EVENT *e) { return take(q,e,0); }
void al_wait_for_event(ALLEGRO_EVENT_QUEUE *q,ALLEGRO_EVENT *e) { take(q,e,INFINITY); }
bool al_wait_for_event_timed(ALLEGRO_EVENT_QUEUE *q,ALLEGRO_EVENT *e,float timeout) {
    return take(q,e,al_get_time()+timeout);
}
