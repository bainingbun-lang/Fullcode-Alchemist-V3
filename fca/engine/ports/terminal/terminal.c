#include <SDL.h>
#include <stdarg.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>
#include <fca_terminal.h>
#include "font.h"
#include <fca_folders.h>

enum { CW=12, CH=16, WIDTH=COLS*CW, GRID=LINES*CH, KW=WIDTH/12, KH=48, HEIGHT=GRID+4*KH };
static SDL_Window *window;
static SDL_Renderer *renderer;
static SDL_Texture *texture;
static Uint32 pixels[HEIGHT][WIDTH], palette[COLORS];
static struct { int fg, bg; } pairs[COLOR_PAIRS];
static chtype cells[LINES][COLS], visible[LINES][COLS];
static WINDOW screen;
WINDOW *stdscr = &screen;
static bool dirty, shift;
static int cursor;
static mmask_t mouse_mask;
static MEVENT mouse_event;
static bool pressed;
static SDL_threadID owner, program;
static bool started, holding, held, quitting;
static int output=-1, console=-1;
static const char *keys[] = {
    "1","2","3","4","5","6","7","8","9","0","Esc","Del",
    "q","w","e","r","t","y","u","i","o","p","Up","Tab",
    "a","s","d","f","g","h","j","k","l","Left","Down","Right",
    "z","x","c","v","b","n","m",".",",","Caps","Space","Enter"
};

static void fill(int x, int y, int w, int h, Uint32 color)
{
    for (int j=y; j<y+h; ++j)
        for (int i=x; i<x+w; ++i) pixels[j][i]=color;
}

static void glyph(int x, int y, unsigned ch, Uint32 color, bool bold)
{
    if (ch >= ACS_BLOCK && ch <= ACS_UHALF) {
        int w=(ch==ACS_LBLOCK || ch==ACS_RBLOCK) ? CW/2 : CW;
        int h=(ch==ACS_UHALF || ch==ACS_LHALF) ? CH/2 : CH;
        fill(x+(ch==ACS_RBLOCK ? w : 0),y+(ch==ACS_LHALF ? h : 0),w,h,color);
        return;
    }
    if (ch >= 128) ch='?';
    for (int i=0; i<5; ++i)
        for (int j=0; j<7; ++j)
            if (glyphs[ch][i] & (1<<j)) fill(x+2*i,y+2*j,2+bold,2,color);
}

static int letter(int c)
{
    return shift && c >= 'a' && c <= 'z' ? c-'a'+'A' : c;
}

static size_t printed(char *text, size_t size)
{
    if (output<0) return 0;
    fflush(stdout);
    fflush(stderr);
    off_t end=lseek(output,0,SEEK_END);
    if (end<=0) return 0;
    for (off_t at=0; at<end;) {
        ssize_t count=pread(output,text,size-1,at);
        if (count<=0 || write(console,text,count)!=count) break;
        at+=count;
    }
    ssize_t count=pread(output,text,size-1,end>(off_t)size-1 ? end-(off_t)size+1 : 0);
    if (ftruncate(output,0) || lseek(output,0,SEEK_SET)) return 0;
    text[count>0 ? count : 0]=0;
    return count>0 ? count : 0;
}

static void banner(void)
{
    const char *s="Toca o pulsa una tecla para salir";
    int len=SDL_strlen(s);
    fill(0,GRID,WIDTH,HEIGHT-GRID,0x243042);
    for (int i=0; i<len; ++i)
        glyph((WIDTH-len*CW)/2+i*CW,GRID+(HEIGHT-GRID-CH)/2,s[i],0xffffff,false);
}

static void keyboard(void)
{
    for (int k=0; k<48; ++k) {
        int x=k%12*KW, y=GRID+k/12*KH;
        const char *s=keys[k];
        int len=SDL_strlen(s);
        fill(x+1,y+1,KW-2,KH-2,k==45 && shift ? 0x167853 : len>1 ? 0x245073 : 0x243042);
        for (int i=0; i<len; ++i)
            glyph(x+(KW-len*CW)/2+i*CW,y+(KH-CH)/2,len==1 ? letter(*s) : s[i],0xffffff,false);
    }
}

