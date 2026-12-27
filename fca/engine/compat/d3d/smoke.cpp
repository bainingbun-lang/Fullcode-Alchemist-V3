// An SDL app that renders with Direct3D 11 and 9 through DXVK, reads the pixels back and then keeps a triangle on screen.
#include <windows.h>
#include <d3d11.h>
#include <d3d9.h>
#include <SDL.h>
#include <cstdarg>
#include <cstdio>
#include <unistd.h>

// kept in a file as well: not every phone lets the log be read
static FILE *results = nullptr;

static void say(const char *format, ...) {
    va_list args;
    va_start(args, format);
    if (results) { va_list copy; va_copy(copy, args); std::vfprintf(results, format, copy); std::fflush(results); va_end(copy); }
    std::vprintf(format, args);
    std::fflush(stdout);
    va_end(args);
}

static int fail(const char *what, long code) { say("FAIL %s (0x%08lx)\n", what, code & 0xffffffff); return 1; }

static int d3d11() {
    ID3D11Device *device = nullptr; ID3D11DeviceContext *context = nullptr; D3D_FEATURE_LEVEL level;
    HRESULT hr = D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, 0, nullptr, 0, D3D11_SDK_VERSION,
                                   &device, &level, &context);
    if (FAILED(hr)) return fail("D3D11CreateDevice", hr);
    D3D11_TEXTURE2D_DESC desc = {};
    desc.Width = desc.Height = 64; desc.MipLevels = desc.ArraySize = 1; desc.SampleDesc.Count = 1;
    desc.Format = DXGI_FORMAT_R8G8B8A8_UNORM; desc.BindFlags = D3D11_BIND_RENDER_TARGET;
    ID3D11Texture2D *target = nullptr, *copy = nullptr; ID3D11RenderTargetView *view = nullptr;
    if (FAILED(hr = device->CreateTexture2D(&desc, nullptr, &target))) return fail("CreateTexture2D", hr);
    if (FAILED(hr = device->CreateRenderTargetView(target, nullptr, &view))) return fail("CreateRenderTargetView", hr);
    const FLOAT color[4] = {0.f, 1.f, 0.f, 1.f};
    context->ClearRenderTargetView(view, color);
    desc.BindFlags = 0; desc.Usage = D3D11_USAGE_STAGING; desc.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
    if (FAILED(hr = device->CreateTexture2D(&desc, nullptr, &copy))) return fail("staging texture", hr);
    context->CopyResource(copy, target);
    D3D11_MAPPED_SUBRESOURCE map;
    if (FAILED(hr = context->Map(copy, 0, D3D11_MAP_READ, 0, &map))) return fail("Map", hr);
    unsigned pixel = *static_cast<const unsigned *>(map.pData);
    context->Unmap(copy, 0);
    copy->Release(); view->Release(); target->Release(); context->Release(); device->Release();
    if (pixel != 0xff00ff00u) return fail("D3D11 pixel", pixel);
    say("OK d3d11 feature level 0x%x\n", level);
    return 0;
}

