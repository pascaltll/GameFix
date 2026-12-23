// Mejoras dentro de la partida: profundidad de 24 bits (z-fighting) y filtrado trilineal + anisótropo. Se incluye desde c47_pad.cpp, después de DLog().
// Claves en [PAD] de c47-pad.ini:  Prof24=1 (0 = como el original)   Aniso=8 (0 = no tocar el filtro; 1 = solo trilineal; 2..16 = anisótropo)
//  - RenderOpenGL.dll+0x1FF0 elige el PRIMER formato de píxel válido con cDepthBits != 0; con Wine + radeonsi ese es uno de 16 bits. Aquí se le ocultan
//    los de menos de 24 (cDepthBits=0), solo si existe alguno de 24 que cumpla todo lo demás: si no lo hay, no se cambia nada.
//  - El cargador de texturas (RVA 0x13000) pone LINEAR_MIPMAP_NEAREST y nunca la anisotropía. Se cambia al fijar el filtro de cada textura con mipmaps.
// Convive con fuente::h_TexParam: este gancho se pone antes en la tabla de importación y el de fuente lo encadena como «original».
#pragma once
namespace partida {
static int prof24 = 1, aniso = 8, anisoMax = -1; static LONG nTex = 0;
static void (*traza)(const char *, ...) = 0;
static int (WINAPI *r_Desc)(HDC, int, UINT, LPPIXELFORMATDESCRIPTOR) = 0;
static void (WINAPI *r_TP)(unsigned, unsigned, int) = 0;

static bool Vale(const PIXELFORMATDESCRIPTOR &p, int color) {   // la misma prueba que RVA 0x1FF0, exigiendo 24 bits
    bool soft = (p.dwFlags & PFD_GENERIC_FORMAT) && !(p.dwFlags & PFD_GENERIC_ACCELERATED);
    return !soft && (p.dwFlags & 0x21) == 0x21 && p.cColorBits == color && p.cDepthBits >= 24;
}
static bool Hay24(HDC dc, int color) {
    static int visto = 0; static bool hay = false; if (visto == color) return hay;
    PIXELFORMATDESCRIPTOR p; int n = r_Desc(dc, 0, 0, 0); hay = false;
    for (int i = 1; i <= n && !hay; ++i) if (r_Desc(dc, i, sizeof p, &p)) hay = Vale(p, color);
    visto = color; if (traza) traza("partida: %d formatos de pixel, 24 bits de profundidad con color %d: %s", n, color, hay ? "si" : "no"); return hay;
}
static int WINAPI h_Desc(HDC dc, int i, UINT tam, LPPIXELFORMATDESCRIPTOR p) {
    int n = r_Desc(dc, i, tam, p);
    if (n && p && tam >= sizeof *p && p->cDepthBits && p->cDepthBits < 24 && Hay24(dc, p->cColorBits)) p->cDepthBits = 0;
    return n;
}
static void PrimeraVez() {   // con el contexto GL ya activo
    typedef void (WINAPI *GI)(unsigned, int *); GI g = (GI)GetProcAddress(GetModuleHandleA("opengl32.dll"), "glGetIntegerv"); if (!g) { anisoMax = 0; return; }
    int z = 0, m = 0, a = 0; g(0x0D56, &z); g(0x80A9, &m); g(0x84FF, &a); anisoMax = a > 0 ? a : 0;
    if (traza) traza("partida: GL_DEPTH_BITS=%d muestras=%d anisotropia maxima=%d pedida=%d", z, m, anisoMax, aniso);
}
static void WINAPI h_TP(unsigned d, unsigned p, int v) {
    if (anisoMax < 0) PrimeraVez();
    if (aniso > 0 && d == 0x0DE1 && p == 0x2801 && (v == 0x2701 || v == 0x2703)) {
        r_TP(d, p, 0x2703); int k = aniso < anisoMax ? aniso : anisoMax; if (k > 1) r_TP(d, 0x84FE, k);
        InterlockedIncrement(&nTex); return;
    }
    r_TP(d, p, v);
}
static void Cambia(HMODULE m, const char *dll, const char *fn, void *nw, void **keep) {
    BYTE *b = (BYTE *)m; IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)(b + ((IMAGE_DOS_HEADER *)b)->e_lfanew);
    DWORD rva = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT].VirtualAddress; if (!rva) return;
    for (IMAGE_IMPORT_DESCRIPTOR *d = (IMAGE_IMPORT_DESCRIPTOR *)(b + rva); d->Name; ++d) {
        if (_stricmp((char *)(b + d->Name), dll) || !d->OriginalFirstThunk) continue;
        IMAGE_THUNK_DATA *ot = (IMAGE_THUNK_DATA *)(b + d->OriginalFirstThunk), *ft = (IMAGE_THUNK_DATA *)(b + d->FirstThunk);
        for (; ot->u1.AddressOfData; ++ot, ++ft) {
            if (IMAGE_SNAP_BY_ORDINAL(ot->u1.Ordinal) || strcmp((const char *)((IMAGE_IMPORT_BY_NAME *)(b + ot->u1.AddressOfData))->Name, fn)) continue;
            DWORD old; if ((void *)ft->u1.Function == nw || !VirtualProtect(&ft->u1.Function, sizeof(void *), PAGE_READWRITE, &old)) return;
            *keep = (void *)ft->u1.Function; ft->u1.Function = (ULONG_PTR)nw; VirtualProtect(&ft->u1.Function, sizeof(void *), old, &old); return;
        }
    }
}
static void Render(HMODULE m) {
    if (prof24) Cambia(m, "GDI32.dll", "DescribePixelFormat", (void *)h_Desc, (void **)&r_Desc);
    if (aniso > 0) Cambia(m, "OPENGL32.dll", "glTexParameteri", (void *)h_TP, (void **)&r_TP);
}
// Aviso de carga de módulos: el gancho entra antes de que RenderOpenGL.dll ejecute nada (el sondeo cada 500 ms podría llegar tarde)
struct Cad { USHORT n, max; WCHAR *s; }; struct Aviso { ULONG f; const Cad *ruta, *nombre; void *base; ULONG tam; };
static void CALLBACK AlCargar(ULONG motivo, const Aviso *a, void *) {
    if (motivo == 1 && a && a->nombre && a->nombre->n == 32 && !_wcsnicmp(a->nombre->s, L"RenderOpenGL.dll", 16)) Render((HMODULE)a->base);
}
static void Iniciar(const char *ini, void (*log)(const char *, ...)) {   // desde DllMain, antes de fuente::Iniciar
    traza = log; prof24 = GetPrivateProfileIntA("PAD", "Prof24", 1, ini); aniso = GetPrivateProfileIntA("PAD", "Aniso", 8, ini); if (aniso > 16) aniso = 16;
    if (!prof24 && aniso <= 0) return;
    if (HMODULE m = GetModuleHandleA("RenderOpenGL.dll")) { Render(m); return; }
    typedef LONG (NTAPI *Reg)(ULONG, void *, void *, void **); static void *c = 0;
    Reg r = (Reg)GetProcAddress(GetModuleHandleA("ntdll.dll"), "LdrRegisterDllNotification"); if (r) r(0, (void *)AlCargar, 0, &c);
}
}
