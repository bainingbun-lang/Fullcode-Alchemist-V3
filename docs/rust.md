# Rust en fca apk

`python3 -m fca apk PROYECTO --output SALIDA --trust` reconoce proyectos Cargo que dependen de macroquad, miniquad o sdl2 y genera un APK arm64-v8a, API mínima 28.

Requisitos: rustup con `rustup target add aarch64-linux-android`, el NDK, `NDK_SYSROOT`, `ANDROID_JAR` y `FCA_ANDROID_KEYSTORE`. Cargo descarga las dependencias y ejecuta sus build.rs, por eso hace falta `--trust`. Se compila una copia del proyecto.

macroquad usa la actividad Java que trae miniquad (`.MainActivity`). SDL2 usa la actividad de SDL (`.FcaSDLActivity`), compila SDL2 y los satélites pedidos por las características del crate y admite `--touch`, `--env`, `--data`, `--import-data` y `--arg VALOR` (argumento para el programa). La característica `gfx` necesita `GFX_LIB`. Las versiones antiguas del crate sdl2 que suponen `char` con signo se corrigen en una copia.

Los archivos del proyecto que no son código ni binarios de escritorio viajan dentro del APK con la misma ruta relativa. El APK no pide permisos, salvo INTERNET si el programa usa la red.

No cubre winit sin macroquad, fltk-rs ni las características `bundled` o `static-link` de sdl2.

En un espacio de trabajo Cargo, FCA busca un ejecutable que dependa de uno de los motores compatibles. Si el único programa gráfico usa fltk-rs, añadir una utilidad de consola con clap en otro paquete del mismo espacio de trabajo no habilita la generación de APK.
