# C terminal programs

`fca apk PROJECT --subdir path/to/game --output out` selects a program from a repository with several entry points. Omit `--subdir` for a single program. The terminal route expects one C entry point, a curses header and an `initscr()` call. It generates CMake for the C sources in that folder and uses SDL2 for video and input. It requires no Android permissions.

The default display is 80 columns by 30 rows. FCA recognizes literal xterm size requests such as `\033[8;40;100t` in the C source. The last recognized size within 12–100 rows and 48–240 columns sets the grid at build time. Settings computed at runtime are unsupported.

The on-screen keyboard and physical keyboard both send keys. Applications can opt into primary-button events with `mousemask` and consume a pending event with `getmouse` after `KEY_MOUSE`. Taps inside the grid use cell coordinates. The keyboard remains separate. Drag reporting and multiple simultaneous pointers are unsupported.

The renderer handles UTF-8 full and half blocks and approximates common box drawing characters with ASCII. Other unsupported characters use a placeholder. The shim only covers part of the curses API and uses one full-screen window.

When a program calls `pthread_cancel`, the Android build includes cooperative cancellation for workers started by the program. Workers check for cancellation at `pthread_testcancel` and before and after `sleep`, `usleep` and `nanosleep`. Cancellation cannot interrupt an ongoing wait. Joining a worker without these checks may block indefinitely.
