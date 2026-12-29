#pragma once
#include <SDL.h>
#include <stdbool.h>
#include <math.h>
#include <stdio.h>
#ifdef __cplusplus
extern "C" {
#endif

typedef SDL_Color ALLEGRO_COLOR;
typedef SDL_Texture ALLEGRO_BITMAP;
typedef SDL_Window ALLEGRO_DISPLAY;
typedef struct _TTF_Font ALLEGRO_FONT;
typedef struct ALLEGRO_TIMER ALLEGRO_TIMER;
typedef struct ALLEGRO_EVENT_SOURCE ALLEGRO_EVENT_SOURCE;
typedef struct ALLEGRO_EVENT_QUEUE ALLEGRO_EVENT_QUEUE;
typedef struct { int x,y,z; unsigned buttons; } ALLEGRO_MOUSE_STATE;
typedef struct { Uint8 keys[SDL_NUM_SCANCODES]; } ALLEGRO_KEYBOARD_STATE;
typedef struct {
    int type;
    ALLEGRO_DISPLAY *display;
    int x,y,z,dx,dy,dz;
    unsigned button;
} ALLEGRO_MOUSE_EVENT;
typedef union {
    int type;
    ALLEGRO_MOUSE_EVENT mouse;
    struct { int type; ALLEGRO_TIMER *source; Sint64 count; } timer;
    struct { int type; ALLEGRO_DISPLAY *source; int width,height; } display;
    struct { int type; ALLEGRO_DISPLAY *display; int keycode,unichar; unsigned modifiers; bool repeat; } keyboard;
} ALLEGRO_EVENT;

enum { ALLEGRO_EVENT_TIMER=1, ALLEGRO_EVENT_DISPLAY_CLOSE, ALLEGRO_EVENT_KEY_DOWN,
       ALLEGRO_EVENT_KEY_UP, ALLEGRO_EVENT_MOUSE_AXES, ALLEGRO_EVENT_MOUSE_BUTTON_DOWN,
       ALLEGRO_EVENT_MOUSE_BUTTON_UP };
enum { ALLEGRO_ALIGN_LEFT=0, ALLEGRO_ALIGN_CENTER=1, ALLEGRO_ALIGN_CENTRE=1, ALLEGRO_ALIGN_RIGHT=2 };
enum { ALLEGRO_FLIP_HORIZONTAL=1, ALLEGRO_FLIP_VERTICAL=2 };
#define ALLEGRO_WINDOWED 0
#define ALLEGRO_FULLSCREEN_WINDOW SDL_WINDOW_FULLSCREEN_DESKTOP
#define ALLEGRO_FULLSCREEN SDL_WINDOW_FULLSCREEN_DESKTOP
#define ALLEGRO_RESIZABLE SDL_WINDOW_RESIZABLE
#define ALLEGRO_KEY_MAX SDL_NUM_SCANCODES
#define ALLEGRO_PI M_PI
#define ALLEGRO_BPS_TO_SECS(x) (1.0/(x))
#define ALLEGRO_MSECS_TO_SECS(x) ((x)/1000.0)
#define ALLEGRO_KEY_A SDL_SCANCODE_A
#define ALLEGRO_KEY_B SDL_SCANCODE_B
#define ALLEGRO_KEY_C SDL_SCANCODE_C
#define ALLEGRO_KEY_D SDL_SCANCODE_D
#define ALLEGRO_KEY_E SDL_SCANCODE_E
#define ALLEGRO_KEY_F SDL_SCANCODE_F
#define ALLEGRO_KEY_G SDL_SCANCODE_G
#define ALLEGRO_KEY_H SDL_SCANCODE_H
#define ALLEGRO_KEY_I SDL_SCANCODE_I
#define ALLEGRO_KEY_J SDL_SCANCODE_J
#define ALLEGRO_KEY_K SDL_SCANCODE_K
#define ALLEGRO_KEY_L SDL_SCANCODE_L
#define ALLEGRO_KEY_M SDL_SCANCODE_M
#define ALLEGRO_KEY_N SDL_SCANCODE_N
#define ALLEGRO_KEY_O SDL_SCANCODE_O
#define ALLEGRO_KEY_P SDL_SCANCODE_P
#define ALLEGRO_KEY_Q SDL_SCANCODE_Q
#define ALLEGRO_KEY_R SDL_SCANCODE_R
#define ALLEGRO_KEY_S SDL_SCANCODE_S
#define ALLEGRO_KEY_T SDL_SCANCODE_T
#define ALLEGRO_KEY_U SDL_SCANCODE_U
#define ALLEGRO_KEY_V SDL_SCANCODE_V
#define ALLEGRO_KEY_W SDL_SCANCODE_W
#define ALLEGRO_KEY_X SDL_SCANCODE_X
#define ALLEGRO_KEY_Y SDL_SCANCODE_Y
#define ALLEGRO_KEY_Z SDL_SCANCODE_Z
#define ALLEGRO_KEY_0 SDL_SCANCODE_0
#define ALLEGRO_KEY_1 SDL_SCANCODE_1
#define ALLEGRO_KEY_2 SDL_SCANCODE_2
#define ALLEGRO_KEY_3 SDL_SCANCODE_3
#define ALLEGRO_KEY_4 SDL_SCANCODE_4
#define ALLEGRO_KEY_5 SDL_SCANCODE_5
#define ALLEGRO_KEY_6 SDL_SCANCODE_6
#define ALLEGRO_KEY_7 SDL_SCANCODE_7
#define ALLEGRO_KEY_8 SDL_SCANCODE_8
#define ALLEGRO_KEY_9 SDL_SCANCODE_9
#define ALLEGRO_KEY_F1 SDL_SCANCODE_F1
#define ALLEGRO_KEY_F2 SDL_SCANCODE_F2
#define ALLEGRO_KEY_F3 SDL_SCANCODE_F3
#define ALLEGRO_KEY_F4 SDL_SCANCODE_F4
#define ALLEGRO_KEY_F5 SDL_SCANCODE_F5
#define ALLEGRO_KEY_F6 SDL_SCANCODE_F6
#define ALLEGRO_KEY_F7 SDL_SCANCODE_F7
#define ALLEGRO_KEY_F8 SDL_SCANCODE_F8
#define ALLEGRO_KEY_F9 SDL_SCANCODE_F9
#define ALLEGRO_KEY_F10 SDL_SCANCODE_F10
#define ALLEGRO_KEY_F11 SDL_SCANCODE_F11
#define ALLEGRO_KEY_F12 SDL_SCANCODE_F12
#define ALLEGRO_KEY_UP SDL_SCANCODE_UP
#define ALLEGRO_KEY_DOWN SDL_SCANCODE_DOWN
#define ALLEGRO_KEY_LEFT SDL_SCANCODE_LEFT
#define ALLEGRO_KEY_RIGHT SDL_SCANCODE_RIGHT
#define ALLEGRO_KEY_SPACE SDL_SCANCODE_SPACE
#define ALLEGRO_KEY_ESCAPE SDL_SCANCODE_ESCAPE
#define ALLEGRO_KEY_BACKSPACE SDL_SCANCODE_BACKSPACE
#define ALLEGRO_KEY_TAB SDL_SCANCODE_TAB
#define ALLEGRO_KEY_LSHIFT SDL_SCANCODE_LSHIFT
#define ALLEGRO_KEY_RSHIFT SDL_SCANCODE_RSHIFT
#define ALLEGRO_KEY_HOME SDL_SCANCODE_HOME
#define ALLEGRO_KEY_END SDL_SCANCODE_END
#define ALLEGRO_KEY_DELETE SDL_SCANCODE_DELETE
#define ALLEGRO_KEY_INSERT SDL_SCANCODE_INSERT
#define ALLEGRO_KEY_ENTER SDL_SCANCODE_RETURN
#define ALLEGRO_KEY_LCTRL SDL_SCANCODE_LCTRL
#define ALLEGRO_KEY_RCTRL SDL_SCANCODE_RCTRL
#define ALLEGRO_KEY_ALT SDL_SCANCODE_LALT

bool al_init(void);
void al_uninstall_system(void);
double al_get_time(void);
void al_rest(double);
void al_set_new_display_flags(int);
ALLEGRO_DISPLAY *al_create_display(int,int);
void al_destroy_display(ALLEGRO_DISPLAY *);
int al_get_display_width(ALLEGRO_DISPLAY *);
int al_get_display_height(ALLEGRO_DISPLAY *);
#define al_set_window_title SDL_SetWindowTitle
void al_flip_display(void);
ALLEGRO_COLOR al_map_rgba(unsigned char,unsigned char,unsigned char,unsigned char);
#define al_map_rgb(r,g,b) al_map_rgba(r,g,b,255)
#define al_map_rgba_f(r,g,b,a) al_map_rgba((r)*255,(g)*255,(b)*255,(a)*255)
#define al_map_rgb_f(r,g,b) al_map_rgba_f(r,g,b,1)
void al_clear_to_color(ALLEGRO_COLOR);
void al_draw_pixel(float,float,ALLEGRO_COLOR);
void al_draw_line(float,float,float,float,ALLEGRO_COLOR,float);
void al_draw_rectangle(float,float,float,float,ALLEGRO_COLOR,float);
void al_draw_filled_rectangle(float,float,float,float,ALLEGRO_COLOR);
void al_draw_circle(float,float,float,ALLEGRO_COLOR,float);
void al_draw_filled_circle(float,float,float,ALLEGRO_COLOR);
bool al_init_primitives_addon(void);
bool al_init_image_addon(void);
void al_shutdown_image_addon(void);
ALLEGRO_BITMAP *al_load_bitmap(const char *);
#define al_destroy_bitmap SDL_DestroyTexture
int al_get_bitmap_width(ALLEGRO_BITMAP *);
int al_get_bitmap_height(ALLEGRO_BITMAP *);
void al_draw_bitmap(ALLEGRO_BITMAP *,float,float,int);
void al_draw_tinted_bitmap(ALLEGRO_BITMAP *,ALLEGRO_COLOR,float,float,int);
void al_draw_scaled_bitmap(ALLEGRO_BITMAP *,float,float,float,float,float,float,float,float,int);
bool al_init_font_addon(void);
bool al_init_ttf_addon(void);
void al_shutdown_ttf_addon(void);
ALLEGRO_FONT *al_load_ttf_font(const char *,int,int);
void al_destroy_font(ALLEGRO_FONT *);
int al_get_font_line_height(const ALLEGRO_FONT *);
int al_get_text_width(const ALLEGRO_FONT *,const char *);
void al_draw_text(const ALLEGRO_FONT *,ALLEGRO_COLOR,float,float,int,const char *);
void al_draw_textf(const ALLEGRO_FONT *,ALLEGRO_COLOR,float,float,int,const char *,...);
void al_draw_multiline_text(const ALLEGRO_FONT *,ALLEGRO_COLOR,float,float,float,float,int,const char *);

bool al_install_keyboard(void);
bool al_install_mouse(void);
void al_get_keyboard_state(ALLEGRO_KEYBOARD_STATE *);
bool al_key_down(const ALLEGRO_KEYBOARD_STATE *,int);
void al_get_mouse_state(ALLEGRO_MOUSE_STATE *);
bool al_mouse_button_down(const ALLEGRO_MOUSE_STATE *,int);
bool al_set_mouse_z(int);
ALLEGRO_TIMER *al_create_timer(double);
void al_destroy_timer(ALLEGRO_TIMER *);
void al_start_timer(ALLEGRO_TIMER *);
void al_stop_timer(ALLEGRO_TIMER *);
void al_set_timer_speed(ALLEGRO_TIMER *,double);
Sint64 al_get_timer_count(const ALLEGRO_TIMER *);
ALLEGRO_EVENT_SOURCE *al_get_timer_event_source(ALLEGRO_TIMER *);
ALLEGRO_EVENT_SOURCE *al_get_display_event_source(ALLEGRO_DISPLAY *);
ALLEGRO_EVENT_SOURCE *al_get_keyboard_event_source(void);
ALLEGRO_EVENT_SOURCE *al_get_mouse_event_source(void);
ALLEGRO_EVENT_QUEUE *al_create_event_queue(void);
void al_destroy_event_queue(ALLEGRO_EVENT_QUEUE *);
void al_register_event_source(ALLEGRO_EVENT_QUEUE *,ALLEGRO_EVENT_SOURCE *);
void al_unregister_event_source(ALLEGRO_EVENT_QUEUE *,ALLEGRO_EVENT_SOURCE *);
bool al_is_event_queue_empty(ALLEGRO_EVENT_QUEUE *);
#define al_event_queue_is_empty al_is_event_queue_empty
bool al_get_next_event(ALLEGRO_EVENT_QUEUE *,ALLEGRO_EVENT *);
void al_wait_for_event(ALLEGRO_EVENT_QUEUE *,ALLEGRO_EVENT *);
bool al_wait_for_event_timed(ALLEGRO_EVENT_QUEUE *,ALLEGRO_EVENT *,float);
void al_flush_event_queue(ALLEGRO_EVENT_QUEUE *);
#ifdef __cplusplus
}
#endif
