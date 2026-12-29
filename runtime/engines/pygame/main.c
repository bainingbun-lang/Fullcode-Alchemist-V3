#include <Python.h>
#include <stdint.h>
#include <SDL.h>
#include <android/log.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static void *forward(void *stream) {
    FILE *lines = fdopen((int)(intptr_t)stream, "r");
    char line[1000];
    while (lines && fgets(line, sizeof line, lines)) __android_log_write(ANDROID_LOG_INFO, "python", line);
    return NULL;
}

int main(int argc, char *argv[]) {
    const char *files = SDL_AndroidGetInternalStoragePath();
    char root[512], game[600], entry[900], path[1400];
    snprintf(root, sizeof root, "%s/python", files);
    snprintf(game, sizeof game, "%s/game", root);
    snprintf(path, sizeof path, "%s/entry.txt", root);
    FILE *f = fopen(path, "r");
    char script[200] = "main.py";
    if (f) {
        if (fgets(script, sizeof script, f)) script[strcspn(script, "\r\n")] = 0;
        fclose(f);
    }
    int as_module = !strncmp(script, "-m ", 3);
    snprintf(entry, sizeof entry, "%s/%s", game, as_module ? script + 3 : script);
    snprintf(path, sizeof path, "%s/site-packages:%s", root, game);
    setenv("PYTHONPATH", path, 1);
    setenv("PYTHONDONTWRITEBYTECODE", "1", 1);
    setenv("HOME", files, 1);
    setenv("PYGAME_HIDE_SUPPORT_PROMPT", "1", 1);
    snprintf(path, sizeof path, "%s", entry);
    char *slash = strrchr(path, '/');
    if (slash) *slash = 0;
    chdir(as_module ? game : path);
    int channel[2];
    pthread_t reader;
    if (!pipe(channel) && !pthread_create(&reader, NULL, forward, (void *)(intptr_t)channel[0])) {
        dup2(channel[1], STDOUT_FILENO);
        dup2(channel[1], STDERR_FILENO);
        setvbuf(stdout, NULL, _IOLBF, 0);
    }

    PyConfig config;
    PyConfig_InitPythonConfig(&config);
    config.parse_argv = 0;
    config.install_signal_handlers = 0;
    PyConfig_SetBytesString(&config, &config.home, root);
    char *arguments[] = {entry};
    PyConfig_SetBytesArgv(&config, 1, arguments);
    if (as_module)
        PyConfig_SetBytesString(&config, &config.run_module, script + 3);
    else
        PyConfig_SetBytesString(&config, &config.run_filename, entry);
    PyStatus status = Py_InitializeFromConfig(&config);
    PyConfig_Clear(&config);
    if (PyStatus_Exception(status)) {
        SDL_Log("Python no arranco: %s", status.err_msg ? status.err_msg : "?");
        return 1;
    }
    return Py_RunMain();
}