int refresh(void)
{
    if (!renderer || !texture) return ERR;
    if (!holding) {
        char text[512];
        printed(text,sizeof(text));
    }
    if (!dirty) return OK;
    SDL_memcpy(visible,cells,sizeof(cells));
    for (int row=0; row<LINES; ++row) {
        for (int col=0; col<COLS; ++col) {
            chtype a=cells[row][col];
            int p=PAIR_NUMBER(a), x=col*CW, y=row*CH;
            bool reverse=(a&A_REVERSE)!=0;
            Uint32 fg=palette[reverse ? pairs[p].bg : pairs[p].fg];
            Uint32 bg=palette[reverse ? pairs[p].fg : pairs[p].bg];
            fill(x,y,CW,CH,bg);
            glyph(x,y,a&A_CHARTEXT,fg,a&A_BOLD);
            if ((a&A_UNDERLINE) || (cursor && screen.x==col && screen.y==row))
                fill(x,y+CH-2,CW,2,fg);
        }
    }
    if (holding) banner();
    else keyboard();
    if (SDL_UpdateTexture(texture,NULL,pixels,WIDTH*sizeof(Uint32)) < 0) return ERR;
    SDL_RenderClear(renderer);
    SDL_RenderCopy(renderer,texture,NULL,NULL);
    SDL_RenderPresent(renderer);
    dirty=false;
    return OK;
}

int endwin(void)
{
    if (texture) SDL_DestroyTexture(texture);
    if (renderer) SDL_DestroyRenderer(renderer);
    if (window) SDL_DestroyWindow(window);
    texture=NULL;
    renderer=NULL;
    window=NULL;
    SDL_Quit();
    return OK;
}

static bool display(void)
{
    SDL_SetHint(SDL_HINT_TOUCH_MOUSE_EVENTS,"0");
    if (SDL_Init(SDL_INIT_VIDEO) < 0) return false;
    window=SDL_CreateWindow("Terminal",SDL_WINDOWPOS_CENTERED,SDL_WINDOWPOS_CENTERED,WIDTH,HEIGHT,0);
    if (window) renderer=SDL_CreateRenderer(window,-1,0);
    if (renderer && SDL_RenderSetLogicalSize(renderer,WIDTH,HEIGHT)==0)
        texture=SDL_CreateTexture(renderer,SDL_PIXELFORMAT_RGB888,SDL_TEXTUREACCESS_STREAMING,WIDTH,HEIGHT);
    if (!texture) {
        endwin();
        return false;
    }
    owner=SDL_ThreadID();
    dirty=true;
    return true;
}

WINDOW *initscr(void)
{
    if (window) return stdscr;
    if (!display()) return NULL;
    started=true;
    mouse_mask=0;
    mouse_event.bstate=0;
    pressed=false;
    screen=(WINDOW){.delay=-1,.bg=' '};
    shift=false;
    cursor=1;
    for (int i=0; i<16; ++i) {
        Uint32 rest=i<8 ? 0 : 0x55;
        palette[i]=(i&1 ? 0xff : rest)<<16 | (i&2 ? 0xff : rest)<<8 | (i&4 ? 0xff : rest);
    }
    for (int i=16; i<232; ++i) {
        int c=i-16, r=c/36, g=c/6%6, b=c%6;
        palette[i]=(r ? 55+40*r : 0)<<16 | (g ? 55+40*g : 0)<<8 | (b ? 55+40*b : 0);
    }
    for (int i=232; i<256; ++i) palette[i]=(8+10*(i-232))*0x010101;
    init_pair(0,7,0);
    erase();
    refresh();
    return stdscr;
}

int init_color(int n, int r, int g, int b)
{
    if ((unsigned)n>=COLORS || (unsigned)r>1000 || (unsigned)g>1000 || (unsigned)b>1000) return ERR;
    palette[n]=((r*255/1000)<<16) | ((g*255/1000)<<8) | (b*255/1000);
    dirty=true;
    return OK;
}

int init_pair(int n, int fg, int bg)
{
    if ((unsigned)n>=COLOR_PAIRS || fg < -1 || bg < -1 || fg>=COLORS || bg>=COLORS) return ERR;
    pairs[n].fg=fg==-1 ? COLOR_WHITE : fg;
    pairs[n].bg=bg==-1 ? COLOR_BLACK : bg;
    dirty=true;
    return OK;
}

int assume_default_colors(int fg, int bg) { return init_pair(0,fg,bg); }

int move(int y, int x)
{
    if ((unsigned)y>=LINES || (unsigned)x>=COLS) return ERR;
    screen.x=x;
    screen.y=y;
    if (cursor) dirty=true;
    return OK;
}

int erase(void)
{
    for (int i=0; i<LINES; ++i)
        for (int j=0; j<COLS; ++j) cells[i][j]=screen.bg;
    dirty=true;
    return move(0,0);
}

