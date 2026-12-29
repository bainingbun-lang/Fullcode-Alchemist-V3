#pragma once
#include <stdbool.h>
#include <stdio.h>

typedef unsigned int chtype;
typedef struct { int y, x, delay; chtype attr, bg; bool keys; } WINDOW;
extern WINDOW *stdscr;
#ifndef LINES
#define LINES 30
#endif
#ifndef COLS
#define COLS 80
#endif
#define OK 0
#define ERR (-1)
#define TRUE 1
#define FALSE 0
#define KEY_DOWN 258
#define KEY_UP 259
#define KEY_LEFT 260
#define KEY_RIGHT 261
#define KEY_BACKSPACE 263
#define KEY_ENTER 343
#define KEY_RESIZE 410
#define KEY_MOUSE 409
typedef unsigned int mmask_t;
typedef struct { short id; int x, y, z; mmask_t bstate; } MEVENT;
#define BUTTON1_RELEASED 1u
#define BUTTON1_PRESSED 2u
#define BUTTON1_CLICKED 4u
#define ALL_MOUSE_EVENTS (BUTTON1_RELEASED | BUTTON1_PRESSED | BUTTON1_CLICKED)
mmask_t mousemask(mmask_t mask, mmask_t *old);
int getmouse(MEVENT *event);
#define COLORS 256
#define COLOR_PAIRS 256
#define COLOR_BLACK 0
#define COLOR_RED 1
#define COLOR_GREEN 2
#define COLOR_YELLOW 3
#define COLOR_BLUE 4
#define COLOR_MAGENTA 5
#define COLOR_CYAN 6
#define COLOR_WHITE 7
#define A_NORMAL 0
#define A_CHARTEXT 255u
#define A_COLOR 65280u
#define COLOR_PAIR(n) (((chtype)(n) & 255u) << 8)
#define PAIR_NUMBER(a) (((a) & A_COLOR) >> 8)
#define A_BOLD (1u << 16)
#define A_REVERSE (1u << 17)
#define A_STANDOUT A_REVERSE
#define A_UNDERLINE (1u << 18)
#define ACS_HLINE '-'
#define ACS_VLINE '|'
#define ACS_ULCORNER '+'
#define ACS_URCORNER '+'
#define ACS_LLCORNER '+'
#define ACS_LRCORNER '+'
#define ACS_BLOCK 219
#define ACS_UHALF 223
#define ACS_LHALF 220
#define ACS_LBLOCK 221
#define ACS_RBLOCK 222
#define ACS_BULLET '*'

WINDOW *initscr(void);
int endwin(void);
int refresh(void);
int erase(void);
int move(int y, int x);
int addch(chtype ch);
int addstr(const char *s);
int printw(const char *fmt, ...);
int wgetch(WINDOW *win);
int napms(int ms);
int init_pair(int pair, int fg, int bg);
int assume_default_colors(int fg, int bg);
int init_color(int n, int r, int g, int b);
int border(chtype l, chtype r, chtype t, chtype b, chtype tl, chtype tr, chtype bl, chtype br);
chtype inch(void);
int bkgd(chtype bg);
int attron(chtype a);
int attroff(chtype a);
int attrset(chtype a);
int curs_set(int mode);
int keypad(WINDOW *win, bool enabled);
int nodelay(WINDOW *win, bool enabled);
void wtimeout(WINDOW *win, int ms);
int halfdelay(int tenths);
#define timeout(ms) wtimeout(stdscr,ms)
#define clear() erase()
#define getch() wgetch(stdscr)
#define mvaddch(y,x,c) (move(y,x)==ERR ? ERR : addch(c))
#define mvaddstr(y,x,s) (move(y,x)==ERR ? ERR : addstr(s))
#define mvprintw(y,x,...) (move(y,x)==ERR ? ERR : printw(__VA_ARGS__))
#define mvinch(y,x) (move(y,x)==ERR ? (chtype)ERR : inch())
#define getmaxx(w) COLS
#define getmaxy(w) LINES
#define getmaxyx(w,row,col) do { (row)=LINES; (col)=COLS; } while(0)
#define getyx(w,row,col) do { (row)=(w)->y; (col)=(w)->x; } while(0)
#define box(w,v,h) border(v,v,h,h,0,0,0,0)
static inline int cbreak(void) { return OK; }
static inline int raw(void) { return OK; }
static inline int noecho(void) { return OK; }
static inline int savetty(void) { return OK; }
static inline int start_color(void) { return OK; }
static inline int use_default_colors(void) { return OK; }
static inline bool has_colors(void) { return true; }
static inline bool can_change_color(void) { return true; }
static inline int leaveok(WINDOW *w, bool flag) { (void)flag; return w == stdscr ? OK : ERR; }
static inline int scrollok(WINDOW *w, bool flag) { return w == stdscr && !flag ? OK : ERR; }
