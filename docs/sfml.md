# SFML 2 para Android

La ruta `sfml` de `fca apk` reconoce proyectos CMake de un ejecutable con `find_package(SFML 2 ...)` o enlaces a `sfml-graphics` o `sfml-window`. Requiere Linux x86_64, el NDK Android (probado con r27c), CMake, Git y las herramientas habituales de firma de FCA. Usa el entorno Linux de FCA con `ANDROID_NDK_HOME`, `ANDROID_JAR`, `FCA_ANDROID_KEYSTORE` y las herramientas del NDK y del SDK en PATH.

```sh
python3 -m fca apk /ruta/juego --trust --output /ruta/salida-nueva --jobs 2
```

Usa `--trust` solo con proyectos de confianza. CMake ejecuta los scripts del proyecto en una copia y puede descargar dependencias. La primera compilación descarga SFML 2.6.2, verifica SHA256 y guarda la compilación en `FCA_DEPS`. El registro queda en `sfml.log` dentro de la salida.

El APK arm64-v8a usa NativeActivity, API mínima 28 y orientación horizontal. La ruta adapta el tamaño del búfer a la ventana solicitada, traduce el primer contacto a ratón izquierdo y asigna la cruceta a flechas y Enter. Conserva los eventos táctiles. En juegos que solo leen el teclado, deslizar pulsa una flecha y tocar pulsa Enter; sf::Keyboard::isKeyPressed no recibe esos gestos. Incluye carpetas de recursos como `assets`, `resources` y `data` con sus rutas, además de imágenes, fuentes y audio en la raíz. SFML puede leer recursos con prefijos `./` y `../`. Los accesos mediante fstream y los guardados en disco requieren adaptación adicional.

Quedan fuera SFML 3, los proyectos con varios ejecutables y la generación de un teclado virtual. No se añade permiso de red. La compilación y la firma por sí solas no verifican la ejecución en el dispositivo.
