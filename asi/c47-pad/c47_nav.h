// c47_nav.h — navegación de los menús de Hitman: Codename 47 con cruceta/flechas (se incluye desde c47_pad.cpp).
// No adivina la pantalla: lee el árbol de la interfaz del juego (objeto ZWINDOWS «rWindows» de HitmanDlc.dlc), enumera los
// controles visibles (botones, casillas, deslizadores), y para resaltar uno mueve el puntero del propio juego (dos double en
// ZWINDOWS+0xD6/+0xDE, píxeles de pantalla) y comprueba en el fotograma siguiente que el juego lo da por señalado (+0x51C).
// Así el color de resalte lo pone el juego y la pulsación es un clic normal. Todo se hace en el hilo del juego (gancho de SwapBuffers).
// Si la DLL no es la conocida (vtable distinta) no hace nada y el plugin sigue con el mapa de teclas antiguo.
// Direcciones: HitmanDlc.dlc de Steam (base preferida 0x0FCC0000). Análisis: informes/agente-8-navegacion.md
#pragma once
#include <stdlib.h>
#include <stdarg.h>

enum { RVA_VT_WINDOWS = 0x1F86E8, RVA_VT_LISTBOX = 0x1FA5AC };
enum { K_BUTTON = 0x100033, K_SLIDER = 0x100034, K_PANEL = 0x100037, K_SCROLLAREA = 0x10003B, K_LISTBOX = 0x10003C, K_SCROLLBAR = 0x100040, K_EDIT = 0x100042 };

static int g_nav = 1; static float g_navSpeed = 520.f;      // ini: Nav, NavSpeed (píxeles lógicos/s del puntero con el stick a fondo)
static volatile LONG g_navTick = 0;                          // último fotograma con interfaz manejable
static volatile LONG g_navSX = 0, g_navSY = 0;               // stick (milésimas), lo escribe el hilo del mando
static volatile LONG g_navHeld = 0;                          // cruceta arriba (1) / abajo (2) mantenida
static volatile LONG g_navDump = 0;                          // orden navinfo
static volatile LONG g_navMapa = 0;                          // último fotograma con el mapa del portátil en pantalla
static volatile LONG g_navCap = 0;                           // «Controller»: el juego espera la tecla que se va a asignar
static volatile LONG g_padM = 0, g_padEsc = 0;               // última vez que el MANDO tenía pulsada M / Esc en modo partida (abren mapa y pausa)
static char g_navQ[32]; static volatile LONG g_navW = 0, g_navR = 0;
static void NavPush(char c) { LONG w = g_navW; if (w - g_navR >= 32) return; g_navQ[w & 31] = c; InterlockedIncrement(&g_navW); }
static bool NavReciente(LONG t, LONG ms) { return t && (LONG)(GetTickCount() - (DWORD)t) < ms; }
static bool NavActive() { return g_nav && g_navTick && (LONG)(GetTickCount() - (DWORD)g_navTick) < 300; }

// ---- pulsaciones sintéticas: el hilo del juego fija hasta cuándo; un hilo aparte las mantiene y suelta ----
enum { NK_LMB, NK_ENTER, NK_ESC, NK_M, NK_UP, NK_DOWN, NK_N };
static volatile LONG g_nkUntil[NK_N]; static volatile LONG g_nkFollow = 0;   // g_nkFollow: además, seguir mientras se mantenga la cruceta
static void NavTap(int k, int ms) { InterlockedExchange(&g_nkUntil[k], (LONG)(GetTickCount() + ms) | 1); }
static void NavKeysStep() {
    static bool on[NK_N]; static const WORD sc[NK_N] = {0, 0x1C, 0x01, 0x32, 0x48, 0x50};
    DWORD now = GetTickCount(); LONG held = g_navHeld; if (!(held & 3)) g_nkFollow = 0;
    for (int k = 0; k < NK_N; ++k) {
        LONG u = g_nkUntil[k]; bool want = u && (LONG)((DWORD)u - now) > 0;
        if (k == NK_UP && g_nkFollow && (held & 1)) want = true;
        if (k == NK_DOWN && g_nkFollow && (held & 2)) want = true;
        if (want == on[k]) continue;
        on[k] = want;
        if (k == NK_LMB) Mouse(want ? MOUSEEVENTF_LEFTDOWN : MOUSEEVENTF_LEFTUP); else Key(sc[k], want, k >= NK_UP);
    }
}
// Cruceta en diagonal: manda la primera dirección y la segunda se ignora hasta soltar las dos. Con ▲ apretada, un roce de ◀ saltaba de la lista a Ok/Cancel.
static WORD NavDiagonal(WORD d, WORD &manda) {
    if (!d) { manda = 0; return 0; }
    if (d & manda) return d & manda;
    WORD v = d & 3, h = d & 12; manda = v ? v : h; if (manda == 3 || manda == 12) manda = 0;
    return manda;
}
static void NavSuelta() { g_nkFollow = 0; for (int k = 0; k < NK_N; ++k) InterlockedExchange(&g_nkUntil[k], 0); }   // al cerrarse la interfaz: nada nuestro queda pulsado en la partida
static DWORD WINAPI NavKeys(LPVOID) { for (;;) { NavKeysStep(); Sleep(10); } }

// ---- acceso a los objetos del juego (campos sin alinear: siempre memcpy) ----
template <class T> static inline T Rd(const void *p, int off) { T v; memcpy(&v, (const char *)p + off, sizeof v); return v; }
template <class T> static inline void Wr(void *p, int off, T v) { memcpy((char *)p + off, &v, sizeof v); }
static char *g_dlc = 0; static DWORD g_dlcSize = 0; static void *g_sysObj = 0, *g_memObj = 0;
#ifndef NAV_TEST
static bool NavBases() {
    static void **ps = 0, **pm = 0;
    if (!ps) {
        HMODULE gb = GetModuleHandleA("Globals.dll"); if (!gb) return false;
        pm = (void **)GetProcAddress(gb, "?g_pSysMem@@3PAVZSysMem@@A");
        ps = (void **)GetProcAddress(gb, "?g_pSysInterface@@3PAVZSysInterface@@A");
        if (!ps || !pm) { ps = 0; return false; }
    }
    char *d = (char *)GetModuleHandleA("HitmanDlc.dlc"); if (!d) return false;   // se descarga y recarga entre escenas: mirar siempre
    if (d != g_dlc) { g_dlc = d; g_dlcSize = ((IMAGE_NT_HEADERS *)(d + ((IMAGE_DOS_HEADER *)d)->e_lfanew))->OptionalHeader.SizeOfImage; }
    g_sysObj = *ps; g_memObj = *pm; return g_sysObj && g_memObj;
}
#endif
static bool NavObj(void *o) {   // ¿parece un objeto de HitmanDlc? (vtable dentro de la DLL)
    if (!o || IsBadReadPtr(o, 0x54)) return false;
    char *vt = Rd<char *>(o, 0); return vt >= g_dlc && vt + 0x4D8 <= g_dlc + g_dlcSize;
}
static void *NavDeref(DWORD ref) {   // igual que FUN_0fd44720: índice de 18 bits + generación
    if (!ref || !g_memObj) return 0;
    DWORD i = ref & 0x3FFFF; DWORD *gen = Rd<DWORD *>(g_memObj, 9); void **tab = Rd<void **>(g_memObj, 0xD);
    if (!gen || !tab || IsBadReadPtr(gen + i, 4) || IsBadReadPtr(tab + i, 4) || gen[i] != ref >> 18) return 0;
    return tab[i];
}
#define VFN(o, off) (Rd<void *>(Rd<void *>((o), 0), (off)))
typedef void *(__thiscall *TGet)(void *); typedef int (__thiscall *TInt)(void *);
typedef void (__thiscall *TProp)(void *, const char *, DWORD *); typedef void (__thiscall *TVec)(void *, float *);
typedef int (__thiscall *TSet)(void *, int, int); typedef void (__thiscall *TOne)(void *, int);
typedef void (__thiscall *TPtr)(void *, void *); typedef DWORD (__thiscall *TNext)(void *, void *);
typedef void (__thiscall *TClic)(void *, void *, int); typedef void (__thiscall *TScr)(void *, float, int); typedef char (__thiscall *TIsA)(void *, int);

static void *NavWindows() {   // sys+0x59 (escenas) → vt+0x30 (raíz) → propiedad «rWindows», como hace el juego en cada estado
    if (!NavBases()) return 0;
    void *sc = Rd<void *>(g_sysObj, 0x59); if (!sc || IsBadReadPtr(sc, 4)) return 0;
    void *root = ((TGet)VFN(sc, 0x30))(sc); if (!root || IsBadReadPtr(root, 4)) return 0;
    DWORD ref = 0; ((TProp)VFN(root, 0x9C))(root, "rWindows", &ref);
    void *w = NavDeref(ref);
    if (!w || IsBadReadPtr(w, 0x541) || Rd<char *>(w, 0) != g_dlc + RVA_VT_WINDOWS) return 0;
    return w;
}
static DWORD NavRef(void *o) {   // referencia del objeto; si aún no la tiene se la pide al juego (g_pSysMem vt+0x28), como hace él mismo
    DWORD r = Rd<DWORD>(o, -4); if (r || !g_memObj) return r;
    ((TPtr)VFN(g_memObj, 0x28))(g_memObj, o); return Rd<DWORD>(o, -4);
}
static int NavKind(void *o) { void *ci = Rd<void *>(o, 0x40); if (!ci || IsBadReadPtr(ci, 4)) return 0; return ((TInt)VFN(ci, 0x14))(ci); }

