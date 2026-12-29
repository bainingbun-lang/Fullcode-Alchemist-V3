# FullCode Alchemist

**Turn desktop source code into Android APKs, on the phone itself.** No PC needed.

FCA (FullCode Alchemist) runs in Termux and builds ARM64 APKs from C and C++ projects. It uses rules and static analysis, no language model, and always works on a copy of your project.

[Documentación completa en español](README.es.md)

![LinCity-NG running on Android](docs/media/lincityng.gif)

## Stay safe

- Download FCA only from github.com/bainingbun-lang/Fullcode-Alchemist-V3.
- Do not trust an APK that claims to be FCA.
- Porting a project does not make it safe: only build code you trust, and check the permissions before installing.
- FCA never asks for passwords or payments. Some optional device-testing and Winlator features use root (`su`).

## Ports running on a real phone

Recorded on an Android virtual display.

| Project | License | What the clip shows |
| --- | --- | --- |
| [LinCity-NG](https://github.com/lincity-ng/lincity-ng) | GPL | City running, map panning |
| [SuperTux](https://github.com/SuperTux/supertux) | GPL | Intro with touch controls |
| [Neverball](https://github.com/Neverball/neverball) | GPL | Main menu |
| [Audacity](https://github.com/audacity/audacity) | GPL | Interface and menus, no audio shown |
| [OpenTTD](https://github.com/OpenTTD/OpenTTD) | GPL | Main menu with the background game |
| [Endless Sky](https://github.com/endless-sky/endless-sky) | GPL | Still screens: menu and new game intro. No on-screen keyboard; gameplay and sound untested |

![SuperTux build and gameplay](docs/media/supertux-demo.gif)

**SuperTux, from source to gameplay** (build log sped up, 13 min 42 s in real time). [Watch with sound](docs/media/supertux-demo.mp4). SuperTux is by the [SuperTux team](https://github.com/SuperTux/supertux).

![SuperTux](docs/media/supertux.gif)
![Neverball](docs/media/neverball.gif)
![Audacity](docs/media/audacity.gif)
![OpenTTD](docs/media/openttd.gif)
![Endless Sky](docs/media/endless-sky.gif)

All game names, art and code belong to their authors. These projects are not affiliated with FCA.

## Example APKs

Some APKs built with FCA are published here: https://github.com/bainingbun-lang/fca-apks

## What it can do

- **`apk`**: one command from source to APK. It recognises the project (Ren'Py, RPG Maker, Gradle, jMonkeyEngine, CMake with SDL2, SDL3, Qt or GLUT, SDL2 or GLUT programs without CMake, other C/C++, ncurses terminal games, Java Swing/AWT, Rust) and runs the matching route: `python -m fca apk PROJECT --output out --trust`. The Gradle route needs an Android SDK; pygame, tkinter and pyglet have an experimental Python route. Rust projects using macroquad or SDL2 are built with Cargo (see [docs/rust.md](docs/rust.md)). SDL2/SDL3 projects also take `--touch buttons.json` (on-screen buttons), `--data folder` (files shipped inside the APK), `--import-data FILE` (ask for the game's folder on first start) and `--env NAME=VALUE`. Rust SDL2 projects also take `--arg VALUE`. Swing/AWT programs are compiled with `javac` and `d8` against a small stand-in for `java.awt` and `javax.swing` that covers only part of the toolkit; they need `android.jar` and an empty output folder.
- **`transmute`**: C/C++ with SDL2 and OpenGL ES (CMake or Makefile) to APK, with on-screen touch buttons. Small Win32 programs work through a built-in Win32 layer on top of SDL2.
- **`engine`**: finds what a project is missing on Android, builds the libraries it needs and packages the APK. Also handles jMonkeyEngine (Java) games.
- **`port`**: packages RPG Maker MV/MZ, Ren'Py and pygame games.
- **`winbuild`**: builds a Windows `.exe` to run in Winlator, when porting is not possible.
- **`build`**: detects the languages and build systems of a folder and builds it. [`compatibility.json`](compatibility.json) says what has actually been run.
- **`engine d3d`** and **`hlsl`**: build [DXVK](https://github.com/doitsujin/dxvk) so Direct3D 9 and 11 run on Vulkan, and translate HLSL shaders to GLSL ES.

## What it cannot do yet

- Direct3D support is partial: the DXVK libraries are built for you, but linking them into your game is still manual. No Direct3D 8, 10 or 12. Tried on one phone only.
- 32-bit APKs (`--target android-arm32`) build, but have never been run on a device.
- It does not port `.exe` files. You need the source code.
- It will not port every project. Held-out test projects failed on the first try and needed generic fixes.
- Touch and sound are not thoroughly tested on the larger ports.

## Try it

You need Python 3.10 or newer. Analyzing a project does not run its build scripts:

```sh
git clone https://github.com/bainingbun-lang/Fullcode-Alchemist-V3
cd Fullcode-Alchemist-V3
python -m fca analyze /path/to/your/project
```

Building an APK also needs Clang, an Android NDK sysroot, `android.jar` (API 35), `javac`, `d8`, `aapt2`, `zipalign`, `apksigner` and the SDL2 libraries built for Android. See the [full commands](README.es.md#generar-una-apk) (Spanish).

```sh
python -m fca engine port ./windows-c-project --output out --trust
```

`--trust` runs the project's build scripts. Only use it on code you trust.

## Feedback

This is a work in progress. Tried it on a project? Open an issue with what broke, or tell me what you want ported next.

## License

Copyright (c) 2026 bainingbun-lang. FCA is [GPL-3.0](LICENSE): you may use, change and sell it, but if you distribute it you must share the source under the same license and keep this credit.

The code FCA puts inside your apps (`runtime/`, `fca/engine/compat/`, `fca/engine/jmert/` and generated code) is [MIT](LICENSE-MIT), so ported apps are not forced to use GPL.

## Support the project

Crypto donations. Use the address that matches your network; funds sent on another one may be lost.

**Ethereum, BNB Smart Chain (BEP20), Polygon, Arbitrum, Base**

```
0xdD601de7bf1567D0CECB31A40Ea2c6Fd6023E23a
```

**Bitcoin**

```
bc1qs3xcglxgujvxr6hpfj4fkjn7h0skl3ra0hrpqj
```

**Solana**

```
HNg5o827Ai8MagUHEJbQDnpX6rFAtEDYCjW3GpBFrJBv
```

**TRON (TRC20)**

```
TXRXrdLDYvpTRQZyuGKjppzEj57ZTJnZW3
```

### Public GitHub projects

Run `fca apk https://github.com/OWNER/REPOSITORY` from a directory where FCA can create `fca-out`. Use `--output DIR` to choose a different destination. If the repository has several programs, use `--subdir path/to/program` to select one before detection. This also works for local sources. The path must stay within the source directory and cannot follow symbolic links. The default download is a ZIP snapshot of HEAD. Use `--revision` with a full 40-character commit SHA for reproducibility. Review the source before adding `--trust`, which allows project build scripts to run. ZIP snapshots do not include Git history or pinned submodule revisions.

### Local diagnostics

Run `fca diagnose logcat.txt` on a saved Android log. Capture only the app process to avoid mixing unrelated errors. The command counts common failure signals locally and lists relative paths of missing assets. For Python projects, `fca apk PROJECT --repair-log logcat.txt --output new-output` can fix filename case mismatches reported by Python for images, fonts and audio. It copies uniquely matched assets under the requested names in the staging directory, leaving the source untouched.
