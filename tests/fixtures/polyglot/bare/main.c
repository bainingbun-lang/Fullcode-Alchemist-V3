#include <stdint.h>

volatile uint32_t ticks;

int main(void) {
    for (;;) {
        ticks += 42;
    }
}