// Tipo de control. Se pregunta como el propio juego (vt+0x324 «¿es un…?»), para que valgan también las clases derivadas (casillas).
static int NavTipo(void *o) {
    int k = NavKind(o); if (k == K_BUTTON || k == K_SLIDER || k == K_EDIT || k == K_PANEL || k == K_SCROLLAREA || k == K_LISTBOX || k == K_SCROLLBAR || !(k & 0x100000)) return k;
    if (((TIsA)VFN(o, 0x324))(o, K_BUTTON)) return K_BUTTON;
    if (((TIsA)VFN(o, 0x324))(o, K_SLIDER)) return K_SLIDER;
    return k;
}
static LONG g_navPag = 0; static bool g_grafNo = false;   // página con ayuda del mando: 1 pausa/Opciones, 2 «Controller»; Graphics desactivado por el juego (en misión)
struct NavCtl { void *p; DWORD ref; int kind, id; float rx, ry, x, y, hx, hy, des, desy; int org; bool dlg, list, area, txt; void *ar; char name[24]; };
static struct { char name[24]; int kind, id, b8, bc; const char *por; } g_desc[24]; static int g_descN = 0;   // controles vistos y no usados (registro)
static bool g_ctlUsado = false; static char g_est[2][32];                                    // estado actual y base de la pantalla (StateLocationBase / StateMain)
static NavCtl g_nc[128]; static int g_ncN = 0, g_nodes = 0; static bool g_sawList = false, g_sawArea = false, g_areaCtl = false; static void *g_focus = 0;
static float g_bx0 = 0, g_by0 = 0, g_bx1 = 0, g_by1 = 0;   // caja 640x480 centrada (píxeles sin ampliar)

// Los controles viven en el espacio de la cámara que los dibuja (interfaz: 640x480 lógico, origen arriba a la izquierda de SU viewport) y el
// puntero en píxeles de pantalla sin ampliar. SetPointer (0FD45560) pasa de uno a otro restando el viewport de cada cámara de la lista
// ZWINDOWS+0x52D (x,y,ancho,alto normalizados en +0x99/+0xA1/+0xA9/+0xB1, y desde abajo). Aquí se hace lo inverso: puntero = control + origen.
struct NavOrg { float x, y; }; static NavOrg g_org[8]; static int g_orgN = 0; static NavOrg g_orgOk = {0, 0}; static bool g_orgKnown = false;
static void *g_cam[8]; static int g_camN = 0;
static void NavAddOrg(float x, float y) {
    if (!(fabsf(x) < 4000.f && fabsf(y) < 4000.f)) return;
    for (int i = 0; i < g_orgN; ++i) if (fabsf(g_org[i].x - x) < 3 && fabsf(g_org[i].y - y) < 3) return;
    if (g_orgN < 8) { g_org[g_orgN].x = x; g_org[g_orgN].y = y; ++g_orgN; }
}
static void NavAddCam(void *c, float sw, float sh) {
    if (!NavObj(c) || IsBadReadPtr(c, 0x152)) return;
    for (int i = 0; i < g_camN; ++i) if (g_cam[i] == c) return;
    double x = Rd<double>(c, 0x99), y = Rd<double>(c, 0xA1), cw = Rd<double>(c, 0xA9), ch = Rd<double>(c, 0xB1);
    if (g_camN < 8) g_cam[g_camN++] = c;
    if (cw > 0.01 && cw < 1.01 && ch > 0.01 && ch < 1.01 && x > -0.01 && x < 1 && y > -0.01 && y < 1) NavAddOrg((float)(x * sw), (float)((1 - y - ch) * sh));
}
static void NavOrigins(void *w, float sw, float sh) {
    g_orgN = g_camN = 0; if (g_orgKnown) NavAddOrg(g_orgOk.x, g_orgOk.y);   // primero el que ya funcionó
    if (g_ancho) NavAddOrg(g_izq ? g_bx0 : sw / 2 - 320, g_by0);            // Ancho=1: la raíz ya no coincide con el viewport de la cámara (menú y Opciones, -106,67)
    NavAddCam(Rd<void *>(w, 0x529), sw, sh);                                // InterfaceCamera
    void *l = Rd<void *>(w, 0x52D);
    if (l && !IsBadReadPtr(l, 4)) {   // mismo recorrido que SetPointer: primero / siguiente con cursor propio
        DWORD cur[16] = {0}; ((TPtr)VFN(l, 0x3C))(l, cur);
        for (int i = 0; i < 8; ++i) { DWORD r = ((TNext)VFN(l, 0x44))(l, cur); if (!cur[0]) break; NavAddCam(NavDeref(r), sw, sh); }
    }
    NavAddOrg(g_bx0, g_by0); NavAddOrg(0, 0);                               // por si las cámaras no dicen nada útil
}
static bool NavInBox(float x, float y) { return x >= g_bx0 && x <= g_bx1 && y >= g_by0 && y <= g_by1; }
static int NavPickOrg(float rx, float ry) { for (int i = 0; i < g_orgN; ++i) if (NavInBox(rx + g_org[i].x, ry + g_org[i].y)) return i; return -1; }

static void NavDesc(void *o, int kind, const char *nm, const char *por) {
    if (!g_debug || g_descN >= 24) return;
    snprintf(g_desc[g_descN].name, 24, "%s", nm); g_desc[g_descN].kind = kind; g_desc[g_descN].id = Rd<int>(o, 0xB4); g_desc[g_descN].b8 = Rd<int>(o, 0xB8); g_desc[g_descN].bc = Rd<int>(o, 0xBC); g_desc[g_descN++].por = por;
}
static void NavWalk(void *o, int depth, bool dlg, bool list, void *area) {
    for (; o; o = Rd<void *>(o, 0x48)) {   // hermanos
        if (++g_nodes > 8000 || depth > 24 || IsBadReadPtr(o, 0x54)) return;
        if (!NavObj(o)) continue;   // clase de otra DLL: no es interfaz, pero sus hermanos pueden serlo
        if (Rd<DWORD>(o, 0x3C) & 0x400) continue;   // oculto (y con él todo lo que cuelga)
        int kind = NavTipo(o); if (!(kind & 0x100000)) { if (dlg) continue; return; }   // los grupos van primero en la lista de hijos; lo demás son mallas y textos
        const char *nm = Rd<const char *>(o, 0x34); if (!nm || IsBadReadPtr(nm, 1)) nm = "";
        if (kind == K_BUTTON || kind == K_SLIDER || kind == K_EDIT) {
            // +0xB8: bit 0 = Visible, bit 1 = Disabled (los de la escena; los creados por código lo tienen a 0 y también se ven). Lo oculto es 0x400, ya mirado.
            if ((Rd<DWORD>(o, 0xB8) & 2) || Rd<int>(o, 0xBC) == 0x10) { if (kind == K_BUTTON && Rd<int>(o, 0xB4) == 2) g_grafNo = true; NavDesc(o, kind, nm, "desactivado"); continue; }
            if (g_ncN >= 128) continue;
            NavCtl &c = g_nc[g_ncN]; memset(&c, 0, sizeof c);
            float v[3] = {Rd<float>(o, 0x14), Rd<float>(o, 0x18), Rd<float>(o, 0x1C)};
            c.hx = fabsf(Rd<float>(o, 0x20)); c.hy = fabsf(Rd<float>(o, 0x24));
            if (!(c.hx > 1.f && c.hx < 700.f && c.hy > 1.f && c.hy < 500.f && fabsf(v[0]) < 2000.f && fabsf(v[1]) < 2000.f)) { c.hx = 30; c.hy = 8; v[0] = 30; v[1] = 8; v[2] = 0; }
            // Imágenes y deslizadores guardan centro (0,0): el dibujo sale de su posición hacia la derecha y abajo. Letras: el centro no cuenta la alineación,
            // que va aparte en el texto (+0xB3: 1 izquierda, 2 derecha; desplazamiento X en +0xC3, 0FD1D230): «Ok» de la pausa se dibuja a la IZQUIERDA de su caja.
            { void *h = Rd<void *>(o, 0x70); c.txt = kind == K_BUTTON && NavObj(h) && (NavKind(h) & 0xFFFF) == 0x2D;   // rótulo de letras (y no imagen)
              if (c.txt) { if (!IsBadReadPtr(h, 0xD3) && (Rd<int>(h, 0xB3) & 2)) { float d = (float)Rd<double>(h, 0xC3); if (d < 0 && d > -700.f) { c.des = d; v[0] += d; } }
                // En vertical igual (+0xCB): Yes/No llevan 0x20 = letras apoyadas en el borde de arriba de su caja, o sea una altura entera (15) por encima.
                if (!IsBadReadPtr(h, 0xD3) && (Rd<int>(h, 0xB3) & 0x20)) { float d = (float)Rd<double>(h, 0xCB); if (d < 0 && d > -100.f) { c.desy = d; v[1] += d; } } }
              else if (fabsf(v[0]) < .5f && fabsf(v[1]) < .5f) { v[0] += c.hx; v[1] += c.hy; c.des = c.hx; } }
            ((TVec)VFN(o, 0x198))(o, v);   // centro local → coordenadas de la interfaz
            c.rx = v[0]; c.ry = v[1]; c.org = NavPickOrg(c.rx, c.ry); if (c.org < 0) { if (!area && !dlg) { NavDesc(o, kind, nm, "fuera de la pantalla"); continue; } c.org = 0; }   // en una zona con desplazamiento puede estar por debajo: se trae al ir a él
            c.x = c.rx + g_org[c.org].x; c.y = c.ry + g_org[c.org].y;
            c.p = o; c.ref = NavRef(o); c.kind = kind; c.id = Rd<int>(o, 0xB4); c.dlg = dlg || c.id == 0x2715 || c.id == 0x2716; c.list = list; c.area = area != 0; c.ar = area;
            snprintf(c.name, sizeof c.name, "%s", nm); if (area) g_areaCtl = true;
            if (c.ref) ++g_ncN;
            continue;   // no se entra: el botón interior de un deslizador no es un destino
        }
        if (kind == K_SCROLLBAR || !strcmp(nm, "ClipRoot")) continue;
        bool l = list; void *a = area;
        if (kind == K_LISTBOX) { if (o == g_focus) g_sawList = true; l = true; }
        if (kind == K_SCROLLAREA) { g_sawArea = true; a = o; }
        NavWalk(Rd<void *>(o, 0x70), depth + 1, dlg || (kind == K_PANEL && !strcmp(nm, "Dialog")), l, a);
    }
}