static int d3d9(HWND window) {
    IDirect3D9 *d3d = Direct3DCreate9(D3D_SDK_VERSION);
    if (!d3d) return fail("Direct3DCreate9", 0);
    D3DPRESENT_PARAMETERS params = {};
    params.Windowed = TRUE; params.SwapEffect = D3DSWAPEFFECT_DISCARD; params.hDeviceWindow = window;
    params.BackBufferWidth = params.BackBufferHeight = 64; params.BackBufferFormat = D3DFMT_A8R8G8B8;
    IDirect3DDevice9 *device = nullptr;
    HRESULT hr = d3d->CreateDevice(0, D3DDEVTYPE_HAL, window, D3DCREATE_HARDWARE_VERTEXPROCESSING, &params, &device);
    if (FAILED(hr)) return fail("CreateDevice", hr);
    IDirect3DSurface9 *target = nullptr, *copy = nullptr;
    if (FAILED(hr = device->CreateRenderTarget(64, 64, D3DFMT_A8R8G8B8, D3DMULTISAMPLE_NONE, 0, FALSE, &target, nullptr)))
        return fail("CreateRenderTarget", hr);
    device->SetRenderTarget(0, target);
    device->Clear(0, nullptr, D3DCLEAR_TARGET, D3DCOLOR_XRGB(0, 0, 255), 1.f, 0);
    device->SetRenderState(D3DRS_LIGHTING, FALSE);
    device->SetRenderState(D3DRS_ZENABLE, FALSE);
    device->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE);
    struct Vertex { float x, y, z, rhw; DWORD color; } triangle[3] = {
        {32, 4, 0.5f, 1, 0xffff0000}, {60, 60, 0.5f, 1, 0xffff0000}, {4, 60, 0.5f, 1, 0xffff0000}};
    device->BeginScene();
    device->SetFVF(D3DFVF_XYZRHW | D3DFVF_DIFFUSE);
    hr = device->DrawPrimitiveUP(D3DPT_TRIANGLELIST, 1, triangle, sizeof(Vertex));
    device->EndScene();
    if (FAILED(hr)) return fail("DrawPrimitiveUP", hr);
    device->CreateOffscreenPlainSurface(64, 64, D3DFMT_A8R8G8B8, D3DPOOL_SYSTEMMEM, &copy, nullptr);
    if (FAILED(hr = device->GetRenderTargetData(target, copy))) return fail("GetRenderTargetData", hr);
    D3DLOCKED_RECT lock;
    if (FAILED(hr = copy->LockRect(&lock, nullptr, D3DLOCK_READONLY))) return fail("LockRect", hr);
    auto at = [&](int x, int y) { return reinterpret_cast<const DWORD *>(static_cast<const char *>(lock.pBits) + y * lock.Pitch)[x]; };
    DWORD inside = at(32, 40), outside = at(2, 2);
    copy->UnlockRect();
    copy->Release(); target->Release(); device->Release(); d3d->Release();
    if (inside != 0xffff0000u) return fail("D3D9 triangle pixel", inside);
    if (outside != 0xff0000ffu) return fail("D3D9 background pixel", outside);
    say("OK d3d9 fixed-function triangle\n");
    return 0;
}

// the same triangle, presented to the screen until the check stops the app
static int show(HWND window) {
    IDirect3D9 *d3d = Direct3DCreate9(D3D_SDK_VERSION);
    D3DPRESENT_PARAMETERS params = {};
    params.Windowed = TRUE; params.SwapEffect = D3DSWAPEFFECT_DISCARD; params.hDeviceWindow = window;
    IDirect3DDevice9 *device = nullptr;
    HRESULT hr = d3d->CreateDevice(0, D3DDEVTYPE_HAL, window, D3DCREATE_HARDWARE_VERTEXPROCESSING, &params, &device);
    if (FAILED(hr)) return fail("CreateDevice for the screen", hr);
    struct Vertex { float x, y, z, rhw; DWORD color; } triangle[3] = {
        {200, 40, 0.5f, 1, 0xffff0000}, {350, 280, 0.5f, 1, 0xff00ff00}, {50, 280, 0.5f, 1, 0xffffff00}};
    for (unsigned frame = 0; frame < 3000; ++frame) {
        SDL_Event event;
        while (SDL_PollEvent(&event)) if (event.type == SDL_QUIT) return 0;
        device->Clear(0, nullptr, D3DCLEAR_TARGET, D3DCOLOR_XRGB(0, 0, 90), 1.f, 0);
        device->SetRenderState(D3DRS_LIGHTING, FALSE);
        device->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE);
        device->BeginScene();
        device->SetFVF(D3DFVF_XYZRHW | D3DFVF_DIFFUSE);
        device->DrawPrimitiveUP(D3DPT_TRIANGLELIST, 1, triangle, sizeof(Vertex));
        device->EndScene();
        hr = device->Present(nullptr, nullptr, nullptr, nullptr);
        if (FAILED(hr)) return fail("Present", hr);
        if (frame == 60) { say("OK d3d9 presented 60 frames\n"); }
        SDL_Delay(16);
    }
    return 0;
}

int main(int, char **) {
    // DXVK takes an SDL_Window as HWND
    if (SDL_Init(SDL_INIT_VIDEO)) return fail("SDL_Init", 0);
    char path[512];
    std::snprintf(path, sizeof path, "%s/d3d.txt", SDL_AndroidGetExternalStoragePath());
    results = std::fopen(path, "w");
    say("START\n");
    // DXVK explains its refusals on stderr, and its logger is older than any setting made here
    if (results) dup2(fileno(results), 2);
    SDL_Window *window = SDL_CreateWindow("fca", 0, 0, 640, 360, SDL_WINDOW_VULKAN | SDL_WINDOW_FULLSCREEN);
    if (!window) return fail("SDL_CreateWindow", 0);
    HWND handle = reinterpret_cast<HWND>(window);
    int result = d3d11();
    result |= d3d9(handle);
    return result | show(handle);
}
