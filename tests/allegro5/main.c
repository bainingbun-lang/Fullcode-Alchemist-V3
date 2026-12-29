#include <allegro5/allegro_primitives.h>

int main(void) {
    if (!al_init() || !al_install_mouse() || !al_install_keyboard()) return 1;
    ALLEGRO_DISPLAY *screen = al_create_display(640, 360);
    ALLEGRO_EVENT_QUEUE *events = al_create_event_queue();
    ALLEGRO_TIMER *timer = al_create_timer(1.0 / 30);
    if (!screen || !events || !timer || !al_init_primitives_addon()) return 2;
    al_register_event_source(events, al_get_display_event_source(screen));
    al_register_event_source(events, al_get_timer_event_source(timer));
    al_register_event_source(events, al_get_mouse_event_source());
    al_register_event_source(events, al_get_keyboard_event_source());
    al_start_timer(timer);
    int x = 320, y = 180;
    for (;;) {
        ALLEGRO_EVENT event;
        al_wait_for_event(events, &event);
        if (event.type == ALLEGRO_EVENT_DISPLAY_CLOSE ||
            (event.type == ALLEGRO_EVENT_KEY_DOWN && event.keyboard.keycode == ALLEGRO_KEY_ESCAPE)) break;
        if (event.type == ALLEGRO_EVENT_MOUSE_BUTTON_DOWN) {
            x = event.mouse.x;
            y = event.mouse.y;
        }
        if (event.type == ALLEGRO_EVENT_TIMER) {
            al_clear_to_color(al_map_rgb(20, 54, 80));
            al_draw_filled_circle(x, y, 30 + 5 * sin(event.timer.count / 8.0), al_map_rgb(250, 195, 65));
            al_flip_display();
        }
    }
    al_destroy_timer(timer);
    al_destroy_event_queue(events);
    al_destroy_display(screen);
    al_uninstall_system();
    return 0;
}