// ---- estado de la navegación ----
static bool g_nPad = true;          // la última entrada fue de cruceta/botones (y no ratón o stick)
static bool g_nKey = false;         // lista con foco: A = Intro; si no, A = clic en lo señalado
static DWORD g_nSel = 0;            // control elegido
static DWORD g_noSel = 0;            // elemento que el clic no consigue elegir: no insistir
static struct { bool on, ok, click, solo; DWORD ref, h0, tOk; int cand, frames, tried; char dir; NavOrg org; DWORD orgMask; double x0, y0; DWORD forz; } g_go;
static int g_candOk[3] = {0, 0, 0}; // último punto que funcionó (rótulo suelto, rótulo en una zona, imagen): se prueba el primero
static DWORD g_bad[16]; static int g_badN = 0;
static double g_lastX = -1, g_lastY = -1; static void *g_lastW = 0;
static bool NavIsBad(DWORD r) { for (int i = 0; i < g_badN; ++i) if (g_bad[i] == r) return true; return false; }
static NavCtl *NavFind(DWORD r) { if (r) for (int i = 0; i < g_ncN; ++i) if (g_nc[i].ref == r) return &g_nc[i]; return 0; }
static bool NavDlg() { for (int i = 0; i < g_ncN; ++i) if (g_nc[i].dlg) return true; return false; }
static bool NavListMode() { return g_sawList && !NavDlg(); }
static bool NavOk(const NavCtl &c) { return !NavIsBad(c.ref) && (NavDlg() ? c.dlg : !(c.list && NavListMode())); }
static void NavSetPos(void *w, float x, float y) {
    if (x < g_bx0 + 2) x = g_bx0 + 2;
    if (x > g_bx1 - 2) x = g_bx1 - 2;
    if (y < g_by0 + 2) y = g_by0 + 2;
    if (y > g_by1 - 2) y = g_by1 - 2;
    Wr<double>(w, 0xD6, x); Wr<double>(w, 0xDE, y); g_lastX = x; g_lastY = y;
}
static bool NavHover(void *w, DWORD ref) {   // ¿el juego da por señalado este control (o el botón interior de un deslizador)?
    DWORD h = Rd<DWORD>(w, 0x51C); if (h == ref) return true;
    void *o = NavDeref(h); if (!NavObj(o)) return false;
    void *pa = Rd<void *>(o, 0x44); return NavObj(pa) && Rd<DWORD>(pa, -4) == ref;
}
static void NavLog(const char *f, ...) {   // a c47-pad-nav.log (la sonda se llena enseguida); tope propio
    static int n = 0; if (!g_debug || ++n > 8000) return;
    char fn[MAX_PATH]; snprintf(fn, sizeof fn, "%sc47-pad-nav.log", g_dir); FILE *h = fopen(fn, "a"); if (!h) return;
    fprintf(h, "%lu ", (unsigned long)GetTickCount()); va_list a; va_start(a, f); vfprintf(h, f, a); va_end(a); fputc('\n', h); fclose(h);
}
// Puntos que se prueban dentro del control. El juego señala por los polígonos dibujados (letras), no por la caja: en la prueba real el texto
// se ve unos 8 px por encima del centro de la caja, así que se empieza por el borde superior.
// El orden alterna alturas y lados: en «Controller» la fila de arriba no acierta nunca y así se cambia de fila al segundo intento.
static const float g_cand[][2] = {{-.5f, -.9f}, {0, -.45f}, {0, 0}, {-.5f, -.45f}, {.5f, -.45f}, {.5f, -.9f}, {0, -.9f}, {-.5f, 0}, {.5f, 0}, {-.75f, -.7f}, {.75f, -.7f}, {-.25f, .4f}, {.25f, .4f}, {-.5f, -1.4f}, {.5f, -1.4f}};
// Imágenes: el centro acierta casi siempre
static const float g_candI[2][2] = {{0, 0}, {0, -.3f}};
static int NavClase(const NavCtl *c) { return c->kind != K_BUTTON || !c->txt ? 2 : c->area ? 1 : 0; }
enum { NCAND = sizeof g_cand / sizeof g_cand[0], NWAIT = 4 };   // fotogramas por punto: el juego resuelve qué hay debajo al dibujar, 1-2 después de mover
static void NavTry(void *w, NavCtl *c) {   // coloca el puntero en el punto actual del intento
    g_go.x0 = Rd<double>(w, 0xD6); g_go.y0 = Rd<double>(w, 0xDE); g_go.h0 = Rd<DWORD>(w, 0x51C); g_go.frames = 0;
    const float *q = NavClase(c) == 2 && g_go.cand < 2 ? g_candI[g_go.cand] : g_cand[g_go.cand];
    NavSetPos(w, c->rx + g_go.org.x + q[0] * c->hx, c->ry + g_go.org.y + q[1] * c->hy);
}
static void NavTryLog(void *w, NavCtl *c, bool ok) {
    char cam[200] = ""; int n = 0;
    for (int i = 0; i < g_camN && n < 150; ++i) n += snprintf(cam + n, sizeof cam - n, " cam%d[%.3f,%.3f]=%08lx", i, Rd<double>(g_cam[i], 0xCA), Rd<double>(g_cam[i], 0xD2), (unsigned long)Rd<DWORD>(g_cam[i], 0x13E));
    NavLog("intento id=%d ref=%08lx origen=(%.0f,%.0f) punto=%d puntero (%.1f,%.1f)->(%.1f,%.1f) ahora (%.1f,%.1f) señalado %08lx->%08lx fotogramas=%d %s |%s", c->id, (unsigned long)c->ref, g_go.org.x, g_go.org.y, g_go.cand,
        g_go.x0, g_go.y0, g_lastX, g_lastY, Rd<double>(w, 0xD6), Rd<double>(w, 0xDE), (unsigned long)g_go.h0, (unsigned long)Rd<DWORD>(w, 0x51C), g_go.frames, ok ? "SEÑALADO" : "no", cam);
}
// Si los puntos no caen sobre ninguna letra (el «Ok» de la pausa: «O» hueca y todo a contrapié), se dice al juego qué hay debajo: SetPointer (0FD45560)
// lee cámara+0x13E, la pieza dibujada bajo el puntero, y de ahí sube al botón. Se escribe tras dibujar, cada fotograma, mientras dure ese foco.
// En las zonas con desplazamiento la cámara cambia de recorte mientras dibuja y a veces no es la primera la que da por bueno el punto: se escribe en todas.
static void NavIndica(DWORD r) { for (int i = 0; i < g_camN; ++i) Wr<DWORD>(g_cam[i], 0x13E, r); }
static void NavOlvida() { for (int i = 0; i < g_camN; ++i) if (g_go.forz && Rd<DWORD>(g_cam[i], 0x13E) == g_go.forz) Wr<DWORD>(g_cam[i], 0x13E, 0); g_go.forz = 0; }
static DWORD NavPieza(NavCtl *c) {
    void *o = Rd<void *>(c->p, 0x70); for (int i = 0; i < 32 && o && !IsBadReadPtr(o, 0x54) && NavObj(o); ++i, o = Rd<void *>(o, 0x48)) if (!(NavKind(o) & 0x100000) && !(Rd<DWORD>(o, 0x3C) & 0x400)) return NavRef(o);
    return 0;
}
static bool NavNextTry(void *w, NavCtl *c) {   // siguiente punto; agotados, siguiente origen. false = no queda nada
    if (g_go.tried == 1 && !g_go.forz && !g_go.orgMask && g_camN && (g_go.forz = NavPieza(c))) { g_go.frames = -4; NavLog("  sin letra debajo: se indica la pieza %08lx", (unsigned long)g_go.forz); NavIndica(g_go.forz); return true; }
    if (g_go.forz) { NavLog("  indicar la pieza no sirvió"); NavOlvida(); g_go.orgMask |= 1u << 31; if (c->dlg) return false; }
    if (++g_go.tried < NCAND) { g_go.cand = (g_go.cand + 1) % NCAND; NavTry(w, c); return true; }
    for (int i = 0; i < g_orgN; ++i) if (fabsf(g_org[i].x - g_go.org.x) < 3 && fabsf(g_org[i].y - g_go.org.y) < 3) g_go.orgMask |= 1u << i;
    for (int i = 0; i < g_orgN; ++i) if (!(g_go.orgMask & (1u << i)) && NavInBox(c->rx + g_org[i].x, c->ry + g_org[i].y)) {
        g_go.org = g_org[i]; g_go.tried = 0; g_go.cand = g_candOk[NavClase(c)]; NavTry(w, c); return true; }
    return false;
}
// Zona con desplazamiento: lo que se ve va de y0 a y1 (altura en +0xD1, desplazamiento actual en +0xE5; mover = vt+0x49C(píxeles, 1), que ya limita).
static bool NavRecorte(const NavCtl &c, float &y0, float &y1) {
    if (!c.ar) return false;
    float v[3] = {0, 0, 0}; ((TVec)VFN(c.ar, 0x198))(c.ar, v); float h = (float)Rd<double>(c.ar, 0xD1); if (!(h > 20 && h < 480)) return false;
    y0 = v[1] + g_org[c.org].y; y1 = y0 + h; return true;
}
static bool NavTapado(const NavCtl &c) { float a, b; return NavRecorte(c, a, b) && (c.y < a || c.y > b); }
static void NavVer(NavCtl *c) {   // desplaza la zona lo justo para que el control se vea entero
    float a, b; if (!NavRecorte(*c, a, b)) return;
    float d = c->y - c->hy - 3 < a ? c->y - c->hy - 3 - a : c->y + c->hy + 3 > b ? c->y + c->hy + 3 - b : 0; if (d == 0) return;
    float s0 = Rd<float>(c->ar, 0xE5); ((TScr)VFN(c->ar, 0x49C))(c->ar, floorf(d < 0 ? d : d + .99f), 1); float r = Rd<float>(c->ar, 0xE5) - s0; void *ar = c->ar;
    for (int i = 0; i < g_ncN; ++i) if (g_nc[i].ar == ar) { g_nc[i].y -= r; g_nc[i].ry -= r; }
    NavLog("  zona desplazada %.0f (pedido %.0f) para ver id=%d", r, d, c->id);
}
static bool NavItem(const NavCtl *c); static int NavState(const NavCtl *c); static bool NavElige(NavCtl *c); static bool NavDirecto(NavCtl *c);
static void NavGo(void *w, NavCtl *c, char dir, bool click) {
    NavVer(c); NavOlvida(); if (NavItem(c) && NavState(c) != 8 && g_noSel != c->ref) NavElige(c);
    g_go.on = true; g_go.ok = false; g_go.click = click; g_go.solo = false; g_go.ref = c->ref; g_go.tried = 0; g_go.cand = g_candOk[NavClase(c)]; g_go.dir = dir; g_go.org = g_org[c->org]; g_go.orgMask = 0; g_go.forz = 0;
    g_nSel = c->ref; g_nKey = false; NavTry(w, c);
    DLog("NAV ir a «%s» id=%d (%.0f,%.0f)", c->name, c->id, c->x, c->y);
}
// Perfiles y niveles no son ZListBox2: son botones de selección dentro de una zona con desplazamiento. El clic solo ELIGE (0FD3CD30, 0FD3DBD0:
// estado +0xBC = 8); lo que ACEPTA es el botón Ok (0x2711) o Intro (0FD3D010, 0FD3DC40). Estados +0xBC: 1 normal, 2 resaltado, 4 pulsado, 8 elegido, 16 desactivado.
static int NavState(const NavCtl *c) { return NavDeref(c->ref) == c->p ? Rd<int>(c->p, 0xBC) : -1; }
static NavCtl *NavOkBtn() { for (int i = 0; i < g_ncN; ++i) if (g_nc[i].id == 0x2711 && !g_nc[i].dlg) return &g_nc[i]; return 0; }
static bool NavItem(const NavCtl *c) { return c && c->kind == K_BUTTON && c->area && !c->dlg && c->id < 0x2711 && NavOkBtn(); }
static int g_scr = 0;                                                     // cambia con cada pantalla
static void *NavAct() {   // estado (clase) de la página actual; +8 = su grupo
    void *w = NavWindows(), *ctl = w ? Rd<void *>(w, 0x53D) : 0; if (!NavObj(ctl) || IsBadReadPtr(ctl, 0xCC)) return 0;
    void *e = Rd<void *>(ctl, 0xC3); return e && !IsBadReadPtr(e, 0x170) && NavObj(Rd<void *>(e, 8)) ? e : 0;
}
// Elegir un perfil o un nivel es una función de su estado (la misma que llama el clic): perfiles vt+0xCC (0FD3CD30), niveles vt+0xC4 (0FD3DBD0).
// Llamándola al poner el foco, lo elegido cambia en el mismo fotograma; antes se esperaba a señalar, 0,2 s y un clic (unos 0,4 s en total).
static bool NavElige(NavCtl *c) {
    void *e = NavAct(); if (!e) return false; const char *vt = Rd<char *>(e, 0); const int s = vt == g_dlc + 0x1F7B94 ? 0xCC : vt == g_dlc + 0x1F7C6C ? 0xC4 : 0; if (!s) return false;
    const int a = NavState(c); ((TOne)VFN(e, s))(e, c->id); const int b = NavState(c); NavLog("  id=%d elegido al instante (estado %d->%d)", c->id, a, b); return b == 8;
}
static struct { int st; DWORD ref, t0; int fr, scr; bool solo; char luego; } g_acc;   // elemento: 1 = esperando a que quede elegido (solo: sin aceptar; luego: movimiento pendiente), 2 = Intro enviado, 3 = clic en Ok

