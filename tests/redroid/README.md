# Prueba nativa de redroid

En Linux con NDK, aapt, zip, apksigner y una clave de pruebas, ejecutar desde este directorio. FRAMEWORK apunta a android.jar y KEYSTORE al almacén de pruebas.

```bash
set -e
src=$PWD
cd "$(mktemp -d)"
for abi in arm64-v8a x86_64; do
    arch=${abi/arm64-v8a/aarch64}
    mkdir -p lib/"$abi"
    "$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin/${arch}-linux-android31-clang" -shared -fPIC "$src/probe.c" -landroid -o "lib/$abi/libmain.so"
    aapt package -M "$src/AndroidManifest.xml" -I "$FRAMEWORK" -F "$abi.apk"
    zip -q "$abi.apk" "lib/$abi/libmain.so"
    apksigner sign --ks "$KEYSTORE" "$abi.apk"
done
pwd
```

Con redroid publicado únicamente en el bucle local del servidor, mantener abierta una terminal con el túnel.

```bash
ssh -NT -o ExitOnForwardFailure=yes -L 127.0.0.1:15555:127.0.0.1:5555 pruebas
```

Desde el directorio de los APK en otra terminal, sobre una instancia sin la prueba instalada, ejecutar lo siguiente.

```bash
set -e
export ANDROID_SERIAL=127.0.0.1:15555
adb connect "$ANDROID_SERIAL"
adb shell getprop sys.boot_completed
for abi in arm64-v8a x86_64; do
    adb install --no-incremental "$abi.apk"
    adb shell am start -W -n org.fca.redroidprobe/android.app.NativeActivity
    sleep 2
    adb shell dumpsys package org.fca.redroidprobe | grep -F "primaryCpuAbi=$abi"
    adb shell pidof org.fca.redroidprobe
    adb exec-out screencap -p > "$abi.png"
    adb uninstall org.fca.redroidprobe
done
adb disconnect "$ANDROID_SERIAL"
```

Comprobar que el tercio central es verde (#20ce72) para ARM64 y azul (#2077ec) para x86_64, con laterales oscuros (#0c1823). Cerrar el túnel con Ctrl+C.