int bkgd(chtype bg)
{
    if (!(bg&A_CHARTEXT)) bg|=' ';
    for (int i=0; i<LINES; ++i)
        for (int j=0; j<COLS; ++j)
            if (cells[i][j]==screen.bg) cells[i][j]=bg;
    screen.bg=bg;
    dirty=true;
    return OK;
}

int attrset(chtype a)
{
    screen.attr=a & ~A_CHARTEXT;
    return OK;
}

int attron(chtype a)
{
    if (a&A_COLOR) screen.attr &= ~A_COLOR;
    return attrset(screen.attr | a);
}

int attroff(chtype a) { return attrset(screen.attr & ~a); }
chtype inch(void) { return cells[screen.y][screen.x]; }

static int scroll_up(void)
{
    SDL_memmove(cells[0],cells[1],sizeof(cells)-sizeof(cells[0]));
    for (int x=0; x<COLS; ++x) cells[LINES-1][x]=screen.bg;
    return move(LINES-1,0);
}

int addch(chtype c)
{
    dirty=true;
    unsigned ch=c&A_CHARTEXT;
    if (ch=='\r') return move(screen.y,0);
    if (ch=='\b') return move(screen.y,screen.x-1);
    if (ch=='\t') {
        int count=8-screen.x%8;
        while (count--) if (addch(' ')==ERR) return ERR;
        return OK;
    }
    if (ch=='\n') {
        for (int x=screen.x; x<COLS; ++x) cells[screen.y][x]=screen.bg;
    } else {
        if (!(c&A_COLOR)) c|=screen.attr&A_COLOR;
        if (!(c&A_COLOR)) c|=screen.bg&A_COLOR;
        cells[screen.y][screen.x]=c | (screen.attr & ~A_COLOR);
        if (screen.x+1<COLS) return move(screen.y,screen.x+1);
    }
    if (holding && screen.y+1==LINES) return scroll_up();
    return move(screen.y+1,0);
}

int addstr(const char *s)
{
    while (*s) {
        unsigned ch=(unsigned char)*s++;
        bool wide=false;
        if (ch>=0xc2 && ch<=0xf4) {
            int count=ch<0xe0 ? 1 : ch<0xf0 ? 2 : 3;
            ch &= 0x7f >> (count+1);
            while (count && (*s & 0xc0)==0x80) {
                ch=(ch<<6) | (*s++ & 0x3f);
                --count;
            }
            if (count) ch='?';
            switch (ch) {
                case 0x2588: ch=ACS_BLOCK; break;
                case 0x2580: ch=ACS_UHALF; break;
                case 0x2584: ch=ACS_LHALF; break;
                case 0x258c: ch=ACS_LBLOCK; break;
                case 0x2590: ch=ACS_RBLOCK; break;
                case 0x2500: ch=ACS_HLINE; break;
                case 0x2502: ch=ACS_VLINE; break;
                case 0x2022: ch=ACS_BULLET; break;
                case 0x25b8: ch='>'; break;
                case 0x25c2: ch='<'; break;
                case 0x2550: ch='='; break;
                case 0x2551: ch=ACS_VLINE; break;
                case 0x2591: ch=':'; break;
                case 0x2592:
                case 0x2593: ch='#'; break;
                case 0x2605:
                case 0x2606:
                case 0x2620: ch='*'; break;
                case 0x3000: ch=' '; wide=true; break;
                case 0x1f6a9: ch='F'; wide=true; break;
                default:
                    if (ch>=0xff01 && ch<=0xff5e) { ch-=0xfee0; wide=true; }
                    else if (ch>=0x1f300 && ch<=0x1faff) { ch='*'; wide=true; }
                    else ch=(ch>=0x250c && ch<=0x254b) || (ch>=0x2552 && ch<=0x2570) ? '+' : '?';
                    break;
            }
        }
        if (addch(ch)==ERR || (wide && addch(' ')==ERR)) return ERR;
    }
    return OK;
}

static int formatted(const char *fmt, va_list args)
{
    char buf[LINES*COLS+1];
    int n=vsnprintf(buf,sizeof(buf),fmt,args);
    return n<0 || n>LINES*COLS ? ERR : addstr(buf);
}

int printw(const char *fmt, ...)
{
    va_list args;
    va_start(args,fmt);
    int result=formatted(fmt,args);
    va_end(args);
    return result;
}

