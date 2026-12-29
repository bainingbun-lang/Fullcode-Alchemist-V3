#include <android_native_app_glue.h>
#include <android/asset_manager.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#ifndef FCA_DEPTH
#define FCA_DEPTH 0
#endif

struct android_app *GetAndroidApp(void);
int __real_main(int argc, char **argv);

static void extract(AAssetManager *manager, const char *name)
{
    char path[1024], block[65536];
    struct stat found;
    if (strlen(name) >= sizeof(path)) return;
    strcpy(path, name);
    for (char *slash = strchr(path, '/'); slash; slash = strchr(slash + 1, '/')) {
        *slash = 0;
        mkdir(path, 0700);
        *slash = '/';
    }
    if (stat(path, &found) == 0) return;
    AAsset *asset = AAssetManager_open(manager, name, AASSET_MODE_STREAMING);
    if (!asset) return;
    FILE *out = fopen(path, "wb");
    if (out) {
        int size, complete = 1;
        while ((size = AAsset_read(asset, block, sizeof(block))) > 0)
            complete &= fwrite(block, 1, (size_t)size, out) == (size_t)size;
        complete &= fclose(out) == 0 && size == 0;
        if (!complete) remove(path);
    }
    AAsset_close(asset);
}

int __wrap_main(int argc, char **argv)
{
    ANativeActivity *activity = GetAndroidApp()->activity;
    AAsset *list = chdir(activity->internalDataPath) == 0
        ? AAssetManager_open(activity->assetManager, "fca-files.txt", AASSET_MODE_BUFFER) : NULL;
    if (list) {
        char name[1024], byte;
        size_t length = 0;
        while (AAsset_read(list, &byte, 1) == 1) {
            if (byte == '\n') {
                name[length] = 0;
                extract(activity->assetManager, name);
                length = 0;
            } else if (length + 1 < sizeof(name)) {
                name[length++] = byte;
            }
        }
        AAsset_close(list);
    }
    static char folder[1024];
    size_t end = (size_t)snprintf(folder, sizeof(folder), "%s", activity->internalDataPath);
    for (int level = 0; level < FCA_DEPTH && end + 9 < sizeof(folder); ++level) {
        strcpy(folder + end, "/fca-run");
        end += 8;
        mkdir(folder, 0700);
    }
    if (FCA_DEPTH && chdir(folder) == 0) activity->internalDataPath = folder;
    return __real_main(argc, argv);
}
