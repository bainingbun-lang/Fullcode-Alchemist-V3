#define SDL_MAIN_USE_CALLBACKS 1
#include <SDL3/SDL.h>
#include <SDL3/SDL_main.h>
#include <SDL3_image/SDL_image.h>
#include <SDL3_ttf/SDL_ttf.h>

static SDL_Window *window;
static SDL_Renderer *renderer;
static int presses;
static float mark_x = 320, mark_y = 240;

SDL_AppResult SDL_AppInit(void **state, int argc, char **argv)
{
    if (!SDL_Init(SDL_INIT_VIDEO) || !TTF_Init())
        return SDL_APP_FAILURE;
    if (!SDL_CreateWindowAndRenderer("SDL3 control", 640, 480, 0, &window, &renderer))
        return SDL_APP_FAILURE;
    SDL_Log("image %d ttf %d", IMG_Version(), TTF_Version());
    return SDL_APP_CONTINUE;
}

SDL_AppResult SDL_AppEvent(void *state, SDL_Event *event)
{
    if (event->type == SDL_EVENT_QUIT)
        return SDL_APP_SUCCESS;
    if (event->type == SDL_EVENT_KEY_DOWN)
        presses++;
    if (event->type == SDL_EVENT_MOUSE_BUTTON_DOWN) {
        presses++;
        mark_x = event->button.x;
        mark_y = event->button.y;
    }
    return SDL_APP_CONTINUE;
}

SDL_AppResult SDL_AppIterate(void *state)
{
    SDL_FRect box = {mark_x - 40, mark_y - 40, 80, 80};
    SDL_SetRenderDrawColor(renderer, 20, 30, 60, 255);
    SDL_RenderClear(renderer);
    SDL_SetRenderDrawColor(renderer, presses % 2 ? 40 : 220, presses % 3 ? 200 : 80, 60, 255);
    SDL_RenderFillRect(renderer, &box);
    SDL_SetRenderDrawColor(renderer, 255, 255, 255, 255);
    SDL_RenderDebugTextFormat(renderer, 20, 20, "SDL3 control: pulsaciones %d", presses);
    SDL_RenderPresent(renderer);
    return SDL_APP_CONTINUE;
}

void SDL_AppQuit(void *state, SDL_AppResult result)
{
    TTF_Quit();
}
