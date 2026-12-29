# FullCode Alchemist

FCA convierte el código fuente de un proyecto de escritorio en una APK de Android ARM64. Corre entero en Termux, en el propio teléfono, y no usa ningún modelo de lenguaje: todo son reglas y análisis estático. Trabaja siempre sobre una copia del proyecto.

Hay tres caminos, y conviene saber cuál sirve para cada cosa.

- `transmute` compila el código para Android. Funciona con C y C++ que usen SDL2 y OpenGL ES, construidos con CMake o con Makefile. Con `--win32-shim` también acepta programas de Windows pequeños, que se enlazan contra una capa propia de Win32 escrita sobre SDL2.
- `winbuild` genera un `.exe` de Windows con `llvm-mingw`, para abrirlo después en Winlator. No porta nada: es la salida cuando el código depende de cosas que la capa Win32 no cubre.
- [`engine`](#el-motor-nuevo-fca-engine) es lo más nuevo: busca solo lo que le falta a un proyecto para Android, compila las bibliotecas que hagan falta y también porta juegos de Java hechos con jMonkeyEngine.

## Protege tu teléfono

- Descarga FCA solo de github.com/bainingbun-lang/Fullcode-Alchemist-V3.
- Desconfía de cualquier APK que diga ser FCA.
- Portar un proyecto no lo hace seguro: compila solo código en el que confíes y revisa los permisos antes de instalar.
- FCA nunca pide contraseñas ni pagos. Algunas funciones opcionales de prueba en el dispositivo y de Winlator usan root (`su`).

## Ports probados en el teléfono

Grabados en una pantalla virtual de Android.

| Proyecto | Qué muestra |
| --- | --- |
| LinCity-NG | Ciudad en marcha y desplazamiento del mapa |
| SuperTux | Introducción con los controles táctiles |
| Neverball | Menú principal con el nivel de fondo |
| Audacity | Interfaz y menús; el audio no se muestra |
| OpenTTD | Menú principal con la partida de fondo |
| Endless Sky | Pantallas fijas: menú e inicio de partida. Sin teclado en pantalla; partida y sonido sin probar |

![LinCity-NG en Android](docs/media/lincityng.gif)
![Compilación y juego de SuperTux](docs/media/supertux-demo.gif)

**SuperTux, del código al juego** (registro de compilación acelerado; 13 min 42 s reales). [Ver con sonido](docs/media/supertux-demo.mp4). SuperTux es del [equipo de SuperTux](https://github.com/SuperTux/supertux).

![SuperTux en Android](docs/media/supertux.gif)
![Neverball en Android](docs/media/neverball.gif)
![Audacity en Android](docs/media/audacity.gif)
![OpenTTD en Android](docs/media/openttd.gif)
![Endless Sky en Android](docs/media/endless-sky.gif)

## Qué funciona hoy

Probado en un teléfono real:

- Neverball (Makefile, OpenGL ES, 300 MB de datos) y un Tetris en SDL2 con texto e imágenes.
- Un juego de 2D con CMake al que FCA le crea botones táctiles a partir de las teclas que detecta.
- Un ejemplo de una biblioteca de juegos escrita para la API de Windows (ventana, GDI, temporizadores): arranca, dibuja y escala a la pantalla con barras negras.
- Con `fca engine`: Audacity, qBittorrent, OpenTTD y SuperTux abren sin editar su código a mano. El toque y el sonido no se han probado a fondo.
- Con `fca engine jme`: un juego 3D de Java con jMonkeyEngine y física Bullet, con menú, pelea y pausa, entre 27 y 51 FPS.

![Juego en SDL2 en Android con botones táctiles LEFT, RIGHT y ESC creados por FCA](docs/media/controles-android.gif)

FCA detecta las teclas del juego (izquierda, derecha y Escape) y crea los tres botones táctiles.

![APK nativa mínima que dibuja Hola mundo](docs/media/prueba-nativa.gif)

La APK mínima de `smoke/` (C, sin bibliotecas externas) sirve para comprobar que el entorno compila e instala.

Lo que no funciona, o funciona a medias:

- Direct3D está a medias: las bibliotecas DXVK se compilan solas, pero unirlas a tu juego todavía es manual. No hay Direct3D 8, 10 ni 12. Probado en un solo teléfono.
- Las APK de 32 bits se generan, pero nunca se han ejecutado en un dispositivo.
- La capa Win32 cubre ventanas, GDI por software, hilos, tiempo, memoria, texto, carga de bibliotecas y audio WAV. No cubre MP3 ni MIDI. Tampoco implementa Direct3D 11, la captura de escritorio mediante DXGI ni las superposiciones sobre otras aplicaciones. Elegir los archivos con `--source-file` resuelve la selección del programa, pero esas funciones requieren un port propio.
- `wchar_t` vale 32 bits en Android y 16 en Windows. La capa usa UTF-32, así que los textos fuera del plano básico de Unicode no llevan pares sustitutos.
- Un proyecto reservado del corpus, que no se usó para ajustar nada, falló en su primera prueba. Es la medida honesta de lo general que es la herramienta hoy.

## Analizar un proyecto

```sh
python -m fca analyze ./mi-proyecto
python -m fca analyze ./mi-proyecto.zip
python -m fca analyze ./mi-repo --revision SHA_COMPLETO
python -m unittest discover -s tests
```

Necesita Python 3.10 o posterior. Devuelve JSON con los archivos C y C++, los objetivos de CMake, las dependencias, las teclas SDL y un apartado `features` con lo que encuentran los detectores (audio, red, mando, Win32, DirectX, Makefile, Gradle, Meson, .csproj, .vcxproj, Pygame, Swing y otros). No ejecuta los scripts de compilación del proyecto. Con `python -m pip install .` queda el comando `fca`.

## Una sola orden: `fca apk`

```sh
python -m fca apk ./mi-proyecto --output ./salida --trust
```

Los proyectos Rust con macroquad o SDL2 se compilan con Cargo: ver [docs/rust.md](docs/rust.md).

Reconoce el proyecto y usa la ruta que le toca: Ren'Py (`--engine-version` si el juego no trae la carpeta `renpy/`), RPG Maker, Gradle (necesita el Android SDK), jMonkeyEngine, CMake con SDL2, SDL3, Qt o GLUT (SDL3 y Qt aceptan `--define NOMBRE=VALOR`), programas SDL2 o GLUT sin CMake, juegos de terminal con ncurses, Java Swing/AWT (solo una parte de `java.awt` y `javax.swing`; necesita `android.jar` y una salida vacía), Rust, y el resto de C/C++ con `engine port` (ahí la salida debe ser nueva). pygame, tkinter y pyglet tienen una ruta experimental de Python. Las opciones finas siguen en cada orden propia.

## Generar una APK

Hacen falta Clang de Termux, un sysroot del NDK para ARM64, el `android.jar` de la API 35, SDL2 y SDL2_gfx compilados para Android, y `javac`, `d8`, `aapt2`, `zipalign` y `apksigner`.

```sh
python -m fca transmute ./mi-proyecto --target android-arm64 --apk \
  --output ./salida --sysroot "$NDK_SYSROOT" --android-jar "$ANDROID_JAR" \
  --sdl-library "$SDL_LIB" --sdl-include "$SDL_SRC/include" \
  --sdl-java "$SDL_SRC/android-project/app/src/main/java" \
  --gfx-library "$GFX_LIB" --gfx-include "$GFX_SRC" \
  --export-source --sdl-source "$SDL_SRC" --gfx-source "$GFX_SRC"
```

Con `--export-source`, `salida/source/` incluye el código del juego, el de SDL, la actividad Android, las licencias y un `build.py` para recompilar en otra máquina.

En C++ enlaza `libc++_shared`. Los shaders de fragmentos que están como cadenas en el código reciben `precision highp float;` si les falta, y las cabeceras que CMake genera con `configure_file` se escriben antes de compilar. El manifiesto pide `INTERNET` si el código usa red y `RECORD_AUDIO` si captura audio. Fija la orientación cuando todas las ventanas con tamaño literal coinciden.

## Proyectos con Makefile, bibliotecas y datos

Para un proyecto con Makefile, FCA lee las variables, los objetos, las banderas `-D` y `-I` y las bibliotecas, y resuelve cada objeto a su fuente. Si el Makefile define varios programas hay que elegir uno. Las variables que en `make` irían en la línea de comandos se pasan con `--make-var`.

```sh
python -m fca transmute ./juego --target android-arm64 --apk --output ./salida \
  [rutas de SDL2 como arriba] \
  --make-var ENABLE_OPENGLES=1 --program juego \
  --include-dir "$LIBS/include" --lib-dir "$LIBS/lib" --lib=-lpng16 --lib=-lz \
  --assets-dir ./juego/data --assets-env JUEGO_DATA \
  --extra-source ./adaptacion.c --orientation sensorLandscape --ignore-unmapped-keys
```

| Opción | Para qué |
| --- | --- |
| `--make-var NOMBRE=VALOR` | Impone una variable del Makefile, como en la línea de comandos de `make` |
| `--program` | Elige el ejecutable cuando hay varios |
| `--include-dir`, `--lib-dir`, `--lib` | Cabeceras y bibliotecas compiladas para Android, en el orden de enlace |
| `--define` | Añade una definición `NOMBRE` o `NOMBRE=VALOR` |
| `--assets-dir`, `--assets-env` | Mete una carpeta de datos en la APK. Al primer arranque se copia al almacenamiento de la app y su ruta se guarda en la variable de entorno indicada |
| `--assets-as NOMBRE` | Guarda los datos en la APK bajo esa carpeta, para respetar rutas como `../assets/x` |
| `--assets-cwd[=SUBCARPETA]` | El juego arranca con esa carpeta (dentro de los datos) como directorio actual. Las rutas relativas de SDL se abren desde el sistema de archivos |
| `--extra-source` | Compila un archivo C o C++ de adaptación junto al proyecto |
| `--orientation` | Fija la orientación de la pantalla |
| `--ignore-unmapped-keys` | No falla si el código usa teclas sin botón táctil |

Las bibliotecas de terceros (libpng, libjpeg, libvorbis, SDL2_ttf…) hay que compilarlas antes para `arm64-v8a`. FCA no las descarga. Si una cabecera de Android choca con un nombre del proyecto, como la macro `PASS_MAX`, FCA la deshace al compilar. Para lo que no se pueda resolver con eso, `--extra-source` admite un archivo con las definiciones que falten. `--export-source` todavía no admite estas opciones. `--source-file` elige las fuentes a mano cuando no hay un Makefile o CMake que se pueda leer. `--win32-shim` activa la capa Win32.

## Compilar un proyecto de Windows

`winbuild` genera un `.exe` de Windows a partir del código fuente, con el compilador cruzado `llvm-mingw` (en Termux: `pkg install llvm-mingw-w64`). Sirve para proyectos que se pueden construir con MinGW. No usa Android.

```sh
python -m fca winbuild ./proyecto --output ./salida --source-file src/main.cpp --subsystem windows
python -m fca winbuild ./proyecto --output ./salida --program juego --make-var MODO=release
```

Lee también `add_subdirectory` de CMake y los proyectos `.vcxproj`. Traduce `CharacterSet`, los `#pragma comment(lib, ...)` y las cabeceras que solo difieren en mayúsculas (`Shellapi.h`), y da `min` y `max` al código C++. No sirve para código que dependa de MSVC (ATL, C++/CLI, extensiones de su biblioteca estándar). Enlaza de forma estática, así que el `.exe` no necesita bibliotecas de MinGW. Elige el subsistema gráfico si el código define `WinMain`, y añade las bibliotecas de Windows habituales y las de DirectX que detecta en las cabeceras. `--arch arm64` genera un ejecutable de Windows ARM64. Si no se indica `--source-file`, FCA lee el Makefile o CMakeLists para encontrar el programa.

### Abrir el `.exe` en Winlator

```sh
python -m fca winlator ./salida/juego.exe --stage /sdcard/Download/fca-windows --install
```

Copia el `.exe` a esa carpeta, que en el contenedor de Winlator es la unidad `D:`, y crea un acceso directo en su escritorio. Aparece en la lista de accesos directos de Winlator. Sin `--install` solo muestra el contenido del acceso directo. `--install` y `--launch` necesitan root. `--drive LETRA=RUTA` añade otras unidades y `--container` elige el contenedor.

La ruta del `.exe` va con barras normales (`D:/juegos/juego.exe`): la versión de Winlator probada falla con una excepción si recibe barras invertidas.

## Juegos hechos con un motor

Si el proyecto no es código C/C++ sino un juego de un motor que ya corre en Android, FCA empaqueta el contenido en vez de compilar nada. `python -m fca analyze` dice qué motor ve y `port` elige el empaquetador:

```sh
python -m fca port ./mi-juego --output mi-juego.apk --name "Mi juego"
```

- **RPG Maker MV/MZ** (HTML5): la APK lleva un WebView en pantalla completa con una pequeña capa que imita `require`, `fs`, `path` y `nw.gui`, porque muchos plugins los llaman. Las partidas se guardan en `localStorage`. Probado con un proyecto MV de código abierto: llega a su menú principal en el teléfono. No se ha probado jugar, guardar ni el audio, ni juegos MZ o con recursos cifrados.
- **Ren'Py** (varias versiones): el motor tiene que ser el mismo en tres sitios, el juego, el SDK arm y una APK plantilla de otro juego con ese motor. FCA lee la versión de cada uno, busca el SDK y la plantilla que coinciden y se niega si no cuadran (con otra versión el juego se cierra). Las plantillas se registran una vez y los SDK se buscan en `~/.fca/renpy/sdk` o en la carpeta de `FCA_RENPY_SDK_ROOT`:

  ```sh
  python -m fca renpy-template add otro-juego-renpy.apk
  python -m fca renpy-template list
  python -m fca renpy ./mi-juego --output mi-juego.apk
  ```

  Si el juego no trae su versión, se pasa con `--engine-version 8.6.1`. Probado con 8.6.1: el juego de ejemplo del SDK llega a su menú en el teléfono. Hoy solo hay plantilla de esa versión; para otra hace falta una APK de un juego construido con ella, porque no he conseguido que Gradle (el `rapt` oficial) funcione en el teléfono. Con Ren'Py 7.8.5 (Python 2), una APK de Monika After Story abre en el teléfono; las versiones anteriores no se han probado.
- **pygame**: la APK lleva Python 3.14 y pygame-ce dentro y arranca tu script con un lanzador en C. Necesita preparar una vez el entorno, compilando `pygame-ce` en Termux:

  ```sh
  pip install setuptools wheel cython
  # en la carpeta del código de pygame-ce
  python setup.py -config -auto -sdl2
  CFLAGS="-I$PWD/src_c" python setup.py build
  python -m fca pygame-runtime --pygame-build build/lib.android-24-arm64_v8a-cpython-314 --output ./runtime-pygame
  python -m fca pygame ./mi-juego --runtime ./runtime-pygame --sysroot "$NDK_SYSROOT" \
    --sdl-library libSDL2.so --sdl-include SDL2/include --sdl-java SDL2/android-project/app/src/main/java \
    --output mi-juego.apk
  ```

  Hacen falta los paquetes `sdl2-image`, `sdl2-mixer` y `sdl2-ttf` de Termux. La primera vez que se abre, la APK descomprime Python (unos segundos). La salida del juego queda en `files/python/log.txt`. Probado con un juego mínimo y con el clásico Aliens de los ejemplos de pygame, que se dibuja y se mueve en el teléfono. No se ha probado el toque ni el sonido, y las bibliotecas nativas que no vienen en Termux no están.

## El motor nuevo: `fca engine`

```sh
python -m fca engine port ./programa-windows --output salida --trust   # C/C++ de Windows
python -m fca engine replay salida/fca.lock ./programa-windows --output otra
python -m fca engine rescue ./proyecto-cmake --output salida --trust   # Qt o SDL3
python -m fca engine jme ./juego-java --output salida                  # jMonkeyEngine
```

`--trust` ejecuta los scripts de compilación del proyecto: úsalo solo con código en el que confíes. La salida siempre va fuera de la carpeta del proyecto.

### `port` y `replay`: programas de Windows

Compila, mira qué falta (cabeceras, funciones, rutas con `\`, `__try`), prueba soluciones una a una y deshace las que no sirven. Deja la APK, un `report.json` y un `fca.lock` con el que `replay` repite el resultado sin buscar.

Hasta dónde llega: dos proyectos que no se habían usado para construirlo (un Snake en C y un Tetris en C++) **fallaron a la primera**. Tras arreglos genéricos los dos compilan y se juegan, pero eso ya no mide generalización.

### `survey` y `rescue`: proyectos CMake con Qt o SDL3

Configura el proyecto para Android y compila desde sus fuentes las bibliotecas que le faltan. Si no puede llegar a la APK, `rescue` deja un `INFORME.md` con lo que sí compiló. `survey --apk` es el paso de medir y empaquetar por separado.

Abren en el teléfono, sin editar su código a mano: Audacity, qBittorrent, OpenTTD y SuperTux. En ninguno se ha probado a fondo el toque ni el sonido, y no se espera que Audacity suene: PortAudio no trae un backend de Android. KeePassXC no sale porque exige D-Bus. Algunos proyectos necesitan un NDK más nuevo, indicado con `NDK_SYSROOT`.

### `jme`: juegos de Java con jMonkeyEngine

Para proyectos Maven. Cambia las bibliotecas de PC (LWJGL, `jme3-desktop`, Bullet) por las de Android, las baja de Maven Central y arma la APK con `javac`, `d8` y `aapt2`, sin Gradle.

```sh
pkg install openjdk-21 d8 aapt2 aapt apksigner patch
mkdir -p ~/fca-deps/apk
keytool -genkeypair -keystore ~/fca-deps/apk/debug.keystore -storepass android -keypass android \
  -alias androiddebugkey -keyalg RSA -validity 10000 -dname CN=FCA
export ANDROID_JAR=/ruta/a/android.jar     # o déjalo en ~/fca-deps/android.jar
python -m fca engine jme ./mi-juego --output salida --app paquete.MiJuego
```

`--app` es la clase que hereda de `SimpleApplication` y tiene un constructor sin argumentos.

Arregla solo cosas que en PC no se notan: jME en Android descarta las teclas, se ve oscuro, toma los sensores del teléfono como un mando y el sombreador de *bloom* no compila en OpenGL ES. Añade un stick táctil, una pantalla de carga y un registro en `files/fca-<proceso>.log` con los FPS.

Lo que es de cada juego va en una carpeta aparte, con `--overlay`, sin tocar el proyecto:

| Archivo del overlay | Para qué |
|---|---|
| `java/`, `resources/` | Reemplazan o añaden archivos, por ejemplo un menú hecho en Swing |
| `*.patch`, `remove.txt` | Cambian o quitan archivos del proyecto |
| `assets/fca-touch.json` | Botones en pantalla y la tecla que envía cada uno |
| `fca.json` | `label`, `launcher` (menú propio), `activity`, `application` |

```json
{"buttons": [{"key": "Z", "label": "GOLPE"}, {"key": "K", "label": "PATADA"}],
 "top": [{"key": "ESCAPE", "label": "II"}, {"key": "ENTER", "label": "OK"}]}
```

Límites: solo Maven, probado solo con jME 3.8.1. El código con `java.awt`, `javax.swing` o LWJGL directo hay que sustituirlo a mano. Probado con un juego 3D real con física Bullet (menú, pelea y pausa en pantalla virtual, entre 27 y 51 FPS en el teléfono de pruebas) y con el proyecto mínimo de `tests/fixtures/engine/jme`.

## Compilar cualquier proyecto: `fca build`

Detecta los lenguajes y sistemas de construcción de una carpeta, prueba las rutas disponibles por orden y comprueba que el resultado sea del destino pedido.

```sh
fca ecosystems PROYECTO
fca toolchains
fca build PROYECTO --output SALIDA --trust --run
fca build PROYECTO --output SALIDA --trust --target x86_64-linux-musl --target windows --target wasm
```

- `--trust` permite ejecutar los scripts del proyecto (Make, Gradle, npm...). Sin él solo se compilan lenguajes que no ejecutan código propio al compilar.
- `--online` permite descargar dependencias.
- `--run` ejecuta el resultado: directo, con QEMU (Linux de otra arquitectura) o con WASI.
- Se trabaja sobre una copia; la fuente no se toca. `SALIDA/report.json` guarda los intentos, los errores y los artefactos.
- `FCA_BUILD_SLOTS` (1) limita las compilaciones simultáneas y `FCA_MIN_FREE_MB` (1200) la memoria libre que se espera antes de cada paso.

`compatibility.json` dice qué funciona de verdad. `verificado` significa que el programa se ejecutó e imprimió lo esperado; `alternativa`, que el programa funciona pero lo construyó otro adaptador; `compilado`, que el binario es del destino correcto pero no se ha ejecutado. Se rehace con `fca matrix --output SALIDA`.

Para añadir un ecosistema basta un archivo `.py` en una carpeta de `FCA_PLUGINS` (o un paquete con el punto de entrada `fca.adapters`) que llame a `register(Adapter(...))`; `fca/languages/classic.py` sirve de ejemplo.

## Direct3D y HLSL

```sh
python -m fca engine d3d --check ./comprobacion
python -m fca hlsl shader.hlsl --stage frag --entry main --output shader.glsl
```

`engine d3d` descarga DXVK 2.6.2 y lo compila para Android (ARM64), de modo que Direct3D 9 y 11 funcionen sobre Vulkan. Necesita `git`, `meson`, `ninja`, `glslang`, `clang`, `pkg-config` y el sysroot del NDK. `--check` además dibuja en el teléfono y lee los píxeles de vuelta (usa root). Enlazar esas bibliotecas en tu juego y empaquetarlas todavía se hace desde Python, con `build_android(..., bundle=...)` en `fca/build/android.py`.

`hlsl` traduce un shader HLSL a GLSL ES con `glslang` y `spirv-cross`.

Probado en un teléfono con un programa de comprobación (Direct3D 9 y 11) y con la demo de [OpenLara](https://github.com/XProger/OpenLara) sobre Direct3D 9.

## APK de 32 bits

```sh
python -m fca engine arm32   # baja lo que falta del NDK, compila SDL2 y SDL2_gfx e imprime sus rutas
python -m fca transmute ./mi-proyecto --target android-arm32 --apk ...
```

Usa en `transmute` las rutas que imprime `engine arm32`. Las APK se generan, pero **nunca se han ejecutado en un dispositivo**.

Para juegos que ya traen sus propios controles táctiles, `--no-touch-buttons` evita que FCA ponga otros encima.

## Comprobar en un dispositivo

```sh
python -m fca verify ./salida --serial "$serial" --quick
python -m fca report ./salida
```

`serial` es el identificador de `adb devices`. Hacen falta `adb`, `scrcpy` y `ffmpeg`. La comprobación instala la APK, la abre en una pantalla virtual, confirma que la actividad está en primer plano y guarda la grabación y un fotograma en `reports/`.

## Medir sobre el corpus

```sh
python -m fca corpus --root ./proyectos --output corpus-report.json
python -m fca corpus --root ./proyectos --split reserved
```

`--root` es una carpeta con una subcarpeta por cada id de [tests/corpus.json](tests/corpus.json). El comando analiza cada proyecto, guarda el detalle en el JSON y muestra por pantalla el recuento por oleada y por grupo (entrenamiento, reservado, reto). Mide el análisis, no la compilación: un proyecto puede salir bien aquí y fallar al compilar.

## Estado

Es un proyecto en marcha y la cobertura es parcial. [tests/corpus.json](tests/corpus.json) fija la revisión exacta de cada proyecto de prueba y [capabilities.json](capabilities.json) lista lo que está comprobado de verdad. Las pruebas (`python -m unittest discover -s tests`) no necesitan pantalla ni teléfono.

## Licencia

Copyright (c) 2026 bainingbun-lang. FCA es [GPL-3.0](LICENSE): puedes usarlo, cambiarlo y venderlo, pero si lo repartes debes compartir el código con la misma licencia y conservar esta mención.

El código que FCA mete en tus apps (`runtime/`, `fca/engine/compat/`, `fca/engine/jmert/` y el código generado) es [MIT](LICENSE-MIT), para que las apps portadas no estén obligadas a usar GPL.

#FullCodeAlchemist #Termux #Android #ARM64 #SDL2 #GameDev #Win32 #Porting #OpenSource

### Proyectos públicos de GitHub

Ejecuta `fca apk https://github.com/PROPIETARIO/REPOSITORIO` donde FCA pueda crear `fca-out`. Puedes cambiar la salida con `--output DIR`. Por defecto se descarga un ZIP de HEAD. Para repetir una versión concreta usa `--revision` con el SHA completo de 40 caracteres. Revisa las fuentes antes de añadir `--trust`, que permite ejecutar los scripts de compilación. El ZIP carece del historial de Git y de las revisiones fijadas de los submódulos.

### Diagnóstico local

Guarda la salida de `adb logcat -d` y ejecuta `fca diagnose registro.txt`. El resumen cuenta indicios de fallos y muestra rutas relativas de recursos ausentes. Conviene capturar solo el proceso de la aplicación, pues el registro completo puede mezclar errores de varios programas. No se envía el archivo a ningún servicio.

En proyectos Python, `fca apk PROYECTO --repair-log registro.txt --output salida-nueva` puede recuperar imágenes, fuentes y audio si el error de Python indica una ruta relativa cuya única diferencia son las mayúsculas. Copia el archivo con el nombre esperado en el área temporal de empaquetado y conserva las fuentes. No sustituye dependencias ausentes.
