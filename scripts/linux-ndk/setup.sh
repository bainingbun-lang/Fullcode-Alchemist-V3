set -euo pipefail
source "$(dirname "$0")/env.sh"
[[ $(uname -sm) == 'Linux x86_64' ]]
mkdir -p "$FCA_DEPS"
cd "$FCA_DEPS"
download() {
    local zip="$1.zip" hash="$2"
    if [[ ! -f "$zip" ]]; then
        curl -fSL --retry 3 "https://dl.google.com/android/repository/$zip" -o "$zip.part"
        mv "$zip.part" "$zip"
    fi
    echo "$hash  $zip" | sha256sum -c -
    unzip -qo "$zip"
}
checkout() {
    if [[ ! -d "$2" ]]; then
        git clone "https://github.com/$1.git" "$2"
        git -C "$2" checkout --detach "$3"
    fi
    [[ $(git -C "$2" rev-parse HEAD) == "$3" ]]
}
download android-ndk-r27c-linux 59c2f6dc96743b5daf5d1626684640b20a6bd2b1d85b13156b90333741bad5cc
download platform-35_r02 0988cacad01b38a18a47bac14a0695f246bc76c1b06c0eeb8eb0dc825ab0c8e0
download build-tools_r35_linux bd3a4966912eb8b30ed0d00b0cda6b6543b949d5ffe00bea54c04c81e1561d88
checkout libsdl-org/SDL SDL2 8236e01a9f758d15927624925c6043f84d8a261f
checkout ferzkopp/SDL2_gfx gfx 1d73e237fac8ecd25358a43e30a5cb153fdb361f
cmake -S SDL2 -B build -G Ninja -DCMAKE_TOOLCHAIN_FILE="$ANDROID_NDK_HOME/build/cmake/android.toolchain.cmake" \
    -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-24 -DCMAKE_BUILD_TYPE=Release -DSDL_STATIC=OFF -DSDL_TEST=OFF
cmake --build build -j2
cd "$FCA_DEPS/build"
for file in "$GFX_INC"/SDL2_*.c; do
    aarch64-linux-android24-clang -O2 -fPIC -I"$SDL_INC" -Iinclude-config-release/SDL2 -c "$file"
done
llvm-ar rcs "$GFX_LIB" SDL2_*.o
if [[ ! -f "$FCA_ANDROID_KEYSTORE" ]]; then
    keytool -genkeypair -keystore "$FCA_ANDROID_KEYSTORE" -storepass android -keypass android \
        -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Android Debug"
fi
