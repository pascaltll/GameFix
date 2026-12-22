// c47-pad.asi — mando (XInput) para Hitman: Codename 47. Plugin de ThirteenAG Ultimate ASI Loader (va en scripts/).
// Traduce el mando a teclado y ratón con SendInput (ratón relativo), con velocidades propias:
//   - Modo MENÚ (al arrancar): cruceta = flechas (el menú del juego se maneja con Abajo/Arriba + Intro), A = Intro, B = Esc, Start = Esc,
//     sticks = cursor, RT = clic izq., X = clic der.
//   - Modo PARTIDA: stick izq. = W A S D, stick der. = mirar, RT = disparo, LB = clic der., A = E (acción), B = Espacio, X = R, Y = Q,
//     LT = Mayús (correr), RB = T, L3 = B (prismáticos), R3 = M (mapa), cruceta ▲▼ = rueda, ◀▶ = Z/X (inclinarse), Start = Esc.
//   - Ver/Back cambia entre los dos modos.
// Opciones en scripts/c47-pad.ini. No registra nunca lo que se pulsa: solo una línea al arrancar y otra al cambiar de modo.
#include <windows.h>
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <tlhelp32.h>

struct XPad { WORD b; BYTE lt, rt; SHORT lx, ly, rx, ry; };
struct XState { DWORD pk; XPad g; };
typedef DWORD (WINAPI *GetStateFn)(DWORD, XState *);

static GetStateFn g_get = 0;
static char g_dir[MAX_PATH];
static float g_look = 14.f, g_cursor = 25.f, g_dead = 0.22f;
static bool g_menu = true;
static float g_cx = 640.f, g_cy = 360.f; static int g_w = 1280, g_h = 720;

static void Log(const char *fmt, const char *s = "") {
    char p[MAX_PATH]; snprintf(p, sizeof p, "%sc47-pad.log", g_dir);
    FILE *f = fopen(p, "a"); if (!f) return;
    fprintf(f, fmt, s); fputc('\n', f); fclose(f);
}

static void Key(WORD sc, bool down, bool ext = false) {
    INPUT in = {}; in.type = INPUT_KEYBOARD; in.ki.wScan = sc;
    in.ki.dwFlags = KEYEVENTF_SCANCODE | (down ? 0 : KEYEVENTF_KEYUP) | (ext ? KEYEVENTF_EXTENDEDKEY : 0);
    SendInput(1, &in, sizeof in);
}
static void Mouse(DWORD flags, LONG dx = 0, LONG dy = 0, DWORD data = 0) {
    INPUT in = {}; in.type = INPUT_MOUSE; in.mi.dx = dx; in.mi.dy = dy; in.mi.dwFlags = flags; in.mi.mouseData = data;
    SendInput(1, &in, sizeof in);
}

// Una tecla/botón que sigue a un estado: solo envía en los cambios.
struct Hold { bool on = false; };
static void FollowKey(Hold &h, bool want, WORD sc, bool ext = false) { if (want != h.on) { h.on = want; Key(sc, want, ext); } }
static void FollowBtn(Hold &h, bool want, DWORD down, DWORD up) { if (want != h.on) { h.on = want; Mouse(want ? down : up); } }

static float Axis(SHORT v) { float f = v / 32767.f; return f < -1 ? -1 : f; }
// zona muerta radial + curva cuadrática (precisión fina cerca del centro)
static void Stick(SHORT sx, SHORT sy, float &ox, float &oy) {
    float x = Axis(sx), y = Axis(sy), m = sqrtf(x * x + y * y);
    if (m < g_dead) { ox = oy = 0; return; }
    float k = (m - g_dead) / (1.f - g_dead); if (k > 1) k = 1;
    k = k * k / m; ox = x * k; oy = y * k;
}


