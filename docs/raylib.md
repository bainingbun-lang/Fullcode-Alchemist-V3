# raylib en fca apk

La ruta reconoce un único programa C o C++ con main e inclusión de raylib.h, raylib.hpp o raylib-cpp.hpp (cabeceras del proyecto o de $FCA_DEPS/raylib-cpp/include). Los main de archivos de prueba se descartan. Al arrancar, los recursos se copian a la carpeta de la app, que es la carpeta actual, para que fopen, ifstream y las rutas ./ funcionen. Compila directamente las unidades con Clang del NDK, GLES2 y NativeActivity para arm64-v8a, API mínima 28. No descarga dependencias ni ejecuta scripts del proyecto. Usa las fuentes completas de raylib en raylib/src o bajo external, vendor, third_party o lib. También busca $FCA_DEPS/raylib/src. FCA_RAYLIB_SRC tiene prioridad y apunta al directorio que contiene rcore.c. Para raylib-cpp se necesitan sus cabeceras en el proyecto.

## Lote en el host asignado

Usar la revisión integrada de FCA y activar el entorno Android del host. Comprobar que clang y clang++ son los del NDK, que ANDROID_NDK_HOME contiene sources/android/native_app_glue y que están configurados NDK_SYSROOT, ANDROID_JAR y FCA_ANDROID_KEYSTORE. Se necesitan aapt2, zipalign y apksigner. Si falta raylib en el proyecto, preparar previamente sus fuentes, por ejemplo la versión 5.5 en $FCA_DEPS/raylib. Se han compilado APK de prueba con raylib 5.5.

Desde la raíz de FCA, pasar como argumentos los ID asignados al host. Ejecutar un único lote por máquina.

```bash
lote_raylib() {
    local lote id
    lote=$(mktemp -d "$HOME/raylib-XXXXXX") || return 1
    printf '%s\n' "$lote"
    for id in "$@"; do
        if python3 -m fca apk "$HOME/projects/$id" --output "$lote/$id" --jobs 2 >"$lote/$id.log" 2>&1 &&
           apksigner verify "$lote/$id/raylib.apk" >>"$lote/$id.log" 2>&1; then
            printf '%s firma verificada\n' "$id"
        else
            printf '%s revisar %s/%s.log\n' "$id" "$lote" "$id"
        fi
    done
}
```

Revisar la ruta elegida en el log. En pruebas, instalar cada APK firmado, abrir la actividad, comprobar logcat, recursos e interacción y guardar captura antes de declarar éxito.

## Ajuste de pantalla

En el backend Android de raylib 5.5, una ventana mayor que la pantalla podía perder la parte superior o lateral de la imagen. FCA conserva las dimensiones solicitadas por el programa, añade márgenes para mantener la proporción de la pantalla y deja que Android reduzca el búfer completo. Los márgenes también se usan para convertir las coordenadas táctiles.

La corrección se activa cuando FCA reconoce el código de inicialización afectado. Se conserva el comportamiento de raylib cuando la ventana ya cabe, cuando el búfer calculado supera 4096 píxeles en cualquiera de sus dimensiones o cuando Android rechaza el cambio. En estos dos últimos casos puede persistir el recorte.

## Límites

Se presupone un único ejecutable sin generación de código ni dependencias de enlace adicionales. Se omiten tests, examples y directorios de compilación habituales. Los recursos admitidos en _ASSETS conservan rutas relativas a la raíz. TXT, JSON y CSV solo se incluyen bajo assets, data, resources, res, levels o maps. Los accesos directos al sistema de archivos, controles de escritorio y shaders GLSL de escritorio pueden necesitar adaptación. La orientación se fija a horizontal.

`python3 -m pytest -q tests/test_raylib.py tests/test_raylib_screen.py tests/test_apk_command.py` comprueba la ruta y el empaquetado simulado. La prueba ARM64 requiere clang, clang++, ld.lld y readelf. Usa fuentes mínimas sintéticas sin bibliotecas del sistema Android.
