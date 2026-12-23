// mp2-mando.asi — sin confirmar en el juego. Max Payne 2 (Steam, 12150). Va en scripts/ (lo carga el winmm.dll del Widescreen Fix).
//  1) Muerte: mientras corre la cámara «player_death_01», A carga la última partida guardada. No finge F9: llama a la función del
//     propio motor X_CameraImplementation::userAbortCameraPathIfAbortable; esa cámara es Abortable=TRUE y su [Exit] manda
//     X_Modeswitch->S_LoadLastSavedGame(). Fuera de esa cámara, A no hace nada aquí.
//  2) FondoAncho (apagado; lo hace mejor la receta mp2-menu-169): los fondos del menú que son solo dibujo se amplían para llenar 16:9 (el juego los pone a 640x480 en el centro).
//  3) ApuntarLT (apagado): con LT mantenido cierra el campo de visión con el mensaje GM_ChangeFOV del juego.
// Solo toca memoria de DLL sin cifrar (X_GameObjectsMFC, X_BasicModesMFC), nunca maxpayne2.exe, y solo si los bytes son los esperados.
// Compilar (contenedor fedora):
//   i686-w64-mingw32-g++ -shared -O2 -Wall -static -static-libgcc -static-libstdc++ -o mp2-mando.asi mp2_mando.cpp -luser32 -lkernel32
#include <windows.h>
#include <stdio.h>
#include <string.h>

struct XPad { WORD b; BYTE lt, rt; SHORT lx, ly, rx, ry; };
struct XState { DWORD pk; XPad g; };
typedef DWORD (WINAPI *GetStateFn)(DWORD, XState *);

static char g_dir[MAX_PATH], g_ini[MAX_PATH], g_fondos[512], g_fovOn[32];
static GetStateFn g_get;
static bool g_muerte, g_fondo, g_apuntar;
static DWORD g_espera;
static float g_ex, g_ey;

static void Log(const char *f, const char *s = "", int n = 0) {
    char p[MAX_PATH + 32]; snprintf(p, sizeof p, "%smp2-mando.log", g_dir);
    FILE *h = fopen(p, "a"); if (!h) return;
    fprintf(h, f, s, n); fputc('\n', h); fclose(h);
}
static bool Ini(const char *k, int d) { return GetPrivateProfileIntA("mp2-mando", k, d, g_ini) != 0; }
static float IniF(const char *k, const char *d) { char b[32]; GetPrivateProfileStringA("mp2-mando", k, d, b, sizeof b, g_ini); return (float)atof(b); }

// std::string del juego (VC7.1 + asignador): datos en +4 (o puntero si capacidad >= 16), capacidad en +0x18
static const char *Str(const void *s) {
    const BYTE *p = (const BYTE *)s;
    return *(const DWORD *)(p + 0x18) >= 16 ? *(const char *const *)(p + 4) : (const char *)(p + 4);
}

// ---- mando ----
static bool g_a, g_aPrev, g_lt;
static void LeerMando() {                              // vale cualquier mando: la Ally y el QAM pueden ocupar ranuras distintas
    static DWORD sonda = 0; static bool hay[4];
    g_aPrev = g_a; g_a = false; g_lt = false;
    if (!g_get) return;
    bool todos = GetTickCount() - sonda >= 1000;       // las ranuras vacías, una vez por segundo
    if (todos) sonda = GetTickCount();
    for (int i = 0; i < 4; i++) {
        XState s;
        if (!hay[i] && !todos) continue;
        hay[i] = g_get(i, &s) == 0;
        if (hay[i]) { g_a |= (s.g.b & 0x1000) != 0; g_lt |= s.g.lt > 60; }
    }
}

// ---- cámara (hilo del juego, una vez por fotograma) ----
typedef void (__thiscall *UpdateFn)(void *, const void *, const void *);
typedef void (__thiscall *AbortFn)(void *);
typedef const void *(__thiscall *NameFn)(const void *);
typedef bool (__fastcall *RunFn)();
typedef void *(__fastcall *ParseFn)(const char *);
typedef void (__fastcall *SendFn)(void *, void *, const void *, const void *);
typedef void (__fastcall *FreeFn)(void *);
typedef void *(__thiscall *IdFn)(void *);
static UpdateFn o_update; static AbortFn p_abort; static NameFn p_name; static RunFn p_run;
static ParseFn p_parse; static SendFn p_send; static FreeFn p_free; static IdFn p_id;

static void Mensaje(const char *m) {
    DWORD id[16] = {}; p_id(id);
    void *x = p_parse(m); if (!x) return;
    p_send(x, id, 0, 0); p_free(x);
}

