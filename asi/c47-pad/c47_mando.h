// c47_mando.h — «¿qué hace cada botón?»: dibujo de un mando con lo que hace cada botón EN PARTIDA (se incluye desde c47_pad.cpp después de c47_doble.h).
//   Pausa y página «Controller»: X lo abre, cualquier botón lo cierra; la primera vez que se entra en «Controller» se abre solo.
//   En partida: mantener LB + Back (el juego sigue). LB + Start sigue siendo Mayús + Esc (reiniciar misión).
// Las teclas de cada botón son las de la rama «partida» de Loop; la acción sale de Hitman.cfg (tecla -> acción), así que sigue siendo cierto si se
// reasigna algo en «Controller». El dibujo es propio: se calcula una vez en una textura y luego es un solo cuadrado. Ini: AyudaMando=1 (0 = no).
#pragma once
namespace mando {
static int modo = 1; static volatile LONG abierto = 0, mantenido = 0;
static const float FONDO[3] = {.035f, .037f, .04f}, CLARO[3] = {.87f, .88f, .87f}, GRISM[3] = {.55f, .57f, .57f}, ROJO[3] = {.80f, .15f, .12f};

// ---- Qué hace cada tecla ----
static const struct { const char *id; const wchar_t *txt; } ACC[] = {
    {"FireWeapon", L"Disparar / usar objeto"}, {"ShowMap", L"Mapa"}, {"ShowLaptop", L"Port\u00e1til"}, {"ShowStatus", L"Estado de la misi\u00f3n"}, {"ToggleMouseControl", L"Modo de c\u00e1mara"}, {"DropItemInHand", L"Soltar objeto"},
    {"Binoculars", L"Prism\u00e1ticos"}, {"ReloadWeapon", L"Recargar"}, {"ToggleWeaponMode", L"Modo de disparo"}, {"Run", L"Correr (mantener)"}, {"LeanOutLeft", L"Asomarse a la izquierda"}, {"LeanOutRight", L"Asomarse a la derecha"},
    {"DoAction", L"Acci\u00f3n"}, {"SelectNext2", L"Objeto siguiente"}, {"SelectPrev2", L"Objeto anterior"}, {"EmptyHands", L"Guardar el arma"}, {"Sneak", L"Sigilo (poner / quitar)"},
    {"WalkForward", L"Andar"}, {"WalkBackWard", L"Atr\u00e1s"}, {"WalkLeft", L"Paso a la izquierda"}, {"WalkRight", L"Paso a la derecha"}, {"TurnLeft", L"Girar a la izquierda"}, {"TurnRight", L"Girar a la derecha"}};
enum { T_A, T_B, T_X, T_Y, T_LB, T_RB, T_RT, T_L3, T_R3, T_UP, T_DN, T_LF, T_RG, NT };
static const struct { int sc; const char *fab; } TEC[NT] = {{18, "DoAction"}, {57, "Sneak"}, {19, "ReloadWeapon"}, {16, "EmptyHands"}, {42, "Run"}, {20, "ToggleWeaponMode"}, {356, "FireWeapon"}, {48, "Binoculars"}, {50, "ShowMap"},
    {35, "SelectPrev2"}, {33, "SelectNext2"}, {44, "LeanOutLeft"}, {45, "LeanOutRight"}};   // de fábrica, por si no se puede leer Hitman.cfg
static const wchar_t *hace[NT];
static const wchar_t *Texto(const char *id) { for (auto &a : ACC) if (!strcmp(a.id, id)) return a.txt; return L"\u2014"; }
static void Lee(const char *cfg) {   // <Mapping Action="Run"> <Key SCode="42"/> … </Mapping>
    for (int i = 0; i < NT; ++i) hace[i] = Texto(TEC[i].fab);
    FILE *f = fopen(cfg, "rb"); if (!f) return;
    static char b[32768]; size_t n = fread(b, 1, sizeof b - 1, f); fclose(f); b[n] = 0; if (!strstr(b, "<Mapping")) return;
    for (int i = 0; i < NT; ++i) hace[i] = L"\u2014";
    for (char *p = strstr(b, "<Mapping"); p;) {
        char *s = strstr(p + 8, "<Mapping"), id[40] = "", *a = strstr(p, "Action=\""); if (a) { a += 8; int j = 0; while (*a && *a != '"' && j < 39) id[j++] = *a++; id[j] = 0; }
        for (char *q = strstr(p, "SCode=\""); q && (!s || q < s); q = strstr(q + 7, "SCode=\"")) { int sc = atoi(q + 7); for (int i = 0; i < NT; ++i) if (TEC[i].sc == sc) hace[i] = Texto(id); }
        p = s;
    }
}

// ---- Trazo suave sobre un lienzo de 1280x720 lógicos ----
static BYTE *px = 0; static int W = 0, H = 0; static float k = 1, X0 = 0;
static void Punto(int x, int y, const float *c, float a) {   // color sobre color, alfa sin multiplicar
    if (x < 0 || y < 0 || x >= W || y >= H || a <= .004f) return;
    BYTE *p = px + 4 * (y * W + x); float d = p[3] / 255.f, s = a + d * (1 - a); for (int i = 0; i < 3; ++i) p[i] = (BYTE)(255 * (c[i] * a + p[i] / 255.f * d * (1 - a)) / s + .5f); p[3] = (BYTE)(255 * s + .5f);
}
static float DSeg(float x, float y, const float *a, const float *b) { float ux = b[0] - a[0], uy = b[1] - a[1], l = ux * ux + uy * uy, t = l > 0 ? ((x - a[0]) * ux + (y - a[1]) * uy) / l : 0; t = t < 0 ? 0 : t > 1 ? 1 : t; float dx = x - a[0] - t * ux, dy = y - a[1] - t * uy; return sqrtf(dx * dx + dy * dy); }
static void Linea(const float (*v)[2], int n, float g, const float *c, float a, bool cerrada = false, const float *rell = 0, float ra = 0) {   // polilínea en lógicas; relleno opcional
    static float q[400][2]; if (n > 398) return; float x0 = 1e9f, y0 = 1e9f, x1 = -1e9f, y1 = -1e9f;
    for (int i = 0; i < n; ++i) { q[i][0] = v[i][0] * k + X0; q[i][1] = v[i][1] * k; if (q[i][0] < x0) x0 = q[i][0]; if (q[i][0] > x1) x1 = q[i][0]; if (q[i][1] < y0) y0 = q[i][1]; if (q[i][1] > y1) y1 = q[i][1]; }
    if (cerrada) { q[n][0] = q[0][0]; q[n][1] = q[0][1]; ++n; }
    const float r = g * k * .5f; for (int y = (int)(y0 - r - 1); y <= (int)(y1 + r + 1); ++y) for (int x = (int)(x0 - r - 1); x <= (int)(x1 + r + 1); ++x) {
        float cx = x + .5f, cy = y + .5f, d = 1e9f; bool den = false;
        for (int i = 0; i + 1 < n; ++i) { float e = DSeg(cx, cy, q[i], q[i + 1]); if (e < d) d = e; if (rell && (q[i][1] > cy) != (q[i + 1][1] > cy) && cx < (q[i + 1][0] - q[i][0]) * (cy - q[i][1]) / (q[i + 1][1] - q[i][1]) + q[i][0]) den = !den; }
        if (rell) { float s = den ? .5f + d : .5f - d; Punto(x, y, rell, ra * (s < 0 ? 0 : s > 1 ? 1 : s)); }
        float s = r + .5f - d; Punto(x, y, c, a * (s < 0 ? 0 : s > 1 ? 1 : s)); }
}
static void Seg(float a, float b, float c, float d, float g, const float *col, float al) { const float v[2][2] = {{a, b}, {c, d}}; Linea(v, 2, g, col, al); }
static void Circ(float x, float y, float r, float g, const float *c, float a, const float *rell = 0, float ra = 0) { float v[48][2]; for (int i = 0; i < 48; ++i) { v[i][0] = x + r * cosf(i * .1308997f); v[i][1] = y + r * sinf(i * .1308997f); } Linea(v, 48, g, c, a, true, rell, ra); }
static void Curva(const float (*p)[2], int n, float g, const float *c, float a, const float *rell, float ra) {   // Catmull-Rom cerrada por n puntos
    static float v[320][2]; int m = 0; for (int i = 0; i < n; ++i) for (int j = 0; j < 8 && m < 320; ++j, ++m) { const float t = j / 8.f, *A = p[(i + n - 1) % n], *B = p[i], *C = p[(i + 1) % n], *D = p[(i + 2) % n];
        for (int e = 0; e < 2; ++e) v[m][e] = .5f * (2 * B[e] + (C[e] - A[e]) * t + (2 * A[e] - 5 * B[e] + 4 * C[e] - D[e]) * t * t + (3 * B[e] - A[e] - 3 * C[e] + D[e]) * t * t * t); }
    Linea(v, m, g, c, a, true, rell, ra);
}
static HDC dc = 0; static HFONT f[4];   // 0 rótulo de botón, 1 acción, 2 título, 3 nota
static void Escribe(int t, float x, float y, int al, COLORREF col, const wchar_t *s) {   // al: 0 izquierda, 1 centro, 2 derecha; y = centro
    SelectObject(dc, f[t]); SetTextColor(dc, col); SIZE z = {}; int n = lstrlenW(s); GetTextExtentPoint32W(dc, s, n, &z); TextOutW(dc, (int)(x * k + X0 - (al == 1 ? z.cx / 2.f : al == 2 ? (float)z.cx : 0) + .5f), (int)(y * k - z.cy / 2.f + .5f), s, n);
}
#define M_CLARO RGB(255, 0, 0)
#define M_GRIS RGB(0, 255, 0)
static void Fila(bool der, float y, const wchar_t *b, const wchar_t *s) {   // [LB] Correr   /   Correr [LB]
    const float w = 21 + 8.f * lstrlenW(b), x = der ? 900 : 380 - w; if (lstrlenW(b) == 1) Circ(x + w / 2, y, 13, 1.4f, CLARO, .85f);
    else { const float r = 5, v[8][2] = {{x + r, y - 12}, {x + w - r, y - 12}, {x + w, y - 12 + r}, {x + w, y + 12 - r}, {x + w - r, y + 12}, {x + r, y + 12}, {x, y + 12 - r}, {x, y - 12 + r}}; Linea(v, 8, 1.4f, CLARO, .85f, true); }
    Escribe(0, x + w / 2, y, 1, M_CLARO, b); Escribe(1, der ? x + w + 12 : x - 12, y, der ? 0 : 2, M_CLARO, s);
}
static void Pinta(bool menu) {
    for (int i = 0; i < W * H; ++i) { px[4 * i] = (BYTE)(255 * FONDO[0]); px[4 * i + 1] = (BYTE)(255 * FONDO[1]); px[4 * i + 2] = (BYTE)(255 * FONDO[2]); px[4 * i + 3] = menu ? 240 : 200; }
    BITMAPINFO bi = {}; bi.bmiHeader.biSize = sizeof bi.bmiHeader; bi.bmiHeader.biWidth = W; bi.bmiHeader.biHeight = -H; bi.bmiHeader.biPlanes = 1; bi.bmiHeader.biBitCount = 32; void *tx = 0;
    dc = CreateCompatibleDC(0); HBITMAP bm = dc ? CreateDIBSection(dc, &bi, DIB_RGB_COLORS, &tx, 0, 0) : 0; if (!bm) { if (dc) DeleteDC(dc); return; }
    HGDIOBJ vb = SelectObject(dc, bm); static const struct { int t, p, c; } ft[4] = {{13, FW_BOLD, 0}, {22, FW_NORMAL, 1}, {30, FW_NORMAL, 1}, {16, FW_NORMAL, 1}};
    for (int i = 0; i < 4; ++i) f[i] = CreateFontW(-(int)(ft[i].t * k + .5f), 0, 0, 0, ft[i].p, i == 3, 0, 0, DEFAULT_CHARSET, OUT_TT_PRECIS, CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY, (ft[i].c ? FF_ROMAN : FF_SWISS) | VARIABLE_PITCH, ft[i].c ? L"Times New Roman" : L"Arial");
    HGDIOBJ vf = SelectObject(dc, f[0]); SetBkMode(dc, TRANSPARENT);

    // Cuerpo: media silueta y su espejo
    const float cx = 640, cy = 350; static const float M[][2] = {{0, -104}, {62, -104}, {108, -112}, {158, -104}, {200, -76}, {226, -14}, {246, 62}, {254, 122}, {240, 166}, {206, 174}, {172, 144}, {136, 100}, {92, 84}, {0, 84}}; enum { N = sizeof M / sizeof M[0] };
    float s[2 * N][2]; int n = 0; for (int i = 0; i < N; ++i, ++n) { s[n][0] = cx + M[i][0]; s[n][1] = cy + M[i][1]; } for (int i = N - 2; i > 0; --i, ++n) { s[n][0] = cx - M[i][0]; s[n][1] = cy + M[i][1]; }
    static const float CUERPO[3] = {.10f, .105f, .11f}, HUECO[3] = {.055f, .058f, .062f};
    for (int l = -1; l <= 1; l += 2) {   // gatillos y botones superiores, detrás del cuerpo
        const float g[8][2] = {{cx + l * 112, cy - 124}, {cx + l * 116, cy - 158}, {cx + l * 132, cy - 176}, {cx + l * 156, cy - 174}, {cx + l * 174, cy - 156}, {cx + l * 184, cy - 118}, {cx + l * 160, cy - 118}, {cx + l * 136, cy - 122}}; Curva(g, 8, 1.6f, CLARO, .8f, CUERPO, 1);
        const float b[8][2] = {{cx + l * 70, cy - 108}, {cx + l * 78, cy - 126}, {cx + l * 112, cy - 134}, {cx + l * 160, cy - 126}, {cx + l * 200, cy - 98}, {cx + l * 204, cy - 78}, {cx + l * 160, cy - 96}, {cx + l * 110, cy - 104}}; Curva(b, 8, 1.6f, CLARO, .8f, CUERPO, 1);
    }
    Curva(s, n, 2.f, CLARO, .9f, CUERPO, 1);
    for (int i = 0; i < 2; ++i) { const float x = i ? cx + 62 : cx - 125, y = i ? cy + 30 : cy - 40; Circ(x, y, 35, 1.5f, CLARO, .8f, HUECO, 1); Circ(x, y, 24, 1.3f, CLARO, .55f, CUERPO, 1); }
    { const float x = cx - 62, y = cy + 30, a = 10, b = 30, v[12][2] = {{x - a, y - b}, {x + a, y - b}, {x + a, y - a}, {x + b, y - a}, {x + b, y + a}, {x + a, y + a}, {x + a, y + b}, {x - a, y + b}, {x - a, y + a}, {x - b, y + a}, {x - b, y - a}, {x - a, y - a}}; Circ(x, y, 38, 1.2f, CLARO, .35f, HUECO, 1); Linea(v, 12, 1.5f, CLARO, .8f, true, CUERPO, 1); }
    static const struct { float x, y; const wchar_t *t; } ab[4] = {{0, 34, L"A"}, {34, 0, L"B"}, {-34, 0, L"X"}, {0, -34, L"Y"}}; for (auto &b : ab) { Circ(cx + 125 + b.x, cy - 40 + b.y, 16, 1.5f, CLARO, .85f, HUECO, 1); Escribe(0, cx + 125 + b.x, cy - 40 + b.y, 1, M_CLARO, b.t); }
    Circ(cx - 34, cy - 40, 8, 1.4f, CLARO, .8f, HUECO, 1); Circ(cx + 34, cy - 40, 8, 1.4f, CLARO, .8f, HUECO, 1); Circ(cx, cy - 74, 14, 1.4f, CLARO, .45f, HUECO, 1);

    // Guías
    const float *G = GRISM; const float ga = .75f, gg = 1.1f;
    for (int l = -1; l <= 1; l += 2) {
        const float a[3][2] = {{cx + l * 248, 178}, {cx + l * 200, 178}, {cx + l * 170, 192}}; Linea(a, 3, gg, G, ga);
        const float b[3][2] = {{cx + l * 248, 226}, {cx + l * 215, 226}, {cx + l * 190, 246}}; Linea(b, 3, gg, G, ga);
        const float c[3][2] = {{cx + l * 34, cy - 50}, {cx + l * 34, 166}, {cx, 150}}; Linea(c, 3, gg, G, ga);
        const float d[3][2] = {{cx + l * 62, cy + 69}, {cx + l * 62, 560}, {cx + l * 236, 560}}; Linea(d, 3, gg, G, ga); Seg(cx + l * 236, 542, cx + l * 236, 578, gg, G, ga); Seg(cx + l * 236, 542, cx + l * 248, 542, gg, G, ga); Seg(cx + l * 236, 578, cx + l * 248, 578, gg, G, ga);
    }
    Seg(cx - 248, 292, cx - 236, 292, gg, G, ga); Seg(cx - 248, 328, cx - 236, 328, gg, G, ga); Seg(cx - 236, 292, cx - 236, 328, gg, G, ga); Seg(cx - 236, 310, cx - 161, 310, gg, G, ga);
    Seg(cx + 176, 310, cx + 236, 310, gg, G, ga); Seg(cx + 236, 268, cx + 236, 370, gg, G, ga); for (int i = 0; i < 4; ++i) Seg(cx + 236, 268 + 34.f * i, cx + 248, 268 + 34.f * i, gg, G, ga);

    // Rótulos
    wchar_t t[96]; Fila(false, 178, L"LT", L"Men\u00fa de acciones"); Fila(false, 226, L"LB", hace[T_LB]); Fila(false, 292, L"LS", L"Moverse"); Fila(false, 328, L"LS pulsar", hace[T_L3]);
    const bool obj = hace[T_UP] == Texto("SelectPrev2") && hace[T_DN] == Texto("SelectNext2"), aso = hace[T_LF] == Texto("LeanOutLeft") && hace[T_RG] == Texto("LeanOutRight");
    if (obj) Fila(false, 542, L"\u25b2 \u25bc", L"Objeto anterior / siguiente"); else { _snwprintf(t, 95, L"%ls / %ls", hace[T_UP], hace[T_DN]); t[95] = 0; Fila(false, 542, L"\u25b2 \u25bc", t); }
    if (aso) Fila(false, 578, L"\u25c4 \u25ba", L"Asomarse"); else { _snwprintf(t, 95, L"%ls / %ls", hace[T_LF], hace[T_RG]); t[95] = 0; Fila(false, 578, L"\u25c4 \u25ba", t); }
    Fila(true, 178, L"RT", hace[T_RT]); Fila(true, 226, L"RB", hace[T_RB]); Fila(true, 268, L"Y", hace[T_Y]); Fila(true, 302, L"X", hace[T_X]); Fila(true, 336, L"B", hace[T_B]); Fila(true, 370, L"A", hace[T_A]);
    Fila(true, 542, L"RS", L"Mirar / apuntar"); Fila(true, 578, L"RS pulsar", hace[T_R3]); Escribe(1, cx, 134, 1, M_CLARO, L"Back / Start: pausa");
    Escribe(2, 84, 64, 0, M_CLARO, L"MANDO"); Seg(84, 88, 1196, 88, 1.f, GRISM, .55f); Seg(84, 88, 184, 88, 2.6f, ROJO, 1);
    Escribe(3, 84, 660, 0, M_GRIS, menu ? L"Cualquier bot\u00f3n: cerrar.   En partida, mant\u00e9n LB + Back para verlo." : L"Suelta LB + Back para cerrar. La partida sigue en marcha.");
    GdiFlush(); const BYTE *q = (const BYTE *)tx; for (int y = 0; y < H; ++y) for (int x = 0; x < W; ++x, q += 4) { if (q[2]) Punto(x, y, CLARO, q[2] / 255.f * .96f); if (q[1]) Punto(x, y, GRISM, q[1] / 255.f); }
    SelectObject(dc, vf); for (HFONT z : f) DeleteObject(z); SelectObject(dc, vb); DeleteObject(bm); DeleteDC(dc); dc = 0;
}

static void Dibuja(bool enMenu) {   // cada fotograma, lo último antes de presentar (hilo del juego)
    using namespace doble; static GLuint t = 0; static HGLRC cx = 0; static int tw = 0, th = 0, tm = -1; static float a = 0; static DWORD ant = 0; static bool era = false;
    if (!mando::modo) return;
    const bool ver = (abierto && enMenu) || mantenido; DWORD now = GetTickCount(); float dt = (now - ant) / 1000.f; ant = now; if (dt > .05f) dt = .05f;
    if (!ver && a <= 0) { era = false; return; }
    if (!Funciones() || !p_ctx() || !g_sysObj) return;
    const int w = Rd<int>(g_sysObj, 0x19), h = Rd<int>(g_sysObj, 0x1D), m = ver ? !mantenido : tm; if (w < 320 || h < 240 || w > 8192 || h > 8192) return;
    p_glPushAttrib(GL_ALL_ATTRIB_BITS); p_glPushClientAttrib(GL_CLIENT_PIXEL_STORE_BIT); if (p_unidad) { p_unidad(0x84C1); p_glDisable(GL_TEXTURE_2D); p_unidad(0x84C0); }
    bool nuevo = cx != p_ctx() || w != tw || h != th || m != tm;
    if (ver && !era) { const wchar_t *v[NT]; memcpy(v, hace, sizeof v); char c[MAX_PATH + 32]; snprintf(c, sizeof c, "%s..\\Hitman.cfg", g_dir); Lee(c); if (memcmp(v, hace, sizeof v)) nuevo = true; era = true; }   // al abrir se relee Hitman.cfg; solo se redibuja si cambió
    if (nuevo) {
        W = w; H = h; k = h / 720.f; X0 = (w - 1280 * k) / 2; px = (BYTE *)malloc(w * h * 4);
        if (px) { DWORD t0 = GetTickCount(); Pinta(m); if (cx == p_ctx() && t) p_glDeleteTextures(1, &t); p_glGenTextures(1, &t); p_glBindTexture(GL_TEXTURE_2D, t); p_glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST); p_glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
            p_glPixelStorei(GL_UNPACK_ALIGNMENT, 4); p_glPixelStorei(GL_UNPACK_ROW_LENGTH, 0); p_glPixelStorei(GL_UNPACK_SKIP_ROWS, 0); p_glPixelStorei(GL_UNPACK_SKIP_PIXELS, 0); p_glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, px); free(px); px = 0; NavLog("ayuda del mando: dibujada en %lu ms", (unsigned long)(GetTickCount() - t0)); }
        cx = p_ctx(); tw = w; th = h; tm = m;
    }
    a += ver ? dt * 8 : -dt * 10; a = a < 0 ? 0 : a > 1 ? 1 : a;
    GLint mm = 0; p_glGetIntegerv(GL_MATRIX_MODE, &mm); p_glMatrixMode(GL_PROJECTION); p_glPushMatrix(); p_glLoadIdentity(); p_glMatrixMode(GL_TEXTURE); p_glPushMatrix(); p_glLoadIdentity(); p_glMatrixMode(GL_MODELVIEW); p_glPushMatrix(); p_glLoadIdentity();
    for (GLenum e : {GL_DEPTH_TEST, GL_ALPHA_TEST, GL_LIGHTING, GL_CULL_FACE, GL_FOG, GL_SCISSOR_TEST, GL_STENCIL_TEST}) p_glDisable(e);
    p_glViewport(0, 0, w, h); p_glColorMask(1, 1, 1, 1); p_glDepthMask(0); p_glEnable(GL_BLEND); p_glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA); p_glEnable(GL_TEXTURE_2D); p_glBindTexture(GL_TEXTURE_2D, t); p_glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_MODULATE); p_glColor4f(1, 1, 1, a);
    p_glBegin(GL_QUADS); for (int i = 0; i < 4; ++i) { float u = i == 1 || i == 2, v = i >= 2; p_glTexCoord2f(u, 1 - v); p_glVertex2f(2 * u - 1, 2 * v - 1); } p_glEnd();
    p_glMatrixMode(GL_MODELVIEW); p_glPopMatrix(); p_glMatrixMode(GL_TEXTURE); p_glPopMatrix(); p_glMatrixMode(GL_PROJECTION); p_glPopMatrix(); p_glMatrixMode(mm); p_glPopClientAttrib(); p_glPopAttrib();
}
// Una vez por sesión: al entrar en «Controller» se abre solo.
static void Pagina() { static bool ya = false; if (modo && !ya && g_navPag == 2 && NavActive()) { ya = true; InterlockedExchange(&abierto, 1); } }
// Desde Loop, con los botones ya leídos. Devuelve los botones que no deben llegar al juego hasta que se suelten.
static WORD Botones(WORD b, WORD nuevas, WORD crudo, bool nav, bool menu) {
    if (!modo) return 0;
    if (mantenido) { if ((crudo & 0x120) != 0x120 || menu) InterlockedExchange(&mantenido, 0); return 0x20; }
    if (abierto) { if (!nav) { InterlockedExchange(&abierto, 0); return 0; } if (nuevas & 0xF3F0) InterlockedExchange(&abierto, 0); return b ? b : 0; }
    if (nav && g_navPag && !g_navCap && (nuevas & 0x4000)) { InterlockedExchange(&abierto, 1); return 0x4000; }
    if (!menu && (b & 0x100) && (nuevas & 0x20)) { InterlockedExchange(&mantenido, 1); return 0x20; }
    return 0;
}
static void Iniciar(const char *ini) { modo = GetPrivateProfileIntA("PAD", "AyudaMando", 1, ini) != 0; }
}