// ---- Sonda del puntero: engancha GetCursorPos / SetCursorPos / ClipCursor / ShowCursor en la tabla de importaciones de cada módulo ----
// Solo con Debug=1 en c47-pad.ini. Registra (con tope) qué pide el juego, no entradas del usuario.
static bool g_debug = false; static bool g_traza = false;
static volatile LONG g_nlog = 0;
static BOOL (WINAPI *r_Get)(LPPOINT) = 0; static BOOL (WINAPI *r_Set)(int, int) = 0;
static BOOL (WINAPI *r_Clip)(const RECT *) = 0; static int (WINAPI *r_Show)(BOOL) = 0;
static void DLog(const char *fmt, ...) {
    if (!g_debug) return;
    if (InterlockedIncrement(&g_nlog) > 2000) return;
    char p[MAX_PATH]; snprintf(p, sizeof p, "%sc47-pad-sonda.log", g_dir);
    FILE *f = fopen(p, "a"); if (!f) return;
    fprintf(f, "%lu ", (unsigned long)GetTickCount()); va_list a; va_start(a, fmt); vfprintf(f, fmt, a); va_end(a); fputc('\n', f); fclose(f);
}
static void (WINAPI *r_Vp)(int, int, int, int) = 0;
static void (WINAPI *r_Ortho)(double, double, double, double, double, double) = 0;
static float g_zk = 1.5f; static bool g_in2d = false; static DWORD g_lastBox = 0; static DWORD g_lastArt = 0; static int g_trace = 0; static int g_zoom2d = 4; static bool g_zoomed = false;
static int g_vpSeen[24][4]; static int g_vpN = 0; static int g_menuMode = 1; static bool g_menuFit = true;
// Anillo de eventos de dibujo (solo con Traza=1): glViewport (valores originales y finales), glClear, glScissor. Se vuelca con la orden «volcar».
struct Ev { DWORD t; int k, a, b, c, d; };
static Ev g_ring[8192]; static volatile LONG g_ringN = 0; static bool g_traza_ring = false;
static void RingAdd(int k, int a, int b, int c, int d) { if (!g_traza_ring) return; LONG i = InterlockedIncrement(&g_ringN) - 1; Ev &e = g_ring[i & 8191]; e.t = GetTickCount(); e.k = k; e.a = a; e.b = b; e.c = c; e.d = d; }
static void RingDump() {
    char fn[MAX_PATH]; snprintf(fn, sizeof fn, "%sc47-pad-anillo.log", g_dir); FILE *f = fopen(fn, "w"); if (!f) return;
    LONG n = g_ringN; LONG from = n > 8192 ? n - 8192 : 0; DWORD t0 = g_ring[from & 8191].t;
    for (LONG i = from; i < n; ++i) { Ev &e = g_ring[i & 8191]; const char *kn = e.k == 0 ? "vp-orig" : e.k == 1 ? "vp-final" : e.k == 2 ? "clear" : e.k == 4 ? "swap-brillo" : e.k == 5 ? "swap-rva" : "scissor"; fprintf(f, "%6lu %s %d %d %d %d\n", (unsigned long)(e.t - t0), kn, e.a, e.b, e.c, e.d); }
    fclose(f);
}
static volatile LONG g_cV2 = 0, g_cV3 = 0, g_cV3v = 0; static float g_sample[6][3]; static int g_nSample = 0;
static void WINAPI h_Vp(int x, int y, int w, int h) {
    int ox = x, oy = y, ow = w, oh = h;
    if (g_trace >= 1 && g_trace < 90) { ++g_trace; DLog("T viewport(%d,%d,%d,%d)", x, y, w, h); }
    // El menú, el briefing y la lista de niveles dibujan dentro de un cuadro de 640x480 centrado en la pantalla (320,120)-(960,600):
    // se amplía ese cuadro a la altura de la pantalla (x1,5 en 1280x720), conservando el aspecto.
    if (g_menuFit && x >= 320 && y >= 120 && x + w <= 961 && y + h <= 601 && w > 0 && h > 0) {
        RECT rc; int sw = 1280, sh = 720; if (GetClipCursor(&rc) && rc.right > rc.left) { sw = rc.right; sh = rc.bottom; }
        g_lastBox = GetTickCount(); if (g_trace == 0) g_trace = 1;
        if (g_menuMode == 2) { x = 0; y = 0; w = sw; h = sh; goto listo; }
        float k = sh / 480.f, bx = (sw - 640 * k) / 2.f;
        int nx = (int)(bx + (x - 320) * k + 0.5f), ny = (int)((y - 120) * k + 0.5f);
        w = (int)(w * k + 0.5f); h = (int)(h * k + 0.5f); x = nx; y = ny;
    }
listo:
    bool seen = false; for (int i = 0; i < g_vpN; ++i) if (g_vpSeen[i][0] == ox && g_vpSeen[i][1] == oy && g_vpSeen[i][2] == ow && g_vpSeen[i][3] == oh) seen = true;
    if (!seen && g_vpN < 24) { g_vpSeen[g_vpN][0] = ox; g_vpSeen[g_vpN][1] = oy; g_vpSeen[g_vpN][2] = ow; g_vpSeen[g_vpN][3] = oh; ++g_vpN; DLog("glViewport nuevo (%d,%d,%d,%d) -> (%d,%d,%d,%d)", ox, oy, ow, oh, x, y, w, h); }
    g_in2d = (ow >= 1000);
    if (g_debug) { static DWORD lastRep = 0; DWORD n = GetTickCount(); if (n - lastRep > 2000) { lastRep = n; DLog("CUENTA v2=%ld v3=%ld v3v=%ld menu=%d art=%d muestra %g,%g,%g | %g,%g,%g | %g,%g,%g | %g,%g,%g", g_cV2, g_cV3, g_cV3v, n - g_lastBox < 200, n - g_lastArt < 200, g_sample[0][0], g_sample[0][1], g_sample[0][2], g_sample[1][0], g_sample[1][1], g_sample[1][2], g_sample[2][0], g_sample[2][1], g_sample[2][2], g_sample[3][0], g_sample[3][1], g_sample[3][2]); g_cV2 = g_cV3 = g_cV3v = 0; g_nSample = 0; } }
    RingAdd(0, ox, oy, ow, oh); RingAdd(1, x, y, w, h);
    r_Vp(x, y, w, h);
    // Capa 2D (arte del menú): la matriz de proyección se fija una vez; la sustituimos mientras el menú está activo.
    if (g_zoom2d && g_menuFit && ow >= 1000 && ox == 0 && oy == 0) {
        bool menu = GetTickCount() - g_lastBox < 200;
        if (menu != g_zoomed) {
            HMODULE gl = GetModuleHandleA("opengl32.dll");
            typedef void (WINAPI *FMode)(unsigned); typedef void (WINAPI *FId)(); typedef void (WINAPI *FGetI)(unsigned, int *);
            FMode mm = (FMode)GetProcAddress(gl, "glMatrixMode"); FId id = (FId)GetProcAddress(gl, "glLoadIdentity"); FGetI gi = (FGetI)GetProcAddress(gl, "glGetIntegerv");
            if (mm && id && gi && r_Ortho) {
                int old = 0x1700; gi(0x0BA0, &old);
                double k = g_zoom2d == 2 ? 1.0 : oh / 480.0; double cx = ow / 2.0, cy = oh / 2.0;
                mm(0x1701); id();   // GL_PROJECTION
                if (menu) r_Ortho(cx - cx / k, cx + cx / k, cy - cy / k, cy + cy / k, -1, 1); else r_Ortho(0, ow, 0, oh, -1, 1);
                mm(old); g_zoomed = menu; DLog("zoom2d %s", menu ? "activo" : "restaurado");
            }
        }
    }
}
typedef void (WINAPI *PClear)(unsigned); static PClear r_Clear = 0;
static void WINAPI h_Clear(unsigned m) { RingAdd(2, (int)m, 0, 0, 0); r_Clear(m); }
typedef BOOL (WINAPI *PSwap)(HDC); static PSwap r_Swap = 0;
static int g_paintSkip = 0;   // PaintSwap=1: no presenta el SwapBuffers que hace el manejador de WM_PAINT del renderer (presenta el búfer sin dibujar)
static BOOL WINAPI h_Swap(HDC dc) {
    void *ra = __builtin_return_address(0); HMODULE rm = GetModuleHandleA("RenderOpenGL.dll"); DWORD rva = rm ? (DWORD)((char *)ra - (char *)rm) : 0;
    bool paint = rva == 0x4D5F;   // retorno dentro del manejador de WM_PAINT (análisis estático, sin confirmar en ejecución)
    RingAdd(5, (int)rva, paint ? 1 : 0, 0, 0);
    if (paint && g_paintSkip) return TRUE;
    if (g_traza_ring) {   // brillo medio de 25 puntos del búfer trasero antes de presentar: delata fotogramas negros o a medio dibujar
        static void (WINAPI *rp)(int, int, int, int, unsigned, unsigned, void *) = 0;
        if (!rp) rp = (void (WINAPI *)(int, int, int, int, unsigned, unsigned, void *))GetProcAddress(GetModuleHandleA("opengl32.dll"), "glReadPixels");
        if (rp) { int sum = 0, n = 0; for (int j = 0; j < 5; ++j) for (int i = 0; i < 5; ++i) { unsigned char px[4] = {0, 0, 0, 0}; rp(160 + i * 240, 90 + j * 135, 1, 1, 0x1908, 0x1401, px); sum += px[0] + px[1] + px[2]; ++n; } RingAdd(4, sum / (3 * n), 0, 0, 0); }
    }
    return r_Swap(dc);
}
static double g_or[6]; static int g_orN = 0;
static void WINAPI h_Ortho(double l, double r, double b, double t, double n, double f) {
    if (g_trace >= 1 && g_trace < 90) { ++g_trace; DLog("T ortho(%g,%g,%g,%g)", l, r, b, t); }
    if (l != g_or[0] || r != g_or[1] || b != g_or[2] || t != g_or[3]) { g_or[0] = l; g_or[1] = r; g_or[2] = b; g_or[3] = t; if (g_orN++ < 12) DLog("glOrtho(%g,%g,%g,%g,%g,%g)", l, r, b, t, n, f); }
    // Capa 2D del menú (arte, textos del briefing): mismo aumento que la vista 3D, centrado en la pantalla.
    if (g_menuFit && GetTickCount() - g_lastBox < 200 && l == 0 && b == 0 && r >= 640 && t >= 360 && r / t > 1.5) {
        double k = t / 480.0, cx = r / 2, cy = t / 2;
        l = cx - cx / k; r = cx + cx / k; b = cy - cy / k; t = cy + cy / k;
    }
    r_Ortho(l, r, b, t, n, f);
}
static void (WINAPI *r_Draw)(int, int, unsigned, unsigned, const void *) = 0;
static void (WINAPI *p_Zoom)(float, float) = 0; static int g_drawN = 0;
static void WINAPI h_Draw(int w, int h, unsigned fmt, unsigned ty, const void *px) {
    bool menu = g_menuFit && GetTickCount() - g_lastBox < 200;
    if (g_drawN < 10) { ++g_drawN; DLog("glDrawPixels(%d,%d) menu=%d", w, h, (int)menu); }
    if (menu) {
        if (!p_Zoom) p_Zoom = (void (WINAPI *)(float, float))GetProcAddress(GetModuleHandleA("opengl32.dll"), "glPixelZoom");
        RECT rc; int sh = 720; if (GetClipCursor(&rc) && rc.right > rc.left) sh = rc.bottom;
        if (p_Zoom) { p_Zoom(sh / 480.f, sh / 480.f); r_Draw(w, h, fmt, ty, px); p_Zoom(1.f, 1.f); return; }
    }
    r_Draw(w, h, fmt, ty, px);
}
// --- trazas de dibujo del menú (Debug): vértices 2D, scissor y frustum mientras el menú está activo ---
static void (WINAPI *r_V2)(float, float) = 0; static void (WINAPI *r_Sc)(int, int, int, int) = 0;
static void (WINAPI *r_Fr)(double, double, double, double, double, double) = 0; static void (WINAPI *r_V3)(float, float, float) = 0;
static int g_v2N = 0, g_scN = 0, g_frN = 0, g_v3N = 0;
static void WINAPI h_V2(float x, float y) { ++g_cV2; if (GetTickCount() - g_lastBox < 200 && g_in2d && g_v2N < 120) { ++g_v2N; DLog("V2 %g,%g", x, y); } r_V2(x, y); }
static void WINAPI h_V3(float x, float y, float z) { ++g_cV3; if (g_nSample < 6) { g_sample[g_nSample][0] = x; g_sample[g_nSample][1] = y; g_sample[g_nSample][2] = z; ++g_nSample; } if (GetTickCount() - g_lastBox < 200 && g_in2d && g_v3N < 40) { ++g_v3N; DLog("V3 %g,%g,%g", x, y, z); } r_V3(x, y, z); }
static void WINAPI h_Sc(int x, int y, int w, int h) { RingAdd(3, x, y, w, h);
    if (g_menuFit && g_menuMode == 2 && x == 320 && y == 120 && w == 639 && h == 479) { RECT rc; if (GetClipCursor(&rc) && rc.right > rc.left) { x = 0; y = 0; w = rc.right; h = rc.bottom; } }
    else if (g_menuFit && g_menuMode == 1 && x >= 320 && y >= 120 && x + w <= 961 && y + h <= 601 && w > 0 && h > 0) {   // mismo cambio que el viewport, para que glClear y el recorte coincidan
        RECT rc; int sw = 1280, sh = 720; if (GetClipCursor(&rc) && rc.right > rc.left) { sw = rc.right; sh = rc.bottom; }
        float k = sh / 480.f, bx = (sw - 640 * k) / 2.f;
        int nx = (int)(bx + (x - 320) * k + 0.5f), ny = (int)((y - 120) * k + 0.5f);
        w = (int)(w * k + 0.5f); h = (int)(h * k + 0.5f); x = nx; y = ny;
    }
    if (GetTickCount() - g_lastBox < 200 && g_scN < 40) { ++g_scN; DLog("scissor %d,%d,%d,%d", x, y, w, h); } r_Sc(x, y, w, h); }