int border(chtype l, chtype r, chtype t, chtype b, chtype tl, chtype tr, chtype bl, chtype br)
{
    int y=screen.y, x=screen.x;
    for (int i=1; i<COLS-1; ++i) {
        mvaddch(0,i,t ? t : '-');
        mvaddch(LINES-1,i,b ? b : '-');
    }
    for (int i=1; i<LINES-1; ++i) {
        mvaddch(i,0,l ? l : '|');
        mvaddch(i,COLS-1,r ? r : '|');
    }
    mvaddch(0,0,tl ? tl : '+');
    mvaddch(0,COLS-1,tr ? tr : '+');
    mvaddch(LINES-1,0,bl ? bl : '+');
    mvaddch(LINES-1,COLS-1,br ? br : '+');
    return move(y,x);
}

int curs_set(int mode)
{
    int previous=cursor;
    if ((unsigned)mode>2) return ERR;
    cursor=mode;
    dirty=true;
    return previous;
}

int keypad(WINDOW *win, bool enabled)
{
    if (!win) return ERR;
    win->keys=enabled;
    return OK;
}

void wtimeout(WINDOW *win, int ms) { if (win) win->delay=ms; }

int nodelay(WINDOW *win, bool enabled)
{
    if (!win) return ERR;
    wtimeout(win,enabled ? 0 : -1);
    return OK;
}

int halfdelay(int tenths)
{
    if (tenths<1 || tenths>255) return ERR;
    timeout(tenths*100);
    return OK;
}

int napms(int ms)
{
    if (ms<0) return ERR;
    SDL_Delay(ms);
    return OK;
}

static int touch_key(int x, int y)
{
    if (x<0 || x>=WIDTH || y<GRID || y>=HEIGHT) return ERR;
    int k=(y-GRID)/KH*12+x/KW;
    switch (k) {
        case 10: return 27;
        case 11: return screen.keys ? KEY_BACKSPACE : 8;
        case 22: return KEY_UP;
        case 23: return '\t';
        case 33: return KEY_LEFT;
        case 34: return KEY_DOWN;
        case 35: return KEY_RIGHT;
        case 45: shift=!shift; dirty=true; if (SDL_ThreadID()==owner) refresh(); return ERR;
        case 46: return ' ';
        case 47: return '\n';
        default: return letter(keys[k][0]);
    }
}

mmask_t mousemask(mmask_t mask, mmask_t *old)
{
    if (old) *old=mouse_mask;
    mouse_event.bstate=0;
    pressed=false;
    mouse_mask=mask & ALL_MOUSE_EVENTS;
    return mouse_mask;
}

int getmouse(MEVENT *event)
{
    if (!event || !mouse_event.bstate) return ERR;
    *event=mouse_event;
    mouse_event.bstate=0;
    return OK;
}

static int pointer(int x, int y, bool down)
{
    bool click=!down && pressed;
    pressed=down && x>=0 && x<WIDTH && y>=0 && y<GRID;
    if (x<0 || x>=WIDTH || y<0 || y>=GRID) return down ? touch_key(x,y) : ERR;
    mmask_t state=down ? BUTTON1_PRESSED : BUTTON1_RELEASED;
    if (click && (mouse_mask & BUTTON1_CLICKED)) state=BUTTON1_CLICKED;
    if (!(state & mouse_mask)) return ERR;
    mouse_event=(MEVENT){.x=x/CW,.y=y/CH,.bstate=state};
    return KEY_MOUSE;
}

static int key(SDL_Keysym sym)
{
    switch (sym.sym) {
        case SDLK_UP: return KEY_UP;
        case SDLK_DOWN: return KEY_DOWN;
        case SDLK_LEFT: return KEY_LEFT;
        case SDLK_RIGHT: return KEY_RIGHT;
        case SDLK_BACKSPACE: return screen.keys ? KEY_BACKSPACE : 8;
        case SDLK_KP_ENTER: return screen.keys ? KEY_ENTER : '\n';
        case SDLK_RETURN: return '\n';
        case SDLK_AC_BACK: return 27;
        default:
            if (sym.sym>127) return ERR;
            if (sym.sym>='a' && sym.sym<='z' && (sym.mod & KMOD_SHIFT)) return sym.sym-'a'+'A';
            return sym.sym;
    }
}

