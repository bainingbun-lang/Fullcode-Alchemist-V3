# Linux x86_64 a Android arm64 con SDL2

Probado en Ubuntu 24.04 x86_64 con Java 17, sin Docker. Desde la raíz de FCA, en una máquina de compilación dedicada y sin credenciales, instala los paquetes y prepara el entorno como usuario normal.

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl git unzip zip python3 cmake ninja-build build-essential openjdk-17-jdk-headless patchelf pkg-config file util-linux
bash scripts/linux-ndk/setup.sh
source scripts/linux-ndk/env.sh
```

Usa un directorio exclusivo, por defecto `~/linux`. Para cambiarlo, exporta `FCA_DEPS` con una ruta absoluta antes de ejecutar ambos scripts. Repite el `source` en cada sesión interactiva. La preparación verifica los SHA-256 de los ZIP de Google, extrae NDK r27c, plataforma 35 y Build Tools 35.0.0, compila SDL2 2.30.12 y SDL2_gfx para arm64-v8a con API 24 y crea una clave local de depuración. No distribuyas esa clave ni la uses para publicación.

## Prueba mínima

```bash
python3 -m fca apk tests/linux-sdl2 --trust --jobs 2 --output "$HOME/test1"
apk="$HOME/test1/azul.apk"
apksigner verify --verbose "$apk"
unzip -Z1 "$apk" | grep '^lib/'
while read -r lib; do
    unzip -p "$apk" "$lib" | file -
done < <(unzip -Z1 "$apk" | grep '\.so$')
```

La ruta CMake de FCA (`survey`) necesita acceso a Internet al preparar dependencias. En esta prueba descargó automáticamente el sysroot r28c y SDL2 2.32.10 en `$FCA_DEPS`. El compilador sigue siendo Clang del NDK r27c. Las variables de SDL2 y gfx del entorno quedan disponibles para la ruta `engine port`.

Se verificó la firma v3 y se identificaron tres ELF AArch64 en `lib/arm64-v8a` (SDL2, libc++_shared y main). En Redroid 12 x86_64 con traducción ARM64 se instaló y arrancó el APK. La captura confirmó el fondo azul RGB (20, 80, 200).

## Lotes

```bash
bash scripts/linux-ndk/batch.sh "$HOME/lote-01" "$HOME/proyectos/a" "$HOME/proyectos/b"
```

Usa rutas de proyectos revisados. El script activa `--trust`, que permite ejecutar los scripts de compilación de cada proyecto. El directorio de salida debe ser nuevo y estar fuera de los proyectos. El lote carga el entorno, bloquea otros lotes con el mismo FCA_DEPS y ejecuta un proyecto a la vez con dos trabajos internos. No ejecutes compilaciones manuales en paralelo.

Cada fila de `results.tsv` contiene número, código de salida de FCA y origen. Consulta `1.log` y el directorio `1/` para el primero. Si falla un proyecto, el lote sigue y al final devuelve 1. Un código 0 de FCA solo indica que el comando terminó correctamente.