static void WINAPI h_Fr(double l, double r, double b, double t, double n, double f) { if (g_frN < 40) { ++g_frN; DLog("frustum %g,%g,%g,%g n=%g f=%g", l, r, b, t, n, f); } r_Fr(l, r, b, t, n, f); }
static void (WINAPI *r_Mu)(const float *) = 0; static void (WINAPI *r_GetI)(unsigned, int *) = 0; static int g_muN = 0;
static void WINAPI h_Mu(const float *m) {
    bool menu = GetTickCount() - g_lastBox < 200;
    if (menu) {
        if (!r_GetI) r_GetI = (void (WINAPI *)(unsigned, int *))GetProcAddress(GetModuleHandleA("opengl32.dll"), "glGetIntegerv");
        int mode = 0; if (r_GetI) r_GetI(0x0BA0, &mode);
        if (g_muN < 40) { ++g_muN; DLog("MultMatrix modo=%x [%g %g %g %g | %g %g %g %g | %g %g %g %g | %g %g %g %g]", mode, m[0], m[1], m[2], m[3], m[4], m[5], m[6], m[7], m[8], m[9], m[10], m[11], m[12], m[13], m[14], m[15]); }
        if (g_zoom2d == 3 && mode == 0x1701 && m[15] == 1.f && m[11] == 0.f) {   // proyección ortográfica del juego: ampliar la capa 2D
            float k = 1.5f, z[16] = {k, 0, 0, 0, 0, k, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1}; r_Mu(z);
        }
    }
    r_Mu(m);
}
static void (WINAPI *r_Tr)(float, float, float) = 0; static void (WINAPI *r_Sca)(float, float, float) = 0;
static void (WINAPI *r_DE)(unsigned, int, unsigned, const void *) = 0; static void (WINAPI *r_LI)() = 0; static void (WINAPI *r_MM)(unsigned) = 0;
static int g_trN = 0, g_scaN = 0, g_deN = 0;
static void WINAPI h_Tr(float x, float y, float z) { if (GetTickCount() - g_lastBox < 200 && g_trN < 60) { ++g_trN; DLog("translate %g,%g,%g", x, y, z); } r_Tr(x, y, z); }
static void WINAPI h_Sca(float x, float y, float z) { if (GetTickCount() - g_lastBox < 200 && g_scaN < 60) { ++g_scaN; DLog("scale %g,%g,%g", x, y, z); } r_Sca(x, y, z); }
static void WINAPI h_DE(unsigned mode, int n, unsigned ty, const void *ix) { if (GetTickCount() - g_lastBox < 200 && g_deN < 40) { ++g_deN; DLog("drawElements modo=%x n=%d", mode, n); } r_DE(mode, n, ty, ix); }
static void WINAPI h_MM(unsigned m) { if (GetTickCount() - g_lastBox < 200 && g_deN < 40) DLog("matrixMode %x", m); r_MM(m); }
static void (WINAPI *r_V3v)(const float *) = 0; static int g_v3vN = 0;
static int g_pq = 0; static DWORD g_pLast = 0; static float g_px = 0, g_py = 0;
static void WINAPI h_V3v(const float *v) { ++g_cV3v; if (g_nSample < 6 && g_in2d) { memcpy(g_sample[g_nSample], v, 12); ++g_nSample; }
    // Pantallas que no usan la caja 4:3 (Opciones en partida): se reconocen por el arte de fondo 4:3 (esquina ±12,4 × ±9,3 a z=-60)
    if (g_in2d && v[2] < -50.f && v[2] > -130.f) {   // esquina del arte de fondo 4:3: |x|=0,2073·|z|, |y|=0,1553·|z| (z=-60 en el menú, -120 en Opciones); tolerancia estrecha para no confundirlo con 3D
        float az = -v[2], rx = fabsf(v[0]) / az, ry = fabsf(v[1]) / az;
        if (rx > 0.2025f && rx < 0.2085f && ry > 0.1545f && ry < 0.1565f && (fabsf(az - 60.f) < 1.f || fabsf(az - 120.f) < 1.f)) g_lastArt = GetTickCount();
    }
    bool menu = GetTickCount() - g_lastBox < 200 || GetTickCount() - g_lastArt < 200;
    if (menu && g_in2d && g_debug && v[2] > -12.f && v[2] < -10.f) {   // quad del puntero (z=-11): su primer vértice da la posición
        if ((g_pq++ & 3) == 0 && (fabsf(v[0] - g_px) > 0.005f || fabsf(v[1] - g_py) > 0.005f) && GetTickCount() - g_pLast > 150) { g_px = v[0]; g_py = v[1]; g_pLast = GetTickCount(); DLog("PUNTERO %.4f %.4f", v[0], v[1]); }
    }
    if (menu && g_in2d && g_v3vN < 80) { ++g_v3vN; DLog("V3v2d %g,%g,%g", v[0], v[1], v[2]); }
    if (menu && g_zoom2d == 4 && g_in2d) { RECT rc; if (GetClipCursor(&rc) && rc.bottom > 0) g_zk = rc.bottom / 480.f; float k = g_zk, w[3] = {v[0] * k, v[1] * k, v[2]}; r_V3v(w); return; }
    r_V3v(v);
}
static POINT g_lastGet = {-99999, -99999};
static BOOL WINAPI h_Get(LPPOINT pt) {
    BOOL r = r_Get(pt);
    if (r && pt && (pt->x != g_lastGet.x || pt->y != g_lastGet.y)) { g_lastGet = *pt; DLog("GetCursorPos -> %ld,%ld", pt->x, pt->y); }
    return r;
}
static BOOL WINAPI h_Set(int x, int y) { DLog("SetCursorPos(%d,%d)", x, y); return r_Set(x, y); }
static BOOL WINAPI h_Clip(const RECT *r) {
    if (r) DLog("ClipCursor(%ld,%ld,%ld,%ld)", r->left, r->top, r->right, r->bottom); else DLog("ClipCursor(NULL)");
    return r_Clip(r);
}
static int WINAPI h_Show(BOOL s) { DLog("ShowCursor(%d)", (int)s); return r_Show(s); }

