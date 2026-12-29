# pkg-config files and the libtiff OpenToonz carries; $SOURCE is FCA's copy, $DEPS the merged libraries
ln -sfn "$PREFIX/include/boost" "$DEPS/include/boost"
mkdir -p "$DEPS/lib/pkgconfig"
pc() {
  printf 'prefix=%s\nlibdir=${prefix}/lib\nincludedir=${prefix}/include\nName: %s\nDescription: %s\nVersion: %s\nLibs: -L${libdir} %s\nCflags: -I${includedir} %s\n' \
    "$DEPS" $1 $1 $2 "$3" "$4" > "$DEPS/lib/pkgconfig/$1.pc"
}
pc liblz4 1.10.0 -llz4 ""
pc libusb-1.0 1.0.30 -lusb-1.0 '-I${includedir}/libusb-1.0'
pc freetype2 26.2.20 '-lfreetype -lz' '-I${includedir}/freetype2'
pc glew 2.2.0 '-lGLEW -lGL' ""
pc libmypaint 1.6.1 '-lmypaint -ljson-c -lm' '-I${includedir}/libmypaint -I${includedir}/json-c'

TIFF="$SOURCE/thirdparty/tiff-4.0.3"
rm -rf "$DEPS/tiff"
cp -r "$TIFF" "$DEPS/tiff"
cd "$DEPS/tiff"
find . -type f -exec sed -i 's/\r$//' {} +
touch aclocal.m4 configure libtiff/*.in Makefile.in */Makefile.in
UNWIND=$(echo "$SYSROOT"/../lib/clang/*/lib/linux/aarch64/libunwind.a)
CC="clang --target=aarch64-linux-android28 --sysroot=$SYSROOT" CFLAGS="-O2 -fPIC -I$DEPS/include" \
  LDFLAGS="-L$DEPS/lib $UNWIND --unwindlib=none" bash ./configure --build=aarch64-unknown-linux-gnu \
  --host=aarch64-unknown-linux-gnu --disable-shared --disable-cxx --disable-jbig --disable-lzma \
  --with-jpeg-include-dir="$DEPS/include" --with-jpeg-lib-dir="$DEPS/lib"
make -C port -j3
make -C libtiff -j3 install prefix="$DEPS" libdir="$DEPS/lib" includedir="$DEPS/include"
cp libtiff/{tiffiop.h,tif_dir.h,tif_config.h,tiffconf.h} "$DEPS/include/"
mkdir -p "$TIFF/libtiff/.libs"
cp libtiff/{tif_config.h,tiffconf.h} "$TIFF/libtiff/"
cp "$DEPS/lib/libtiff.a" "$TIFF/libtiff/.libs/"