static void __fastcall H_update(void *self, void *, const void *obj, const void *t) {
    LeerMando();
    BYTE *c = (BYTE *)self;
    const BYTE *cont = *(const BYTE **)(c + 0x10);
    bool muerto = false;
    if (*(DWORD *)(c + 0x61) && cont && *(void **)(cont + 0x15))
        muerto = _stricmp(Str(p_name(*(void **)(cont + 0x15))), "player_death_01") == 0;
    if (g_muerte) {
        static DWORD desde = 0; static bool hecho = false;
        if (!muerto) { desde = 0; hecho = false; }
        else {
            if (!desde) { desde = GetTickCount() | 1; Log("muerte: esperando A"); }
            if (!hecho && GetTickCount() - desde >= g_espera && g_a && !g_aPrev) {
                hecho = true; Log("muerte: A, se carga la ultima partida");
                p_abort(self);
            }
        }
    }
    if (g_apuntar) {
        static bool on = false;
        bool quiere = g_lt && !muerto && !p_run();     // nunca en cinemáticas
        if (quiere != on) {
            on = quiere; char m[96];
            snprintf(m, sizeof m, "MaxPayne_GameMode->GM_ChangeFOV(%s,0.15);", on ? g_fovOn : "1.0");
            if (!muerto && !p_run()) Mensaje(m);
        }
    }
    o_update(self, obj, t);
}

// ---- fondo del menú ----
extern "C" void __cdecl Fondo(BYTE *pag) {
    float w = 640.f, h = 480.f;
    char nom[260]; lstrcpynA(nom, Str(pag + 0x1c7), sizeof nom); CharLowerA(nom);
    char lista[512]; lstrcpynA(lista, g_fondos, sizeof lista); CharLowerA(lista);
    bool si = false;
    for (char *p = strtok(lista, ", "); p; p = strtok(0, ", ")) if (strstr(nom, p)) si = true;
    if (si) {
        w *= g_ex; h *= g_ey;
        *(float *)(pag + 5 + 0x1a0) = 320.f - w / 2;   // P_Sprite::setScreenPosition
        *(float *)(pag + 5 + 0x1a4) = 240.f - h / 2;
    }
    *(float *)(pag + 0x161) = w; *(float *)(pag + 0x165) = h;
}
asm(".text\n.globl _FondoPuente\n_FondoPuente:\n pushal\n pushl %esi\n call _Fondo\n addl $4,%esp\n popal\n ret\n");
extern "C" void FondoPuente();

static bool Escribir(BYTE *d, const BYTE *b, int n) {
    DWORD v; if (!VirtualProtect(d, n, PAGE_EXECUTE_READWRITE, &v)) return false;
    memcpy(d, b, n); VirtualProtect(d, n, v, &v); FlushInstructionCache(GetCurrentProcess(), d, n); return true;
}
static void Rel(BYTE *b, BYTE op, const BYTE *en, const void *a) { b[0] = op; *(int *)(b + 1) = (int)((const BYTE *)a - (en + 5)); }