static void PatchModule(HMODULE m, const char *name) {
    BYTE *b = (BYTE *)m; IMAGE_DOS_HEADER *dh = (IMAGE_DOS_HEADER *)b; if (dh->e_magic != IMAGE_DOS_SIGNATURE) return;
    IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)(b + dh->e_lfanew);
    DWORD rva = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT].VirtualAddress; if (!rva) return;
    for (IMAGE_IMPORT_DESCRIPTOR *d = (IMAGE_IMPORT_DESCRIPTOR *)(b + rva); d->Name; ++d) {
        bool gl = _stricmp((char *)(b + d->Name), "OPENGL32.dll") == 0; bool gd = _stricmp((char *)(b + d->Name), "GDI32.dll") == 0;
        if (!gl && !gd && _stricmp((char *)(b + d->Name), "USER32.dll") != 0) continue;
        IMAGE_THUNK_DATA *ot = (IMAGE_THUNK_DATA *)(b + (d->OriginalFirstThunk ? d->OriginalFirstThunk : d->FirstThunk));
        IMAGE_THUNK_DATA *ft = (IMAGE_THUNK_DATA *)(b + d->FirstThunk);
        for (; ot->u1.AddressOfData; ++ot, ++ft) {
            if (IMAGE_SNAP_BY_ORDINAL(ot->u1.Ordinal)) continue;
            const char *fn = (const char *)((IMAGE_IMPORT_BY_NAME *)(b + ot->u1.AddressOfData))->Name;
            void *nw = 0; void **keep = 0;
            if (gl) {
                if (!strcmp(fn, "glViewport")) { nw = (void *)h_Vp; keep = (void **)&r_Vp; }
                else if ((g_traza || g_debug) && !strcmp(fn, "glVertex2f")) { nw = (void *)h_V2; keep = (void **)&r_V2; }
                else if ((g_traza || g_debug) && !strcmp(fn, "glVertex3f")) { nw = (void *)h_V3; keep = (void **)&r_V3; }
                else if (!strcmp(fn, "glScissor")) { nw = (void *)h_Sc; keep = (void **)&r_Sc; }
                else if (g_traza && !strcmp(fn, "glFrustum")) { nw = (void *)h_Fr; keep = (void **)&r_Fr; }
                else if (g_traza && !strcmp(fn, "glTranslatef")) { nw = (void *)h_Tr; keep = (void **)&r_Tr; }
                else if (g_traza && !strcmp(fn, "glScalef")) { nw = (void *)h_Sca; keep = (void **)&r_Sca; }
                else if (g_traza && !strcmp(fn, "glDrawElements")) { nw = (void *)h_DE; keep = (void **)&r_DE; }
                else if (g_traza && !strcmp(fn, "glMatrixMode")) { nw = (void *)h_MM; keep = (void **)&r_MM; }
                else if (!strcmp(fn, "glVertex3fv")) { nw = (void *)h_V3v; keep = (void **)&r_V3v; }
                else if (g_traza && !strcmp(fn, "glMultMatrixf")) { nw = (void *)h_Mu; keep = (void **)&r_Mu; }
                else if (g_traza && !strcmp(fn, "glDrawPixels")) { nw = (void *)h_Draw; keep = (void **)&r_Draw; }
                else if (g_traza_ring && !strcmp(fn, "glClear")) { nw = (void *)h_Clear; keep = (void **)&r_Clear; }
                else if (!strcmp(fn, "glOrtho")) { nw = (void *)h_Ortho; keep = (void **)&r_Ortho; }
            } else if (gd) { if ((g_traza_ring || g_paintSkip) && !strcmp(fn, "SwapBuffers")) { nw = (void *)h_Swap; keep = (void **)&r_Swap; } }
            else if (!strcmp(fn, "GetCursorPos")) { nw = (void *)h_Get; keep = (void **)&r_Get; }
            else if (!strcmp(fn, "SetCursorPos")) { nw = (void *)h_Set; keep = (void **)&r_Set; }
            else if (!strcmp(fn, "ClipCursor")) { nw = (void *)h_Clip; keep = (void **)&r_Clip; }
            else if (!strcmp(fn, "ShowCursor")) { nw = (void *)h_Show; keep = (void **)&r_Show; }
            if (!nw || (void *)ft->u1.Function == nw) continue;
            DWORD old; if (!VirtualProtect(&ft->u1.Function, sizeof(void *), PAGE_READWRITE, &old)) continue;
            if (!*keep) *keep = (void *)ft->u1.Function;
            ft->u1.Function = (ULONG_PTR)nw; VirtualProtect(&ft->u1.Function, sizeof(void *), old, &old);
            DLog("enganchado %s en %s", fn, name);
        }
    }
}
static DWORD WINAPI Probe(LPVOID) {
    HMODULE self = 0; GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT, (LPCSTR)&Probe, &self);
    for (int i = 0; i < 240; ++i) {   // 2 minutos: los módulos del juego se cargan por etapas
        HANDLE sn = CreateToolhelp32Snapshot(TH32CS_SNAPMODULE, GetCurrentProcessId());
        if (sn != INVALID_HANDLE_VALUE) {
            MODULEENTRY32 me; me.dwSize = sizeof me;
            for (BOOL ok = Module32First(sn, &me); ok; ok = Module32Next(sn, &me)) {
                if (me.hModule == self) continue;
                char *base = strrchr(me.szModule, '\\'); (void)base;
                PatchModule(me.hModule, me.szModule);
            }
            CloseHandle(sn);
        }
        Sleep(500);
    }
    return 0;
}