int wgetch(WINDOW *win)
{
    if (win!=stdscr || (SDL_ThreadID()==owner && refresh()==ERR)) return ERR;
    Uint32 start=SDL_GetTicks();
    for (;;) {
        SDL_Event event;
        int ms=win->delay;
        if (ms>0) {
            Uint32 elapsed=SDL_GetTicks()-start;
            if (elapsed>=(Uint32)ms) return ERR;
            ms-=(int)elapsed;
        }
        if (!(ms==0 ? SDL_PollEvent(&event) : SDL_WaitEventTimeout(&event,ms))) return ERR;
        int code=ERR;
        switch (event.type) {
            case SDL_QUIT: quitting=true; endwin(); exit(0);
            case SDL_KEYDOWN: code=key(event.key.keysym); break;
            case SDL_FINGERDOWN:
            case SDL_FINGERUP:
                code=pointer((int)(event.tfinger.x*WIDTH),(int)(event.tfinger.y*HEIGHT),event.type==SDL_FINGERDOWN);
                break;
            case SDL_MOUSEBUTTONDOWN:
            case SDL_MOUSEBUTTONUP:
                if (event.button.which!=SDL_TOUCH_MOUSEID && event.button.button==SDL_BUTTON_LEFT)
                    code=pointer(event.button.x,event.button.y,event.type==SDL_MOUSEBUTTONDOWN);
                break;
            case SDL_WINDOWEVENT:
                if (event.window.event==SDL_WINDOWEVENT_EXPOSED) {
                    dirty=true;
                    if (SDL_ThreadID()==owner) refresh();
                }
                break;
        }
        if (code!=ERR) return code;
    }
}

static bool blank(int row)
{
    for (int x=0; x<COLS; ++x)
        if ((cells[row][x]&A_CHARTEXT)!=' ' || (cells[row][x]&(A_COLOR|A_REVERSE))) return false;
    return true;
}

static void transcript(char *text, size_t size)
{
    while (size && SDL_isspace((unsigned char)text[size-1])) text[--size]=0;
    if (!size) return;
    int row=LINES;
    while (row && blank(row-1)) --row;
    screen.attr=0;
    screen.bg=' ';
    if (row==LINES) scroll_up();
    else move(row,0);
    char *out=text;
    for (char *in=text;; ++in) {
        unsigned char c=*in;
        if (c==27 || c=='\n' || !c) {
            *out=0;
            addstr(text);
            out=text;
            if (!c) return;
            if (c=='\n') addch('\n');
            else if (in[1]=='[') {
                char *first=in+2;
                for (in=first; *in && (*in<'@' || *in>'~'); ++in);
                if (*in=='J' && (*first=='2' || *first=='3')) erase();
                if (!*in) --in;
            } else if (in[1]) ++in;
        } else if (c>=32 || c=='\t' || c=='\r' || c=='\b') *out++=c;
    }
}

static void await(void)
{
    Uint32 ready=SDL_GetTicks()+700;
    int armed=0;
    SDL_PumpEvents();
    SDL_FlushEvents(SDL_KEYDOWN,SDL_MULTIGESTURE);
    for (;;) {
        SDL_Event event;
        if (!SDL_WaitEvent(&event)) return;
        bool late=SDL_TICKS_PASSED(SDL_GetTicks(),ready);
        switch (event.type) {
            case SDL_QUIT: return;
            case SDL_KEYDOWN: if (late && !event.key.repeat) armed=SDL_KEYUP; break;
            case SDL_FINGERDOWN: if (late) armed=SDL_FINGERUP; break;
            case SDL_MOUSEBUTTONDOWN:
                if (late && event.button.which!=SDL_TOUCH_MOUSEID) armed=SDL_MOUSEBUTTONUP;
                break;
            case SDL_WINDOWEVENT:
            case SDL_RENDER_TARGETS_RESET:
                dirty=true;
                refresh();
                break;
            default: if (armed && event.type==(Uint32)armed) return; break;
        }
    }
}

static void hold(void)
{
    static char text[LINES*COLS*2];
    if (held || quitting || SDL_ThreadID()!=program) return;
    held=true;
    size_t size=printed(text,sizeof(text));
    if (!started && !size) return;
    if (started ? !window && !display() : !initscr()) return;
    holding=true;
    if (started) SDL_memcpy(cells,visible,sizeof(cells));
    cursor=0;
    transcript(text,size);
    dirty=true;
    refresh();
    await();
    holding=false;
    endwin();
}

int __real_main(int argc, char **argv) __attribute__((weak));

int __wrap_main(int argc, char **argv)
{
    static bool registered;
    program=SDL_ThreadID();
    for (const char **folder=fca_folders; *folder; ++folder) mkdir(*folder,0700);
    started=held=quitting=false;
    if (output<0) {
        output=syscall(SYS_memfd_create,"fca-output",0);
        console=dup(1);
        if (output>=0 && console>=0) {
            dup2(output,1);
            dup2(output,2);
        }
    }
    if (!registered) registered=!atexit(hold);
    int result=__real_main(argc,argv);
    hold();
    return result;
}
