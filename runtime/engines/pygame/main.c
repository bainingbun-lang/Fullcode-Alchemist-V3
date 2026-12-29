#include <Python.h>
#include <SDL.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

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
    snprintf(path, sizeof path, "%s/log.txt", root);
    freopen(path, "w", stdout);
    dup2(fileno(stdout), fileno(stderr));
    setvbuf(stdout, NULL, _IOLBF, 0);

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