// Solo Debug=1: lee órdenes de prueba de scripts/c47-pad-orden.txt ("mover x y", "clic", "tecla sc") para probar sin mando.
static DWORD WINAPI Orders(LPVOID) {
    char p[MAX_PATH]; snprintf(p, sizeof p, "%sc47-pad-orden.txt", g_dir);
    for (;;) {
        Sleep(300);
        FILE *f = fopen(p, "r"); if (!f) continue;
        char line[128]; char buf[16][128]; int n = 0;
        while (n < 16 && fgets(line, sizeof line, f)) snprintf(buf[n++], 128, "%s", line);
        fclose(f); remove(p);
        for (int i = 0; i < n; ++i) {
            int a = 0, b = 0;
            if (sscanf(buf[i], "mover %d %d", &a, &b) == 2) { SetCursorPos(a, b); DLog("orden mover %d,%d", a, b); }
            else if (sscanf(buf[i], "rel %d %d", &a, &b) == 2) { for (int k = 0; k < 40; ++k) { Mouse(MOUSEEVENTF_MOVE, a / 40, b / 40); Sleep(10); } DLog("orden rel %d,%d", a, b); }
            else if (!strncmp(buf[i], "volcar", 6)) { RingDump(); DLog("orden volcar"); }
            else if (!strncmp(buf[i], "clic", 4)) { Mouse(MOUSEEVENTF_LEFTDOWN); Sleep(80); Mouse(MOUSEEVENTF_LEFTUP); DLog("orden clic"); }
            else if (sscanf(buf[i], "teclaex %d", &a) == 1) { Key((WORD)a, true, true); Sleep(60); Key((WORD)a, false, true); DLog("orden teclaex %d", a); }
            else if (sscanf(buf[i], "tecla %d", &a) == 1) { Key((WORD)a, true); Sleep(60); Key((WORD)a, false); DLog("orden tecla %d", a); }
            Sleep(250);
        }
    }
}

