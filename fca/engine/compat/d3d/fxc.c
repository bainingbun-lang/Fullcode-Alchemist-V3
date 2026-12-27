/* What fxc does, for a phone: compiles HLSL to DXBC with the d3dcompiler of Wine and writes a C array. */
#include <windows.h>
#include <d3dcompiler.h>
#include <stdio.h>
#include <string.h>

int wmain(int argc, wchar_t **argv)
{
    D3D_SHADER_MACRO macros[64] = {{0}};
    static char text[64][128];
    char entry[64], profile[16], name[128];
    ID3DBlob *code = NULL, *errors = NULL;
    HRESULT hr;
    FILE *out;
    int i, count = 0;

    if (argc < 6) { fputs("usage: fxc source entry profile output name [NAME[=VALUE]...]\n", stderr); return 2; }
    for (i = 6; i < argc && count < 63; i++, count++) {
        char *value;
        wcstombs(text[count], argv[i], sizeof text[count] - 1);
        value = strchr(text[count], '=');
        if (value) *value++ = 0;
        macros[count].Name = text[count];
        macros[count].Definition = value ? value : "1";
    }
    wcstombs(entry, argv[2], sizeof entry - 1);
    wcstombs(profile, argv[3], sizeof profile - 1);
    wcstombs(name, argv[5], sizeof name - 1);
    hr = D3DCompileFromFile(argv[1], macros, D3D_COMPILE_STANDARD_FILE_INCLUDE, entry, profile,
                            D3DCOMPILE_ENABLE_BACKWARDS_COMPATIBILITY | D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, &code, &errors);
    if (FAILED(hr)) {
        fprintf(stderr, "compile failed 0x%08lx\n%s\n", (unsigned long)hr,
                errors ? (const char *)errors->lpVtbl->GetBufferPointer(errors) : "");
        return 1;
    }
    out = _wfopen(argv[4], L"w");
    if (!out) return 1;
    fprintf(out, "const BYTE %s[] =\n{\n", name);
    for (i = 0; i < (int)code->lpVtbl->GetBufferSize(code); i++)
        fprintf(out, "%u,%s", ((unsigned char *)code->lpVtbl->GetBufferPointer(code))[i], i % 24 == 23 ? "\n" : "");
    fputs("\n};\n", out);
    return fclose(out) ? 1 : 0;
}