static int g_memBtn = 0; static DWORD g_memItem = 0;                      // último botón y último elemento con foco en esta pantalla
static bool NavListScr() { if (NavDlg()) return false; for (int i = 0; i < g_ncN; ++i) if (NavItem(&g_nc[i])) return true; return false; }   // pantalla con zona de lista y zona de botones
static struct { bool on, down; DWORD ref, t0; int id, scr, st0; } g_clk;  // seguimiento del último clic, para el registro
static bool NavKeyIdle(int k, int ms) { LONG u = g_nkUntil[k]; return !u || (LONG)(GetTickCount() - (DWORD)u) > ms; }
static void NavEnter(NavCtl *c) {
    g_acc.st = 2; g_acc.ref = c->ref; g_acc.t0 = GetTickCount(); g_acc.fr = 0; g_acc.scr = g_scr;
    NavTap(NK_ENTER, 120); NavLog("  elemento id=%d elegido (estado %d): envio Intro para aceptar", c->id, NavState(c));
}
static void NavPress(NavCtl *c, bool acepta = true) {   // clic en lo señalado; si es un elemento de lista, después se acepta
    g_clk.on = true; g_clk.down = false; g_clk.ref = c->ref; g_clk.id = c->id; g_clk.t0 = GetTickCount(); g_clk.scr = g_scr; g_clk.st0 = NavState(c);
    NavTap(NK_LMB, acepta ? 200 : 130);   // el juego sondea el botón: hace falta mantenerlo
    if (NavItem(c)) { g_acc.st = 1; g_acc.ref = c->ref; g_acc.t0 = g_clk.t0; g_acc.fr = 0; g_acc.scr = g_scr; g_acc.solo = !acepta; g_acc.luego = 0; }
    NavLog("  clic en id=%d ref=%08lx estado=%d%s", c->id, (unsigned long)c->ref, g_clk.st0, g_acc.st != 1 ? "" : acepta ? " (elemento: después se acepta)" : " (elemento: solo se elige)");
}
static NavCtl *NavDefault() {
    int n = 0; bool i1 = false, i2 = false, i6 = false; NavCtl *best = 0, *start = 0, *maxid = 0; bool dlg = NavDlg();
    for (int i = 0; i < g_ncN; ++i) {
        NavCtl &c = g_nc[i]; if (!NavOk(c)) continue;
        ++n; i1 |= c.id == 1; i2 |= c.id == 2; i6 |= c.id == 6; if (c.id == 3) start = &c;
        if (!maxid || c.id > maxid->id) maxid = &c;
        if (!strcmp(c.name, "ButtonOk")) return &c;
        if (!dlg && NavItem(&c) && NavState(&c) == 8) return &c;   // perfil o nivel ya elegido por el juego
        if (!best || c.y < best->y - 10 || (fabsf(c.y - best->y) <= 10 && c.x < best->x)) best = &c;
    }
    if (dlg) return maxid;                                    // confirmación: «No» lleva siempre el id mayor
    if (n == 3 + i6 && i1 && i2 && start) return start;      // menú principal: 1 Quit, 2 Options, 3 Start, 6 Credits
    return best;
}
static NavCtl *NavStep(char d) {   // vecino en la dirección d; vuelta por el otro extremo
    NavCtl *cur = NavFind(g_nSel); float cx, cy;
    if (cur) { cx = cur->x; cy = cur->y; } else return NavDefault();
    bool horiz = d == 'l' || d == 'r'; float s = (d == 'r' || d == 'd') ? 1.f : -1.f;
    bool order = horiz && (NavListMode() || (g_sawArea && !g_areaCtl)) && !NavDlg();   // arriba/abajo ocupados por la lista: ◀▶ recorren todos en orden de lectura
    NavCtl *best = 0, *wrap = 0; float bs = 1e9f, ws = 1e9f;
    if (cur->ar && !NavDlg()) {   // dentro de una zona con desplazamiento: primero sus controles; en el extremo se sale a lo que haya fuera, sin dar la vuelta
        for (int i = 0; i < g_ncN; ++i) {
            NavCtl &c = g_nc[i]; if (&c == cur || !NavOk(c) || c.ar != cur->ar) continue;
            float al = s * (horiz ? c.x - cx : c.y - cy), cr = horiz ? fabsf(c.y - cy) : fabsf(c.x - cx) - c.hx - cur->hx; if (cr < 0) cr = 0;
            if (al > 4 && !(horiz && cr > 10) && al + 3 * cr < bs) { bs = al + 3 * cr; best = &c; }
        }
        if (best) return best;
        float a = cy, b = cy; NavRecorte(*cur, a, b); float borde = d == 'u' ? a : b; if (horiz) s = 1;   // ◀▶ sin vecino: salida rápida hacia los botones de debajo
        for (int i = 0; i < g_ncN; ++i) {
            NavCtl &c = g_nc[i]; if (c.ar || !NavOk(c)) continue;
            float al = s * (c.y - borde), k = al > -8 ? fabsf(al) + .2f * fabsf(c.x - cx) : 1e6f - al; if (horiz && c.id == 999) k = -1;
            if (k < bs && (k < 1e6f || horiz)) { bs = k; best = &c; }
        }
        return best;
    }
    for (int i = 0; i < g_ncN; ++i) {
        NavCtl &c = g_nc[i]; if (&c == cur || !NavOk(c) || NavTapado(c)) continue;   // lo que la zona tapa no está donde dicen sus coordenadas
        if (order) {
            float k = (floorf(c.y / 20) - floorf(cy / 20)) * 2000 + (c.x - cx); k *= s; if (k == 0) k = 0.5f;
            if (k > 0 && k < bs) { bs = k; best = &c; }
            if (k < ws) { ws = k; wrap = &c; }
            continue;
        }
        float al = s * (horiz ? c.x - cx : c.y - cy), cr = horiz ? fabsf(c.y - cy) - c.hy - cur->hy : fabsf(c.x - cx) - c.hx - cur->hx; if (cr < 0) cr = 0;
        if (!horiz && c.ar && !cur->ar) cr *= .1f;   // una zona con desplazamiento ocupa todo el ancho: ▲ desde Ok/Cancel entra en ella aunque sus rótulos queden a un lado
        if (horiz && cr > 24) continue;   // ◀▶ se queda en su fila
        if (al > 4 && al + 3 * cr < bs) { bs = al + 3 * cr; best = &c; }
        if (al < -4 && al + 3 * cr < ws) { ws = al + 3 * cr; wrap = &c; }
    }
    return best ? best : wrap;
}
// Pantallas con lista (perfiles, niveles): dos zonas. LISTA: ▲▼ recorre los elementos y el que tiene el foco queda elegido (si no, Delete u Ok se
// aplicarían a otro). BOTONES: ◀▶ en el orden en que se leen, sin dar la vuelta. Se pasa con ▼ desde el último elemento o con ◀▶; ▲ vuelve a la lista.
static NavCtl *NavZona(NavCtl *cur, bool items, bool vert, float s) {   // vecino más cercano dentro de la zona
    NavCtl *b = 0; float bs = 1e9f; for (int i = 0; i < g_ncN; ++i) { NavCtl &c = g_nc[i]; if (&c == cur || !NavOk(c) || NavItem(&c) != items || (!items && c.area)) continue; float d = s * (vert ? c.y - cur->y : c.x - cur->x); if (d > 3 && d < bs) { bs = d; b = &c; } } return b;
}
static void NavMoveList(void *w, char d) {
    NavCtl *cur = NavFind(g_nSel), *t = 0; const bool vert = d == 'u' || d == 'd'; const float s = d == 'd' || d == 'r' ? 1.f : -1.f;
    if (!cur) { t = NavDefault(); if (t) NavGo(w, t, 0, false); return; }
    if (NavItem(cur)) {
        if (vert) {
            t = NavZona(cur, true, true, s);
            if (t) { g_memItem = t->ref; NavGo(w, t, 0, false); return; }
            if (d == 'u') return;
        }
        if (NavState(cur) != 8 && g_noSel != cur->ref) {   // antes de salir de la lista, que el juego elija lo que se ve con foco
            if (NavHover(w, cur->ref)) NavPress(cur, false); else { NavGo(w, cur, 0, true); g_go.solo = true; g_acc.st = 1; g_acc.solo = true; g_acc.ref = cur->ref; g_acc.t0 = GetTickCount(); g_acc.fr = 0; g_acc.scr = g_scr; }
            g_acc.luego = d; return;
        }
        for (int i = 0; i < g_ncN; ++i) if (g_nc[i].id == g_memBtn && !g_nc[i].area && NavOk(g_nc[i])) t = &g_nc[i];
        if (!t) t = NavOkBtn();
    } else if (!vert) t = NavZona(cur, false, false, s);
    else if (d == 'u') {
        t = NavFind(g_memItem); if (!t || !NavItem(t) || !NavOk(*t)) { t = 0; for (int i = 0; i < g_ncN; ++i) if (NavItem(&g_nc[i]) && NavState(&g_nc[i]) == 8) t = &g_nc[i]; }
        for (int i = 0; !t && i < g_ncN; ++i) if (NavItem(&g_nc[i]) && NavOk(g_nc[i])) t = &g_nc[i];
    }
    if (!t) return;
    if (NavItem(t)) g_memItem = t->ref; else g_memBtn = t->id;
    NavGo(w, t, 0, false);
}
static void NavMove(void *w, char d) {
    if (NavListScr()) { NavMoveList(w, d); return; }
    bool vert = d == 'u' || d == 'd'; int key = d == 'u' ? NK_UP : NK_DOWN;
    if (vert && NavListMode()) {   // lista con foco: la mueve el juego con las flechas
        if (!g_nKey) { g_nKey = true; g_go.on = false; g_nSel = 0; NavSetPos(w, g_bx1, g_by1); }   // aparta el puntero para que no quede otro botón resaltado
        NavTap(key, 70); return;
    }
    if (vert && g_sawArea && !g_areaCtl && !NavDlg() && !g_navMapa) { NavTap(key, 120); g_nkFollow = 1; return; }   // texto con desplazamiento: ScrollLineUp/Down = flechas
    NavCtl *cur = NavFind(g_nSel);
    if (!vert && cur && cur->kind == K_SLIDER) {
        int mn = Rd<int>(cur->p, 0x103), mx = Rd<int>(cur->p, 0x107), v = ((TInt)VFN(cur->p, 0x4F4))(cur->p);
        int st = (mx - mn) / 10; if (st < 1) st = 1;
        int nv = v + (d == 'r' ? st : -st); if (nv < mn) nv = mn; if (nv > mx) nv = mx;
        if (nv != v) { ((TSet)VFN(cur->p, 0x4F8))(cur->p, nv, 1); ((TOne)VFN(cur->p, 0x4B0))(cur->p, 0); }   // fijar + «fin de arrastre» (guarda)
        DLog("NAV deslizador «%s» %d -> %d (%d..%d)", cur->name, v, nv, mn, mx); return;
    }
    NavCtl *t = NavStep(d);
    if (!t && vert && !(cur && cur->ar)) t = NavStep(d == 'd' ? 'r' : 'l');   // una sola fila (menú principal): arriba/abajo también valen
    if (t) NavGo(w, t, d, false);
}
static void NavAccept(void *w) {
    NavCtl *sel = NavFind(g_nSel); DWORD h = Rd<DWORD>(w, 0x51C);
    NavLog("A recibido: pantalla=%d elegido id=%d ref=%08lx estado=%d elemento=%d dialogo=%d señalado=%08lx tecla=%d intento=%d", g_scr, sel ? sel->id : -1, (unsigned long)g_nSel, sel ? NavState(sel) : -1, NavItem(sel), NavDlg(), (unsigned long)h, g_nKey, g_go.on && !g_go.ok);
    if (g_acc.st == 1 && g_acc.solo) { NavLog("  se está eligiendo: después se acepta"); g_acc.solo = false; g_acc.luego = 0; g_go.solo = false; return; }
    if (g_acc.st) { NavLog("  ignorado: aún aceptando el anterior (fase %d)", g_acc.st); return; }
    if (g_nKey) { NavLog("  lista con foco: Intro"); NavTap(NK_ENTER, 120); return; }
    if (sel && NavItem(sel) && NavState(sel) == 8) { NavEnter(sel); return; }   // ya elegido: basta con aceptar
    if (g_go.on && !g_go.ok) { NavLog("  se pulsará al señalarlo"); g_go.click = true; g_go.solo = false; return; }
    if (sel && sel->kind == K_SLIDER) { NavLog("  deslizador: nada que pulsar"); return; }
    if (sel && !NavHover(w, g_nSel)) { NavLog("  ya no está señalado: se vuelve a señalar y se pulsa"); NavGo(w, sel, 0, true); return; }
    if (sel) { NavPress(sel); return; }
    if (h) {   // señalado con el stick: el control o el botón interior de uno
        NavCtl *c = NavFind(h); if (c) { g_nSel = c->ref; NavPress(c); } else { NavLog("  clic en un control no enumerado"); NavTap(NK_LMB, 200); }
        return;
    }
    if (NavListMode() || !g_ncN) { NavLog("  sin controles: Intro"); NavTap(NK_ENTER, 120); return; }
    NavCtl *c = NavDefault(); NavLog("  nada elegido: se resalta id=%d", c ? c->id : -1); if (c) NavGo(w, c, 0, false);
}
static void NavAcceptStep(void *w) {   // cada fotograma: comprueba el clic y encadena elegir → aceptar
    DWORD now = GetTickCount();
    if (g_clk.on) {
        if (Rd<DWORD>(w, 0x520) == g_clk.ref) g_clk.down = true;
        if (g_scr != g_clk.scr || (NavKeyIdle(NK_LMB, 300) && now - g_clk.t0 > 500)) {
            NavCtl *c = NavFind(g_clk.ref); g_clk.on = false;
            NavLog("  resultado del clic id=%d: pulsado=%s estado %d->%d pantalla %d->%d", g_clk.id, g_clk.down ? "sí" : "NO", g_clk.st0, c ? NavState(c) : -1, g_clk.scr, g_scr);
            if (c && c->dlg && g_scr == g_clk.scr) NavDirecto(c);   // el clic no llegó al Yes/No
        }
    }
    if (!g_acc.st) return;
    ++g_acc.fr; NavCtl *c = NavFind(g_acc.ref);
    if (g_scr != g_acc.scr || !c) { NavLog("  aceptado: cambió la pantalla (fase %d, %lu ms)", g_acc.st, (unsigned long)(now - g_acc.t0)); g_acc.st = 0; return; }
    if (g_acc.st == 1) {
        if (NavState(c) == 8 && NavKeyIdle(NK_LMB, 60) && !Rd<BYTE>(w, 0x11A)) {
            if (!g_acc.solo) NavEnter(c); else { char l = g_acc.luego; g_acc.st = 0; NavLog("  elemento id=%d elegido", c->id); if (l) NavMove(w, l); }
        }
        else if (now - g_acc.t0 > 1500 && g_acc.fr > 30) { NavLog("  FALLO: el clic no eligió id=%d (estado %d); no se acepta", c->id, NavState(c)); g_acc.st = 0; g_noSel = c->ref; }
    } else if (now - g_acc.t0 > 1500 && g_acc.fr > 30) {   // el juego sigue en la misma pantalla
        NavCtl *ok = g_acc.st == 2 ? NavOkBtn() : 0;
        if (!ok) { NavLog("  FALLO: ni Intro ni Ok cambiaron de pantalla"); g_acc.st = 0; return; }
        NavLog("  Intro no cambió de pantalla: clic en Ok"); g_acc.st = 3; g_acc.t0 = now; g_acc.fr = 0; NavGo(w, ok, 0, true);
    }
}
static void NavBack(void *w) {
    NavLog("B recibido: pantalla=%d dialogo=%d", g_scr, NavDlg());
    if (NavDlg()) { NavCtl *c = NavDefault(); if (c) { NavGo(w, c, 0, true); return; } }
    for (int i = 0; i < g_ncN; ++i) if (g_nc[i].id == 0x2712 && NavOk(g_nc[i])) { NavGo(w, &g_nc[i], 0, true); return; }   // perfiles, niveles y perfil nuevo: «Cancel» (en niveles Esc no hace nada)
    for (int i = 0; i < g_ncN; ++i) if (!strcmp(g_nc[i].name, "ButtonBack") && NavOk(g_nc[i])) { NavLog("  portátil: ButtonBack"); NavGo(w, &g_nc[i], 0, true); return; }   // página anterior; en la primera no está y Esc cierra
    NavTap(NK_ESC, 120);
}
static const char *NavName(void *o) { const char *n = Rd<const char *>(o, 0x34); return n && !IsBadReadPtr(n, 1) ? n : ""; }
static void NavDump(void *w) {
    char fn[MAX_PATH]; snprintf(fn, sizeof fn, "%sc47-pad-nav.log", g_dir); FILE *f = fopen(fn, "a"); if (!f) return;
    fprintf(f, "%lu TABLA pantalla=%d estado=%s/%s mapa=%d captura=%d nodos=%d via=%s puntero=(%.1f,%.1f) señalado=%08lx pulsado=%08lx foco=%p lista=%d zona=%d dialogo=%d modo=%s elegido=%08lx nodos=%d controles=%d origen_ok=%d\n", (unsigned long)GetTickCount(), g_scr, g_est[0], g_est[1], g_navMapa != 0, (int)g_navCap, g_nodes, g_ctlUsado ? "controlador" : "raiz", Rd<double>(w, 0xD6), Rd<double>(w, 0xDE),
        (unsigned long)Rd<DWORD>(w, 0x51C), (unsigned long)Rd<DWORD>(w, 0x520), g_focus, g_sawList, g_sawArea, NavDlg(), g_nKey ? "tecla" : "puntero", (unsigned long)g_nSel, g_nodes, g_ncN, g_orgKnown);
    for (int i = 0; i < g_camN; ++i) fprintf(f, "   camara %p «%s» viewport=(%.4f,%.4f,%.4f,%.4f) punto=(%.3f,%.3f) debajo=%08lx%s\n", g_cam[i], NavName(g_cam[i]), Rd<double>(g_cam[i], 0x99), Rd<double>(g_cam[i], 0xA1), Rd<double>(g_cam[i], 0xA9), Rd<double>(g_cam[i], 0xB1), Rd<double>(g_cam[i], 0xCA), Rd<double>(g_cam[i], 0xD2), (unsigned long)Rd<DWORD>(g_cam[i], 0x13E), g_cam[i] == Rd<void *>(w, 0x529) ? " interfaz" : "");
    for (int i = 0; i < g_orgN; ++i) fprintf(f, "   origen %d (%.1f,%.1f)\n", i, g_org[i].x, g_org[i].y);
    for (int i = 0; i < g_ncN; ++i) { NavCtl &c = g_nc[i]; fprintf(f, "   %08lx tipo=%x id=%d «%s» logico=(%.1f,%.1f) mitad=(%.1f,%.1f) puntero=(%.1f,%.1f) origen=%d desp=%.0f,%.0f estado=%d%s%s%s%s%s%s\n", (unsigned long)c.ref, c.kind & 0xFFFF, c.id, c.name, c.rx, c.ry, c.hx, c.hy, c.x, c.y, c.org, c.des, c.desy, NavState(&c), c.txt ? " texto" : "", NavTapado(c) ? " tapado" : "", c.dlg ? " dialogo" : "", c.list ? " lista" : "", c.area ? " zona" : "", NavIsBad(c.ref) ? " INALCANZABLE" : ""); }
    for (int i = 0; i < g_descN; ++i) fprintf(f, "   -- no usado «%s» tipo=%x id=%d +B8=%x estado=%d: %s\n", g_desc[i].name, g_desc[i].kind & 0xFFFF, g_desc[i].id, g_desc[i].b8, g_desc[i].bc, g_desc[i].por);
    fclose(f);
}