static DWORD WINAPI Loop(LPVOID) {
    HMODULE x = 0; const char *names[] = {"xinput1_4.dll", "xinput1_3.dll", "xinput9_1_0.dll"};
    for (int tries = 0; tries < 200 && !x; ++tries) {
        for (auto n : names) if ((x = LoadLibraryA(n))) { Log("c47-pad: cargado %s", n); break; }
        if (!x) Sleep(500);
    }
    if (!x) { Log("c47-pad: no hay XInput"); return 0; }
    g_get = (GetStateFn)GetProcAddress(x, "XInputGetState");
    if (!g_get) return 0;
    Hold wK, aK, sK, dK, eK, spK, rK, qK, shK, tK, bK, mK, zK, xK, escK, entK, upK, dnK, ltK, rtK, lbL, aL, xL;
    WORD prev = 0; bool connected = false; DWORD lastWheelAt = 0;
    for (;;) {
        XState st = {};
        if (g_get(0, &st) != 0) { if (connected) { connected = false; } Sleep(250); continue; }
        if (!connected) { connected = true; Log("c47-pad: mando detectado"); }
        { static WORD lb = 0xFFFF; static int budget = 300;   // Debug: cambios de botones (máscara) y sticks gruesos, con tope propio
          int qx = st.g.lx / 12000, qy = st.g.ly / 12000; static int lqx = 0, lqy = 0;
          if (g_debug && budget > 0 && (st.g.b != lb || qx != lqx || qy != lqy)) { --budget; DLog("mando b=%x lx=%d ly=%d lt=%d rt=%d", st.g.b, st.g.lx, st.g.ly, st.g.lt, st.g.rt); lb = st.g.b; lqx = qx; lqy = qy; } }
        const XPad &p = st.g; auto B = [&](WORD m) { return (p.b & m) != 0; };
        // Modo automático: hay menú mientras el juego dibuja la caja 4:3 de interfaz (menús, briefing, portátil, opciones);
        // en cinemáticas y en partida, modo partida. Back/Ver = Esc (salta cinemáticas, abre Opciones en partida).
        if (g_menuFit) {
            bool m = GetTickCount() - g_lastBox < 400 || GetTickCount() - g_lastArt < 400;
            if (m != g_menu) { g_menu = m; if (g_menu) { FollowKey(wK, false, 0x11); FollowKey(aK, false, 0x1E); FollowKey(sK, false, 0x1F); FollowKey(dK, false, 0x20); } Log("c47-pad: modo %s", g_menu ? "menu" : "partida"); }
        } else if (B(0x20) && !(prev & 0x20)) { g_menu = !g_menu; Log("c47-pad: modo %s", g_menu ? "menu" : "partida"); }
        float lx, ly, rx, ry; Stick(p.lx, p.ly, lx, ly); Stick(p.rx, p.ry, rx, ry);
        if (g_menu) {
            // cursor: cualquiera de los dos sticks
            float cx = lx + rx, cy = ly + ry;
            // El juego recentra el cursor en (640,360) tras cada movimiento y toma la diferencia (visto con la sonda):
            // solo vale el movimiento relativo; la ganancia del puntero es del juego, de ahí CursorSpeed alto.
            LONG dx = (LONG)lroundf(cx * g_cursor), dy = (LONG)lroundf(-cy * g_cursor);
            if (dx || dy) Mouse(MOUSEEVENTF_MOVE, dx, dy);
            FollowBtn(aL, p.rt > 128, MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP);   // RT = clic (el cursor es opcional)
            FollowBtn(xL, B(0x4000), MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP);
            FollowKey(escK, B(0x2000) || B(0x10) || (g_menuFit && B(0x20)), 0x01);
            FollowKey(upK, B(0x1), 0x48, true); FollowKey(dnK, B(0x2), 0x50, true);
            FollowKey(zK, B(0x4), 0x4B, true); FollowKey(xK, B(0x8), 0x4D, true);
            FollowKey(entK, B(0x1000) || B(0x8000), 0x1C);   // A / Y = Intro: acepta (probado: Abajo + Intro recorren perfil, nivel y briefing)
        } else {
            FollowKey(wK, ly > 0.25f, 0x11); FollowKey(sK, ly < -0.25f, 0x1F);
            FollowKey(aK, lx < -0.25f, 0x1E); FollowKey(dK, lx > 0.25f, 0x20);
            LONG dx = (LONG)lroundf(rx * g_look), dy = (LONG)lroundf(-ry * g_look);
            if (dx || dy) Mouse(MOUSEEVENTF_MOVE, dx, dy);
            FollowBtn(rtK, p.rt > 100, MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP);
            FollowBtn(lbL, p.lt > 100, MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP);   // LT = botón derecho (apuntar)
            FollowKey(eK, B(0x1000), 0x12); FollowKey(spK, B(0x2000), 0x39);
            FollowKey(rK, B(0x4000), 0x13); FollowKey(qK, B(0x8000), 0x10);
            FollowKey(shK, B(0x100), 0x2A);   // LB = andar FollowKey(tK, B(0x200), 0x14);
            FollowKey(bK, B(0x40), 0x30); FollowKey(mK, B(0x80), 0x32);
            FollowKey(zK, B(0x4), 0x2C); FollowKey(xK, B(0x8), 0x2D);
            FollowKey(escK, B(0x10) || (g_menuFit && B(0x20)), 0x01);   // Start / Back = Esc
            DWORD now = GetTickCount();
            if ((B(0x1) && !(prev & 0x1)) || (B(0x2) && !(prev & 0x2))) { if (now - lastWheelAt > 120) { Mouse(MOUSEEVENTF_WHEEL, 0, 0, B(0x1) ? WHEEL_DELTA : (DWORD)-WHEEL_DELTA); lastWheelAt = now; } }
            FollowKey(upK, false, 0x48, true); FollowKey(dnK, false, 0x50, true); FollowKey(entK, false, 0x1C);
        }
        prev = p.b; Sleep(8);
    }
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD why, LPVOID) {
    if (why == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(h);
        char p[MAX_PATH]; GetModuleFileNameA(h, p, MAX_PATH);
        char *s = strrchr(p, '\\'); if (s) s[1] = 0; snprintf(g_dir, sizeof g_dir, "%s", p);
        char ini[MAX_PATH]; snprintf(ini, sizeof ini, "%sc47-pad.ini", g_dir);
        if (GetPrivateProfileIntA("PAD", "Enabled", 1, ini) == 0) return TRUE;
        g_look = GetPrivateProfileIntA("PAD", "LookSpeed", 14, ini);
        g_cursor = GetPrivateProfileIntA("PAD", "CursorSpeed", 25, ini);
        g_dead = GetPrivateProfileIntA("PAD", "DeadzonePercent", 22, ini) / 100.f;
        g_debug = GetPrivateProfileIntA("PAD", "Debug", 0, ini) != 0;
        g_traza = GetPrivateProfileIntA("PAD", "Traza", 0, ini) != 0; g_traza_ring = GetPrivateProfileIntA("PAD", "Anillo", 0, ini) != 0; g_paintSkip = GetPrivateProfileIntA("PAD", "PaintSwap", 0, ini);
        g_menuMode = GetPrivateProfileIntA("PAD", "MenuFit", 1, ini); g_menuFit = g_menuMode != 0;
        g_zoom2d = GetPrivateProfileIntA("PAD", "Zoom2D", 4, ini);
        if (g_debug || g_menuFit || g_traza_ring || g_paintSkip) CreateThread(0, 0, Probe, 0, 0, 0);
        if (g_debug) CreateThread(0, 0, Orders, 0, 0, 0);
        CreateThread(0, 0, Loop, 0, 0, 0);
    }
    return TRUE;
}
