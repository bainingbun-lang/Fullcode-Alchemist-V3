#include <SDL.h>

int main(int argc, char **argv) {
    SDL_Window *window;
    SDL_Renderer *renderer;
    if (SDL_Init(SDL_INIT_VIDEO) || SDL_CreateWindowAndRenderer(640, 480, 0, &window, &renderer))
        return 1;
    SDL_Event event;
    do {
        SDL_SetRenderDrawColor(renderer, 20, 80, 200, 255);
        SDL_RenderClear(renderer);
        SDL_RenderPresent(renderer);
    } while (SDL_WaitEvent(&event) && event.type != SDL_QUIT);
    SDL_DestroyRenderer(renderer);
    SDL_DestroyWindow(window);
    SDL_Quit();
    return 0;
}