// Teclado físico: flechas = cruceta e Intro = pulsar lo resaltado, donde el juego no los usa ya por su cuenta.
#ifndef NAV_TEST
static bool NavVk(int vk) { return (GetAsyncKeyState(vk) & 0x8000) != 0; }
static bool NavFront() { DWORD pid = 0; GetWindowThreadProcessId(GetForegroundWindow(), &pid); return pid == GetCurrentProcessId(); }
#endif
static void NavKeyboard(void *w) {
    static const struct { int vk; char c; int nk; } ks[] = {{VK_LEFT, 'l', -1}, {VK_RIGHT, 'r', -1}, {VK_UP, 'u', NK_UP}, {VK_DOWN, 'd', NK_DOWN}, {VK_RETURN, 'a', NK_ENTER}};
    static bool was[5]; bool front = NavFront(), i1 = false, i2 = false, i3 = false, i6 = false, i5 = false, ok = false;
    for (int i = 0; i < g_ncN; ++i) { NavCtl &c = g_nc[i]; if (!c.dlg) { i1 |= c.id == 1; i2 |= c.id == 2; i3 |= c.id == 3; i6 |= c.id == 6; i5 |= c.id == 5; } ok |= c.id == 0x2711 || !strcmp(c.name, "ButtonOk"); }
    bool principal = i1 && i2 && i3 && i6 && !i5, vertJuego = (NavListMode() || (g_sawArea && !g_areaCtl)) && !NavDlg();
    // El menú principal toma Intro (al soltarla) siempre como «Start game», resalte lo que resalte: se anula su cronómetro (ZWINDOWS+0x11C+4·VK) para que no llegue.
    if (principal) Wr<float>(w, 0x11C + 4 * VK_RETURN, 0.f);
    for (int i = 0; i < 5; ++i) {
        bool dn = front && NavVk(ks[i].vk), edge = dn && !was[i]; was[i] = dn; if (!edge) continue;
        if (ks[i].nk >= 0 && g_nkUntil[ks[i].nk] && (LONG)(GetTickCount() - (DWORD)g_nkUntil[ks[i].nk]) < 150) continue;   // la mandamos nosotros
        if (g_navMapa && ks[i].c != 'a') continue;   // en el mapa las flechas lo desplazan (también las manda el stick derecho)
        if ((ks[i].c == 'u' || ks[i].c == 'd') && (vertJuego || g_nkFollow)) { if (NavListMode()) { g_nPad = g_nKey = true; } continue; }
        if (ks[i].c == 'a' && (!g_ncN || (!principal && (ok || NavListMode())))) continue;   // ahí Intro ya es «Ok»
        NavPush(ks[i].c);
    }
}

