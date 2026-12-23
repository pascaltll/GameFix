// mp1-mando.asi — sin confirmar en el juego. Max Payne 1 (Steam, 12140). Va en scripts/ (lo carga el dinput.dll del Widescreen Fix).
//  1) CualquierMando: el Widescreen Fix gira la cámara solo con el primer mando (ranura XInput 0). Aquí la ranura 0 pasa a ser «el mando
//     que se está usando», esté en la ranura que esté, y las otras tres se dan por vacías. Vale para la cámara y para las teclas de Xidi.
//  2) VelocidadCamara: el Widescreen Fix gira siempre a la misma velocidad. Aquí se multiplica por la del menú «Mando» del juego
//     («Joystick Sensitivity» de settings.ini, que el juego guarda pero no usa): 0 = x0,33; 5000 = x1 (como sin plugin); 10000 = x3.
// No toca maxpayne.exe (va cifrado) ni ningún archivo: solo memoria de xinput1_4.dll y de MaxPayne.WidescreenFix.asi, y solo si los bytes
// son los esperados. Anota en scripts/mp1-mando.log.
// Compilar (contenedor fedora):
//   i686-w64-mingw32-g++ -shared -O2 -Wall -static -static-libgcc -static-libstdc++ -o mp1-mando.asi mp1_mando.cpp -luser32 -lkernel32 -lshell32
#include <windows.h>
#include <shlobj.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct XPad { WORD b; BYTE lt, rt; SHORT lx, ly, rx, ry; };
struct XState { DWORD pk; XPad g; };
struct XVib { WORD l, r; };
typedef DWORD (WINAPI *GetFn)(DWORD, XState *);
typedef DWORD (WINAPI *SetFn)(DWORD, XVib *);

static char g_dir[MAX_PATH], g_ini[MAX_PATH], g_ajustes[MAX_PATH];
static CRITICAL_SECTION g_cs;
static GetFn o_get; static SetFn o_set;

static void Log(const char *f, int a = 0, int b = 0) {
    char p[MAX_PATH + 32]; snprintf(p, sizeof p, "%smp1-mando.log", g_dir);
    FILE *h = fopen(p, "a"); if (!h) return;
    fprintf(h, f, a, b); fputc('\n', h); fclose(h);
}
static int Ini(const char *k, int d) { return GetPrivateProfileIntA("mp1-mando", k, d, g_ini); }

// ---- el mando en uso ----
static int g_activo = -1;
static bool EnUso(const XPad &g) {
    return g.b || g.lt > 40 || g.rt > 40 || abs(g.lx) > 10000 || abs(g.ly) > 10000 || abs(g.rx) > 10000 || abs(g.ry) > 10000;
}
static DWORD WINAPI H_get(DWORD i, XState *s) {
    if (i || !s) return i < 4 && s ? ERROR_DEVICE_NOT_CONNECTED : o_get(i, s);
    static DWORD uso, sonda, vacias; static bool hay[4];
    EnterCriticalSection(&g_cs);
    DWORD t = GetTickCount(), r = ERROR_DEVICE_NOT_CONNECTED;
    if (g_activo >= 0) {
        r = o_get(g_activo, s);
        if (r) { hay[g_activo] = false; g_activo = -1; sonda = t - 1000; vacias = t - 2000; }  // se ha ido: se busca otro ya
        else if (EnUso(s->g)) uso = t;
    }
    // los demás, 20 veces por segundo (las ranuras vacías, una vez por segundo); solo se cambia si el actual lleva 0,3 s quieto
    if ((g_activo < 0 || t - uso > 300) && t - sonda >= 50) {
        sonda = t;
        bool todas = t - vacias >= 1000; if (todas) vacias = t;
        int nuevo = -1; XState m, sn;
        for (int k = 0; k < 4; k++) {
            if (k == g_activo || (!hay[k] && !todas)) continue;
            hay[k] = o_get(k, &m) == 0;
            if (hay[k] && (EnUso(m.g) || (g_activo < 0 && nuevo < 0))) { nuevo = k; sn = m; if (EnUso(m.g)) break; }
        }
        if (nuevo >= 0) {
            if (g_activo >= 0) { XVib v = {}; o_set(g_activo, &v); }   // que no se quede vibrando el anterior
            g_activo = nuevo; *s = sn; r = 0; uso = t; hay[nuevo] = true;
            Log("mando en uso: ranura %d", nuevo);
        }
    }
    if (!r) s->pk ^= (DWORD)g_activo << 29;                            // cada mando lleva su cuenta de paquetes
    LeaveCriticalSection(&g_cs);
    return r;
}
static DWORD WINAPI H_set(DWORD i, XVib *v) {
    if (i) return i < 4 ? ERROR_DEVICE_NOT_CONNECTED : o_set(i, v);
    int a = g_activo;
    return o_set(a < 0 ? 0 : a, v);
}

