# Allegro 5 en Android ARM64

La ruta `allegro` reconoce inclusiones de `allegro5/allegro*.h` en C y C++. Genera un proyecto CMake en la salida y usa el compilador NDK, las recetas SDL2 y el empaquetador de FCA. Omite los scripts del proyecto y espera un programa con un único punto de entrada. Conserva las rutas relativas de imágenes, fuentes y datos habituales. Revisa `resources/` en la salida antes de distribuir un APK. Usa `--data carpeta` para añadir recursos de otros formatos.

El puente implementa una ventana con resolución lógica, primitivas, mapas de bits, texto UTF-8, fuentes TTF, teclado, ratón, colas de eventos y temporizadores. SDL2 convierte el toque en clic izquierdo. Se admite `--touch` para botones de teclado. Las imágenes y fuentes necesitan las recetas SDL2_image y SDL2_ttf. La ruta omite el permiso de Internet.

Es un subconjunto de la API de Allegro 5. Los temporizadores cuentan los intervalos transcurridos y agrupan los atrasados en un evento por actualización. Procesa los eventos en el hilo principal. El dibujo, la medición de fuentes y los códigos de teclado siguen SDL2. No cubre audio, shaders, múltiples ventanas, Allegro 4 ni opciones particulares del Makefile. Un proyecto con dependencias adicionales puede requerir otra ruta.

## Pruebas sintéticas

Desde la raíz de FCA con Python 3.12, CMake, SDL2 de desarrollo y compiladores C y C++:

```bash
python3 -m unittest discover -s tests -p 'test_allegro.py' -v
```

La prueba de ejecución usa el controlador de vídeo dummy de SDL2. La de objetos ARM64 requiere Clang, las cabeceras Debian x86_64 de SDL2 y `NDK_SYSROOT` o `~/fca-deps/ndk-r28/sysroot`. Comprueba el tipo de objeto sin enlazar SDL2. Las pruebas con dependencias ausentes se omiten.

## Prueba de APK

En una máquina de compilación preparada según [Linux con NDK](linux-ndk.md), con las dependencias de FCA disponibles, ejecuta desde la raíz:

```bash
source scripts/linux-ndk/env.sh
out=$(mktemp -d)
python3 -m fca apk tests/allegro5 --output "$out" --jobs 2
apk="$out/alallegro5.apk"
apksigner verify --verbose "$apk"
unzip -Z1 "$apk" | grep '^lib/arm64-v8a/'
```

En el entorno de pruebas con ADB y soporte ARM64:

```bash
adb install -r "$apk"
adb shell am start -W -n org.fca.alallegro5/.FcaLauncherActivity
sleep 3
adb exec-out screencap -p > allegro5.png
```

Comprueba que se ve un círculo amarillo que cambia de tamaño sobre fondo azul oscuro y que al tocar se desplaza al punto pulsado. Guarda la captura y revisa `survey.json`, `build.log` y `package.log` si falla.