// Pantalla actual: ZWINDOWS+0x53D = controlador de estados; +0xC3 estado, +0xC7 base; estado+8 = su grupo, con nombre.
static void NavEstado(void *w) {
    void *ctl = Rd<void *>(w, 0x53D); g_est[0][0] = g_est[1][0] = 0; if (!NavObj(ctl) || IsBadReadPtr(ctl, 0xCC)) return;
    for (int i = 0; i < 2; ++i) {
        void *e = Rd<void *>(ctl, i ? 0xC7 : 0xC3), *g = e && !IsBadReadPtr(e, 12) ? Rd<void *>(e, 8) : 0; if (!NavObj(g)) continue;
        const char *n = Rd<const char *>(g, 0x34); if (n && !IsBadStringPtrA(n, 31)) snprintf(g_est[i], 32, "%s", n);
    }
}
// M y Esc abren mapa y pausa al PULSAR, y ahí dentro cierran al SOLTAR (0FD38490, 0FD2C360). Si la tecla la tenía el mando al abrirse, se anula su
// cronómetro (ZWINDOWS+0x11C+4·VK) para que soltarla no cierre lo recién abierto. Las del teclado físico no se tocan.
static void NavNeutral() {
    bool m = NavReciente(g_padM, 250), e = NavReciente(g_padEsc, 250); if (!m && !e) return;
    void *w = NavWindows(); if (!w) return;
    if (m) Wr<float>(w, 0x11C + 4 * 'M', 0.f);
    if (e) Wr<float>(w, 0x11C + 4 * VK_ESCAPE, 0.f);
}