static bool PonerCamara() {
    HMODULE go = GetModuleHandleA("X_GameObjectsMFC.dll"), db = GetModuleHandleA("X_SharedDBMFC.dll"), ms = GetModuleHandleA("X_MessageMFC.dll");
    if (!go || !db || !ms) return false;
    BYTE *u = (BYTE *)GetProcAddress(go, "?update@X_CameraImplementation@@UAEXPBVX_CameraTarget@@ABVX_TimeUpdate@@@Z");
    p_abort = (AbortFn)GetProcAddress(go, "?userAbortCameraPathIfAbortable@X_CameraImplementation@@UAEXXZ");
    p_run = (RunFn)GetProcAddress(go, "?getCameraPathRunning@X_Crosshair@@SI_NXZ");
    p_name = (NameFn)GetProcAddress(db, "?getName@X_SharedDBCameraPath@@QBEABV?$basic_string@DU?$char_traits@D@std@@V?$R_Allocator@D@@@std@@XZ");
    p_parse = (ParseFn)GetProcAddress(ms, "?parseMessage@X_Message@@SIPAV1@PBD@Z");
    p_send = (SendFn)GetProcAddress(ms, "?send@X_MessageQueue@@SIXAAVX_Message@@ABVX_ObjectID@@PBVX_MessageLocalReceivers@@2@Z");
    p_free = (FreeFn)GetProcAddress(ms, "?freeParsedMessage@X_Message@@SIXPAV1@@Z");
    p_id = (IdFn)GetProcAddress(ms, "??0X_ObjectID@@QAE@XZ");
    if (!p_run || !p_parse || !p_send || !p_free || !p_id) g_apuntar = false;
    static const BYTE esp[] = { 0x64, 0xA1, 0, 0, 0, 0, 0x6A, 0xFF, 0x68 };
    if (!u || !p_abort || !p_name || memcmp(u, esp, sizeof esp)) { Log("camara: bytes o funciones distintas, no se toca"); return true; }
    BYTE *t = (BYTE *)VirtualAlloc(0, 64, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE);
    if (!t) return true;
    memcpy(t, u, 6); Rel(t + 6, 0xE9, t + 6, u + 6); o_update = (UpdateFn)t;
    BYTE j[6]; Rel(j, 0xE9, u, (void *)H_update); j[5] = 0x90;
    Log(Escribir(u, j, 6) ? "camara: puesto" : "camara: no se pudo escribir");
    return true;
}
static bool PonerFondo() {
    HMODULE bm = GetModuleHandleA("X_BasicModesMFC.dll"); if (!bm) return false;
    // mov [esi+161h],640.0f ; mov [esi+165h],480.0f ; mov ecx,[esi+1] ; mov eax,[edi]
    static const BYTE esp[] = { 0xC7,0x86,0x61,1,0,0,0,0,0x20,0x44, 0xC7,0x86,0x65,1,0,0,0,0,0xF0,0x43, 0x8B,0x4E,1, 0x8B,7 };
    BYTE *p = (BYTE *)bm + 0x11BF;
    if (memcmp(p, esp, sizeof esp)) { Log("fondo: bytes distintos, no se toca"); return true; }
    BYTE b[20]; memset(b, 0x90, sizeof b); Rel(b, 0xE8, p, (void *)FondoPuente);
    Log(Escribir(p, b, sizeof b) ? "fondo: puesto" : "fondo: no se pudo escribir");
    return true;
}
static bool Poner() {
    static bool c = false, f = false;
    if (!c) c = !(g_muerte || g_apuntar) || PonerCamara();
    if (!f) f = !g_fondo || PonerFondo();
    return c && f;
}
static DWORD WINAPI Hilo(void *) {
    for (int i = 0; i < 6000; i++) { if (Poner()) return 0; Sleep(10); }
    Log("no aparecieron las DLL del juego"); return 0;
}
static DWORD WINAPI CargarXInput(void *) {
    const char *n[] = { "xinput1_4.dll", "xinput1_3.dll", "xinput9_1_0.dll" };
    for (int i = 0; i < 3 && !g_get; i++) if (HMODULE m = LoadLibraryA(n[i])) g_get = (GetStateFn)GetProcAddress(m, "XInputGetState");
    if (!g_get) Log("sin XInput");
    return 0;
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD r, LPVOID) {
    if (r != DLL_PROCESS_ATTACH) return TRUE;
    DisableThreadLibraryCalls(h);
    GetModuleFileNameA(h, g_dir, MAX_PATH); if (char *p = strrchr(g_dir, '\\')) p[1] = 0;
    snprintf(g_ini, sizeof g_ini, "%smp2-mando.ini", g_dir);
    if (!Ini("Enabled", 1)) return TRUE;
    g_muerte = Ini("MuerteA", 1); g_fondo = Ini("FondoAncho", 0); g_apuntar = Ini("ApuntarLT", 0);
    g_espera = GetPrivateProfileIntA("mp2-mando", "EsperaMs", 1500, g_ini);
    GetPrivateProfileStringA("mp2-mando", "Fondos", "mainmenu,generic,loadsave,quit", g_fondos, sizeof g_fondos, g_ini);
    GetPrivateProfileStringA("mp2-mando", "ApuntarFOV", "0.75", g_fovOn, sizeof g_fovOn, g_ini);
    int sw = GetSystemMetrics(SM_CXSCREEN), sh = GetSystemMetrics(SM_CYSCREEN);
    float k = sh > 0 ? sw * 3.f / (sh * 4.f) : 1.f; if (k < 1.f) k = 1.f;
    g_ex = IniF("EscalaX", "0"); if (g_ex <= 0) g_ex = k;
    g_ey = IniF("EscalaY", "0"); if (g_ey <= 0) g_ey = k * 0.96f;
    if (g_ey < 1.f) g_ey = 1.f;
    Log("mp2-mando: arranque");
    CloseHandle(CreateThread(0, 0, CargarXInput, 0, 0, 0));
    if (!Poner()) CloseHandle(CreateThread(0, 0, Hilo, 0, 0, 0));
    return TRUE;
}