// Entrada «hotpatch» de Windows y Wine (5 bytes libres + mov edi,edi): el cambio visible es de 2 bytes de una vez, así que da igual que
// otro hilo esté llamando. La original sigue en f+2.
static bool Entrada(BYTE *f) {
    if (!f || f[0] != 0x8B || f[1] != 0xFF) return false;
    for (int i = 1; i <= 5; i++) if (f[-i] != 0xCC && f[-i] != 0x90) return false;
    return true;
}
static bool Desviar(BYTE *f, void *a) {
    DWORD v; if (!VirtualProtect(f - 5, 7, PAGE_EXECUTE_READWRITE, &v)) return false;
    f[-5] = 0xE9; *(int *)(f - 4) = (int)((BYTE *)a - f);
    FlushInstructionCache(GetCurrentProcess(), f - 5, 5);
    *(volatile WORD *)f = 0xF9EB;                                      // jmp f-5
    VirtualProtect(f - 5, 7, v, &v); FlushInstructionCache(GetCurrentProcess(), f - 5, 7);
    return true;
}
static void PonerMandos() {
    HMODULE x = LoadLibraryA("xinput1_4.dll");                         // la que eligen Xidi y el Widescreen Fix
    BYTE *g = x ? (BYTE *)GetProcAddress(x, "XInputGetState") : 0, *s = x ? (BYTE *)GetProcAddress(x, "XInputSetState") : 0;
    if (!Entrada(g) || !Entrada(s)) { Log("mandos: xinput1_4.dll distinta, no se toca"); return; }
    o_get = (GetFn)(g + 2); o_set = (SetFn)(s + 2);
    Log(Desviar(s, (void *)H_set) && Desviar(g, (void *)H_get) ? "mandos: puesto" : "mandos: no se pudo escribir");
}

// ---- velocidad de la cámara ----
static volatile float g_div = 0.85f;                                   // el Widescreen Fix hace (eje - 0,15) / 0,85
static void Velocidad(float x) { g_div = 0.85f / x; }
static bool PonerVelocidad() {
    HMODULE w = GetModuleHandleA("MaxPayne.WidescreenFix.asi"); if (!w) return false;
    BYTE *p = (BYTE *)w + 0x29825;
    IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)((BYTE *)w + ((IMAGE_DOS_HEADER *)w)->e_lfanew);
    // addss xmm1,xmm2 ; divss xmm1,[0,85] ; movss [ebp+8],xmm1
    static const BYTE esp[] = { 0xF3,0x0F,0x58,0xCA, 0xF3,0x0F,0x5E,0x0D }, fin[] = { 0xF3,0x0F,0x11,0x4D,0x08 };
    float *k = (float *)((BYTE *)w + 0xC7D80);
    if (nt->OptionalHeader.SizeOfImage < 0x130000 || memcmp(p, esp, sizeof esp) || memcmp(p + 12, fin, sizeof fin) || *(float **)(p + 8) != k || *k != 0.85f) {
        Log("velocidad: otra version del Widescreen Fix, no se toca"); return true;
    }
    DWORD v; if (!VirtualProtect(p + 8, 4, PAGE_EXECUTE_READWRITE, &v)) { Log("velocidad: no se pudo escribir"); return true; }
    *(volatile float *volatile *)(p + 8) = &g_div;
    VirtualProtect(p + 8, 4, v, &v); FlushInstructionCache(GetCurrentProcess(), p + 8, 4);
    Log("velocidad: puesto");
    return true;
}
static void Ajustes() {                                                // el mismo settings.ini que usa el Widescreen Fix
    char w[MAX_PATH + 40]; snprintf(w, sizeof w, "%sMaxPayne.WidescreenFix.ini", g_dir);
    if (GetPrivateProfileIntA("MISC", "UseGameFolderForSavegames", 0, w)) {
        char e[MAX_PATH]; GetModuleFileNameA(0, e, MAX_PATH); if (char *p = strrchr(e, '\\')) p[1] = 0;
        snprintf(g_ajustes, sizeof g_ajustes, "%.200ssavegames\\settings.ini", e);
    } else {
        char d[MAX_PATH] = ""; SHGetSpecialFolderPathA(0, d, CSIDL_PERSONAL, FALSE);
        snprintf(g_ajustes, sizeof g_ajustes, "%.200s\\Max Payne Savegames\\settings.ini", d);
    }
}

static DWORD WINAPI Hilo(void *) {
    if (Ini("CualquierMando", 1)) PonerMandos();
    int fija = Ini("VelocidadCamara", 0);
    if (fija < 0) return 0;
    for (int i = 0; !PonerVelocidad(); i++) { if (i > 600) { Log("velocidad: no aparece el Widescreen Fix"); return 0; } Sleep(100); }
    if (fija) { Velocidad(fija / 100.f); Log("velocidad: %d %% (fija)", fija); return 0; }
    Ajustes();
    FILETIME antes = {}; int puesto = -1;
    for (;; Sleep(1000)) {                                             // el juego guarda settings.ini cuando quiere: se mira la fecha
        WIN32_FILE_ATTRIBUTE_DATA a;
        if (!GetFileAttributesExA(g_ajustes, GetFileExInfoStandard, &a) || !CompareFileTime(&a.ftLastWriteTime, &antes)) continue;
        antes = a.ftLastWriteTime;
        int s = GetPrivateProfileIntA("Input Settings", "Joystick Sensitivity", 5000, g_ajustes);
        if (s < 0) s = 0;
        if (s > 10000) s = 10000;
        if (s == puesto) continue;
        puesto = s;
        float x = powf(3.f, (s - 5000) / 5000.f);
        Velocidad(x); Log("velocidad: menu %d -> %d %%", s, (int)(x * 100 + .5f));
    }
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD r, LPVOID) {
    if (r != DLL_PROCESS_ATTACH) return TRUE;
    DisableThreadLibraryCalls(h);
    GetModuleFileNameA(h, g_dir, MAX_PATH); if (char *p = strrchr(g_dir, '\\')) p[1] = 0;
    snprintf(g_ini, sizeof g_ini, "%.240smp1-mando.ini", g_dir);
    if (!Ini("Enabled", 1)) return TRUE;
    HMODULE yo; GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_PIN | GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, (LPCSTR)h, &yo);
    InitializeCriticalSection(&g_cs);
    Log("mp1-mando: arranque");
    CloseHandle(CreateThread(0, 0, Hilo, 0, 0, 0));
    return TRUE;
}