// Un fotograma. Se llama desde el gancho de SwapBuffers (hilo del juego), nunca desde WM_PAINT.
// Confirmaciones Yes/No (0FD34F10): el panel «Dialog» cuelga de otro estado («StateOverlay») y el recorrido no lo veía: el foco se quedaba en la página de
// debajo. El estado que lo abre guarda el puntero: Opciones/pausa +0x57 (ids 7/8), menú principal +0x43 (4/5), perfiles +0x162 (0x2715/0x2716).
static void NavDialogo() {
    void *e = NavAct(); if (!e) return; const char *vt = Rd<char *>(e, 0); const int d = vt == g_dlc + 0x1F5C6C ? 0x57 : vt == g_dlc + 0x1F5044 ? 0x43 : vt == g_dlc + 0x1F7B94 ? 0x162 : 0; if (!d) return;
    void *p = Rd<void *>(e, d); if (!NavObj(p) || IsBadReadPtr(p, 0x74)) return;
    const int n0 = g_ncN; NavWalk(Rd<void *>(p, 0x70), 1, true, false, 0); int n = n0;
    for (int i = n0; i < g_ncN; ++i) { bool ya = false; for (int j = 0; j < n0; ++j) if (g_nc[j].ref == g_nc[i].ref) { ya = g_nc[j].dlg = true; } if (!ya) g_nc[n++] = g_nc[i]; }
    g_ncN = n;
}
// Último recurso si Yes/No no se deja señalar: la función de clic del estado, vt+0x94(botón, 0), que es a donde llega el clic del juego.
static bool NavDirecto(NavCtl *c) {
    void *e = NavAct(); if (!e || !c->dlg) return false; const char *vt = Rd<char *>(e, 0); if (vt != g_dlc + 0x1F5C6C && vt != g_dlc + 0x1F5044 && vt != g_dlc + 0x1F7B94) return false;
    NavLog("  diálogo: id=%d entregado directamente al estado", c->id); void *o = c->p; g_nSel = 0; g_go.on = false; ((TClic)VFN(e, 0x94))(e, o, 0); return true;
}
static void NavFrame() {
    static DWORD lastScan = 0, sig = 0, sigNew = 0, lastT = 0; static int stable = 0;
    if (!g_nav) return;
    DWORD now = GetTickCount(); float dt = (now - lastT) / 1000.f; lastT = now; if (dt > 0.1f) dt = 0.1f;
    void *w = NavWindows();
    if (!w || !Rd<BYTE>(w, 0xD1)) { if (g_lastW) { ++g_scr; NavLog("interfaz cerrada (pantalla=%d)%s", g_scr, g_acc.st ? ": elemento aceptado" : ""); } if (g_lastW) NavSuelta(); g_navMapa = g_navCap = 0; g_acc.st = 0; g_clk.on = false; g_lastW = 0; sig = sigNew = 0; g_ncN = 0; g_nSel = 0; g_go.on = false; g_navR = g_navW; return; }   // sin puntero en pantalla no hay menú
    g_navTick = (LONG)now | 1;
    float sw = (float)Rd<int>(g_sysObj, 0x19), sh = (float)Rd<int>(g_sysObj, 0x1D);
    { float m = g_ancho ? 320.f + ANCHO_DX : 320.f; g_bx0 = sw / 2 - m; g_bx1 = sw / 2 + m; }   // Ancho=1: lienzo de 853,33
    g_by0 = sh / 2 - 240; g_by1 = sh / 2 + 240;   // con la ampliación ×alto/480 esto es justo lo visible en vertical
    double px = Rd<double>(w, 0xD6), py = Rd<double>(w, 0xDE);
    if (w != g_lastW) { g_lastW = w; g_lastX = px; g_lastY = py; lastScan = 0; }
    if (fabs(px - g_lastX) > 2 || fabs(py - g_lastY) > 2) { g_nPad = false; g_nKey = false; g_nSel = 0; g_go.on = false; }   // ratón físico
    g_lastX = px; g_lastY = py;
    if (px < g_bx0 + 1 || px > g_bx1 - 1 || py < g_by0 + 1 || py > g_by1 - 1) NavSetPos(w, (float)px, (float)py);   // que no se pierda fuera de la caja ampliada
    float sx = g_navSX / 1000.f, sy = g_navSY / 1000.f;
    if (sx || sy) { g_nPad = false; g_nKey = false; g_nSel = 0; g_go.on = false; NavSetPos(w, (float)g_lastX + sx * g_navSpeed * dt, (float)g_lastY + sy * g_navSpeed * dt); }

    static BYTE b8 = 1; if (Rd<BYTE>(w, 0xB8) != b8) { b8 = Rd<BYTE>(w, 0xB8); lastScan = 0; }   // empieza o acaba la espera de tecla: mirarlo ya
    if (now - lastScan >= 100 || g_navR != g_navW || g_navDump) {
        lastScan = now; g_ncN = g_nodes = 0; g_sawList = g_sawArea = g_areaCtl = false;
        g_focus = Rd<void *>(w, 0xCD); if (g_focus && (IsBadReadPtr(g_focus, 4) || Rd<char *>(g_focus, 0) != g_dlc + RVA_VT_LISTBOX)) g_focus = 0;
        NavOrigins(w, sw, sh); NavEstado(w); g_descN = 0; g_grafNo = false;
        void *top = w; for (int i = 0; i < 16; ++i) { void *q = Rd<void *>(top, 0x44); if (!NavObj(q)) break; top = q; }
        NavWalk(Rd<void *>(top, 0x70), 0, false, false, 0);
        g_grafNo = g_grafNo && !strcmp(g_est[0], "StateMainMenu"); g_navPag = !strcmp(g_est[0], "StateControls") ? 2 : !strcmp(g_est[0], "StateMainMenu") ? 1 : 0;
        void *ctl = Rd<void *>(w, 0x53D); const bool porCtl = !g_ncN && NavObj(ctl) && !IsBadReadPtr(ctl, 0x74); g_ctlUsado = porCtl;
        if (porCtl) { g_nodes = 0; NavWalk(Rd<void *>(ctl, 0x70), 0, false, false, 0); }   // nada desde la raíz: las páginas cuelgan del controlador de estados
        NavDialogo();
        DWORD s = g_sawList ? 7 : 1; for (int i = 0; i < g_ncN; ++i) if (g_nc[i].dlg || !(g_nc[i].list && g_sawList)) s += g_nc[i].ref * 2654435761u;
        for (const char *q = g_est[0]; *q; ++q) s = s * 33 + *q;
        if (g_sawArea) s ^= 0x5A5A;
        bool pan = false, zoom = false, acc = false, can = false; for (int i = 0; i < g_ncN; ++i) { NavCtl &c = g_nc[i]; pan |= !strcmp(c.name, "ButtonPan"); zoom |= !strcmp(c.name, "ButtonZoom"); acc |= c.area && c.id >= 100 && c.id < 200; can |= c.id == 1000; }
        g_navMapa = pan || zoom ? (LONG)now | 1 : 0;
        const bool cap = acc && can && !Rd<BYTE>(w, 0xB8);   // «Controller»: ZWINDOWS+0xB8 = 0 mientras espera la tecla (0FD29050)
        static DWORD antes = 0; if (cap != (g_navCap != 0)) {   // puntero apartado durante la espera: si no, el clic de RT volvería a abrirla
            NavLog("asignar tecla: %s id=%d", cap ? "esperando" : "terminado", cap && NavFind(g_nSel) ? NavFind(g_nSel)->id : -1); g_go.on = false; g_navR = g_navW;
            if (cap) { antes = g_nSel; NavSetPos(w, g_bx1, g_by1); } g_navCap = cap; NavCtl *c = NavFind(antes); if (!cap && c) NavGo(w, c, 0, false);
        }
        if (s != sigNew) { sigNew = s; stable = 0; } else if (stable < 9) ++stable;
        if (sigNew != sig && stable >= 1) {   // pantalla nueva
            sig = sigNew; g_badN = 0; DLog("NAV pantalla: %d controles lista=%d zona=%d dialogo=%d", g_ncN, g_sawList, g_sawArea, NavDlg());
            static bool dlgAntes = false; static DWORD previo = 0; static int nPrevio = 0; const bool dl = NavDlg(); NavCtl *vuelve = 0;   // al cerrar un diálogo el foco vuelve a donde estaba
            if (dl && !dlgAntes) { previo = g_nSel; nPrevio = 0; for (int i = 0; i < g_ncN; ++i) nPrevio += g_nc[i].area; }
            else if (!dl && dlgAntes) { int n = 0; for (int i = 0; i < g_ncN; ++i) n += g_nc[i].area; if (n == nPrevio) vuelve = NavFind(previo); }
            if (!dl && !dlgAntes) { g_memBtn = 0; g_memItem = 0; } dlgAntes = dl; g_noSel = 0;
            ++g_scr; { char b[300] = ""; int n = 0; for (int i = 0; i < g_ncN && n < 270; ++i) n += snprintf(b + n, sizeof b - n, " %d%s(%d)", g_nc[i].id, g_nc[i].dlg ? "d" : g_nc[i].area ? "z" : "", NavState(&g_nc[i])); if (g_debug) NavDump(w); NavLog("pantalla=%d lista=%d zona=%d dialogo=%d ids(estado):%s", g_scr, g_sawList, g_sawArea, NavDlg(), b); }
            NavCtl *c = NavFind(g_nSel); if (c && !NavOk(*c)) c = 0;
            {   // portátil: al llegar a una página con Ok el foco va a Ok (se quedaba en MENU, que es común a todas, y A abría las Opciones)
                static char pag[32] = ""; const bool otra = strcmp(pag, g_est[0]) != 0; snprintf(pag, sizeof pag, "%s", g_est[0]);
                if (otra && c && !dl && !g_go.click && (!strcmp(c->name, "ButtonMenu") || !strcmp(c->name, "ButtonPower"))) for (int i = 0; i < g_ncN; ++i) if (!strcmp(g_nc[i].name, "ButtonOk") && NavOk(g_nc[i])) { c = 0; g_nSel = 0; g_go.on = false; break; }
            }
            if (!c && vuelve && NavOk(*vuelve)) { NavGo(w, vuelve, 0, false); c = vuelve; }
            if (!c) { g_nSel = 0; g_go.on = false; }
            if (g_nPad) {
                if (NavListMode() && !c) { g_nKey = true; NavSetPos(w, g_bx1, g_by1); }
                else if (!NavListMode()) { g_nKey = false; if (!c) c = NavDefault(); if (c && !g_go.on) NavGo(w, c, 0, false); }
            }
        }
    }
    if (g_go.forz && !g_go.on) NavOlvida();
    if (g_go.on && g_go.forz) NavIndica(g_go.forz);
    if (g_go.on && !g_go.ok) {
        NavCtl *c = NavFind(g_go.ref);
        if (!c) g_go.on = false;
        else if (++g_go.frames >= 2 && NavHover(w, g_go.ref)) {
            g_go.ok = true; if (!g_go.forz) g_candOk[NavClase(c)] = g_go.cand; g_orgOk = g_go.org; g_orgKnown = true; NavTryLog(w, c, true); DLog("NAV señalado id=%d (punto %d, origen %.0f,%.0f)", c->id, g_go.cand, g_go.org.x, g_go.org.y);
            g_go.tOk = now; if (g_go.click) { char l = g_acc.luego; bool so = g_go.solo; g_go.click = false; NavPress(c, !so); if (so) g_acc.luego = l; }
        } else if (g_go.frames >= NWAIT) {   // no está debajo: siguiente punto u origen; agotados, se salta el control
            NavTryLog(w, c, false);
            if (!NavNextTry(w, c)) {
                DLog("NAV «%s» id=%d no se deja señalar", c->name, c->id); NavLog("INALCANZABLE id=%d", c->id);
                char d = g_go.dir; const bool cl = g_go.click; g_go.on = false;
                if (c->dlg) { g_go.click = false; if (cl) NavDirecto(c); }   // Yes/No: el foco se queda, y A lo entrega directamente
                else {
                if (g_badN < 16) g_bad[g_badN++] = c->ref;
                NavCtl *t = d ? NavStep(d) : 0; if (t) NavGo(w, t, d, false); else g_nSel = 0; }
            }
        }
    }
    NavAcceptStep(w);
    if (g_nPad && !g_acc.st && g_go.on && g_go.ok && g_navR == g_navW && now - g_go.tOk > 200 && NavListScr()) {   // el foco se ha parado en un elemento: queda elegido
        NavCtl *c = NavFind(g_nSel); if (c && c->ref != g_noSel && NavItem(c) && NavState(c) != 8 && NavState(c) != -1 && NavKeyIdle(NK_LMB, 100) && NavHover(w, c->ref)) NavPress(c, false);
    }
    if (g_navDump) { g_navDump = 0; NavDump(w); }
    if (g_navCap) { g_navR = g_navW; return; }
    NavKeyboard(w);
    while (g_navR != g_navW) {
        char ch = g_navQ[g_navR & 31]; if (ch != 'a' && (!NavKeyIdle(NK_LMB, 40) || Rd<BYTE>(w, 0x11A))) break;   /* clic a medias: moverse ahora lo anularía */ InterlockedIncrement(&g_navR); g_nPad = true;
        if (g_badN && !g_go.on) { bool any = false; for (int i = 0; i < g_ncN; ++i) any |= NavOk(g_nc[i]); if (!any) g_badN = 0; }   // todo descartado: otra oportunidad
        if (ch != 'a') g_acc.st = 0;   // moverse o volver cancela lo pendiente
        if (ch == 'a') NavAccept(w); else if (ch == 'b') NavBack(w); else NavMove(w, ch);
    }
}
