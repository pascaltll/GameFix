// c47_foco.h — marca de foco y pie de ayuda de la navegación con mando (se incluye desde c47_pad.cpp después de c47_nav.h y c47_extras.h).
// Se dibuja al final del fotograma (gancho de SwapBuffers), encima de todo: no depende del puntero del juego ni de Puntero=0.
//   Elemento de lista: barra roja fina a la izquierda y un velo muy suave. Resto de controles: corchetes finos y subrayado rojo.
//   Elemento elegido por el juego cuando el foco está en los botones: barra gris fina y quieta (así se ve a qué perfil o nivel se aplican).
// Los colores se eligen según lo claro u oscuro que sea el fondo (menús blancos / portátil).
// Ini: FocoNav=0|1 (1), AyudaNav=0|1 (1), FocoDy=-10 (píxeles a 720p entre la caja del juego y el texto que dibuja), FocoDyDlg (lo mismo en Yes/No; por defecto, FocoDy).
#pragma once
namespace foco {
using namespace extras;
static int marca = 1, ayuda = 1, verMando = 1; static float dyT = -10, dyD = -10;
static const Col ROSC = {.56f, .04f, .04f}, BLANCO = {.86f, .88f, .87f}, VIVO = {.82f, .17f, .13f};

// ---- Textos del pie ----
enum { X_A, X_B, X_X, X_ACEPTAR, X_PULSAR, X_ELEGIR, X_ATRAS, X_NO, X_BOTONES, X_LISTA, X_MOVER, X_AJUSTAR, X_DESPLAZAR, X_RS, X_LBRB, X_START, X_MAPA, X_ZOOM, X_ASIGNA, X_CANCELAR, X_VERMANDO, X_GRAF, NX };
static const wchar_t *TX[NX] = {L"A", L"B", L"X", L"aceptar", L"pulsar", L"elegir", L"atr\u00e1s", L"\u00abNo\u00bb", L"botones", L"lista", L"mover", L"ajustar", L"desplazar", L"RS", L"LB RB", L"Start", L"mover mapa", L"zoom", L"Pulsa el bot\u00f3n del mando para esta acci\u00f3n", L"cancelar", L"ver mando", L"Graphics: el juego solo deja cambiarlo desde el men\u00fa principal"};
static bool Tecla(int i) { return i <= X_X || (i >= X_RS && i <= X_START); }   // rótulos de botón: letra pequeña y recta
enum { AX = 1024, AY = 384 }; static Let le[NX]; static GLuint tTx = 0; static HGLRC cxT = 0; static int hT = 0;
static bool Letras() {
    HGLRC c = p_ctx(); if (c == cxT && hT == H && tTx && p_glIsTexture(tTx)) return true;
    if (c == cxT && tTx) p_glDeleteTextures(1, &tTx);
    static unsigned char a[AX * AY]; memset(a, 0, sizeof a); memset(le, 0, sizeof le); cxT = c; hT = H; tTx = 0;
    BITMAPINFO bi = {}; bi.bmiHeader.biSize = sizeof bi.bmiHeader; bi.bmiHeader.biWidth = AX; bi.bmiHeader.biHeight = -AY; bi.bmiHeader.biPlanes = 1; bi.bmiHeader.biBitCount = 32; void *px = 0;
    HDC dc = CreateCompatibleDC(0); HBITMAP bm = dc ? CreateDIBSection(dc, &bi, DIB_RGB_COLORS, &px, 0, 0) : 0; if (bm && px) {
        HGDIOBJ vb = SelectObject(dc, bm); HFONT f[2]; for (int i = 0; i < 2; ++i) f[i] = CreateFontW(-(int)((i ? 18 : 12) * k + .5f), 0, 0, 0, i ? FW_NORMAL : FW_BOLD, i, 0, 0, DEFAULT_CHARSET, OUT_TT_PRECIS, CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY, (i ? FF_ROMAN : FF_SWISS) | VARIABLE_PITCH, i ? L"Times New Roman" : L"Arial");
        SetTextColor(dc, RGB(255, 255, 255)); SetBkMode(dc, TRANSPARENT); HGDIOBJ vf = SelectObject(dc, f[0]); int x = 2, y = 1, alto = 0;
        for (int i = 0; i < NX; ++i) {
            SelectObject(dc, f[!Tecla(i)]); SIZE t = {}; int n = lstrlenW(TX[i]); GetTextExtentPoint32W(dc, TX[i], n, &t); int w = t.cx + (!Tecla(i) ? (int)(5 * k) : 1), h = t.cy;
            if (x + w + 3 > AX) { x = 2; y += alto + 2; alto = 0; }
            if (y + h > AY) break;
            TextOutW(dc, x, y, TX[i], n); le[i].x = (short)x; le[i].y = (short)y; le[i].w = (short)w; le[i].h = (short)h; x += w + 3; if (h > alto) alto = h;
        }
        GdiFlush(); const unsigned char *q = (const unsigned char *)px; for (int i = 0; i < AX * AY; ++i) a[i] = q[4 * i + 1];
        SelectObject(dc, vf); for (HFONT z : f) DeleteObject(z); SelectObject(dc, vb);
    }
    if (bm) DeleteObject(bm);
    if (dc) DeleteDC(dc);
    Alfa(tTx, AX, AY, a, BORDE, GL_LINEAR); return true;
}
struct Pon { int i; float x, y; }; static Pon pon[24]; static int nPon = 0;
static float Pal(int i, float x, float y) { if (nPon < 24) { pon[nPon].i = i; pon[nPon].x = x; pon[nPon++].y = y; } return le[i].w / k; }   // x, centro vertical
static void SueltaTextos(const Col &c, float a) {
    for (int j = 0; j < nPon; ++j) { const Let &l = le[pon[j].i]; if (!l.w || nq >= MAXQ) continue; float x = floorf(pon[j].x * k + .5f) / k, y = floorf(pon[j].y * k - l.h * .5f + .5f) / k; P *p = pv + 4 * nq++;
        float u0 = (float)l.x / AX, u1 = (float)(l.x + l.w) / AX, v0 = (float)l.y / AY, v1 = (float)(l.y + l.h) / AY; Vert(p[0], x, y, u0, v0, c, a); Vert(p[1], x + l.w / k, y, u1, v0, c, a); Vert(p[2], x + l.w / k, y + l.h / k, u1, v1, c, a); Vert(p[3], x, y + l.h / k, u0, v1, c, a); }
    nPon = 0; Suelta(tTx);
}

// ---- Fondo claro u oscuro: se mira un cuadrito del búfer al cambiar el foco y poco después (por los fundidos), no en cada fotograma ----
static bool Claro(float x, float y, bool antes) {
    static void (WINAPI *rp)(GLint, GLint, GLsizei, GLsizei, GLenum, GLenum, void *) = 0; if (!rp) { FARPROC q = GetProcAddress(GetModuleHandleA("opengl32.dll"), "glReadPixels"); memcpy(&rp, &q, sizeof q); if (!rp) return antes; }
    int X = (int)(x * k), Y = H - 1 - (int)(y * k); if (X < 0) X = 0; if (Y < 0) Y = 0; if (X > W - 4) X = W - 4; if (Y > H - 4) Y = H - 4;
    unsigned char b[4 * 16]; memset(b, 0, sizeof b); rp(X, Y, 4, 4, GL_RGBA, GL_UNSIGNED_BYTE, b); int s = 0; for (int i = 0; i < 16; ++i) s += b[4 * i] + b[4 * i + 1] + b[4 * i + 2]; return s > 48 * 105;
}

struct Caja { float x0, y0, x1, y1; };
static Caja De(const NavCtl &c) {   // control (píxeles del puntero) -> lienzo de 720 de alto, con la ampliación ×alto/480 desde el centro
    const float z = 720.f / 480.f, mx = W / 2.f, my = H / 2.f; Caja r;
    r.x0 = (c.x - c.hx - mx) * z + mx / k; r.x1 = (c.x + c.hx - mx) * z + mx / k; r.y0 = (c.y - c.hy - my) * z + my / k; r.y1 = (c.y + c.hy - my) * z + my / k;
    // MENU y apagado del portátil: la imagen (87x92, 49x92) incluye los cables de debajo; el marco va al botón que se ve
    const bool men = !strcmp(c.name, "ButtonMenu"), apa = !strcmp(c.name, "ButtonPower");
    if ((men || apa) && c.hy > 30) { const float x = c.x - c.hx + (men ? 44.5f : 20.5f), y = c.y - c.hy + 26.5f, a = men ? 34.f : 15.f, b = 15.f; r.x0 = (x - a - mx) * z + mx / k; r.x1 = (x + a - mx) * z + mx / k; r.y0 = (y - b - my) * z + my / k; r.y1 = (y + b - my) * z + my / k; }
    if (c.txt) { const float t = c.dlg ? dyD : dyT; float d = c.hy < 9.5f ? t * c.hy / 9.5f : t; r.y0 += d; r.y1 += d; }   // botones de texto: el juego dibuja las letras un poco por encima de su caja
    return r;
}
static void Corchetes(const Caja &r, float pulso, const Col &c, const Col &rojo, float a) {
    const float m = 7 + 1.5f * (1 - pulso), x0 = r.x0 - m, x1 = r.x1 + m, y0 = r.y0 - 3, y1 = r.y1 + 5, l = 7;
    for (int i = 0; i < 2; ++i) { float x = i ? x1 : x0, s = i ? -1.f : 1.f; Linea(x, y0, x, y0 + l, 1.6f, c, .9f * a, .9f * a); Linea(x, y0, x + s * l, y0, 1.6f, c, .9f * a, .9f * a); Linea(x, y1, x, y1 - l, 1.6f, c, .9f * a, .9f * a); Linea(x, y1, x + s * l, y1, 1.6f, c, .9f * a, .9f * a); }
    float b = (.70f + .30f * pulso) * a, q = (r.x1 - r.x0) * .5f, cx = (r.x0 + r.x1) * .5f; Linea(cx - q, y1, cx, y1, 2.8f, rojo, b, b); Linea(cx, y1, cx + q, y1, 2.8f, rojo, b, b);
}
static void Barra(const Caja &r, float pulso, const Col &c, const Col &rojo, float a) {
    float x = r.x0 - 11, w = r.x1 - r.x0 + 40; if (nq < MAXQ) { P *p = pv + 4 * nq++; Vert(p[0], x, r.y0 - 1, UB, VB, c, .20f * a); Vert(p[1], x + w, r.y0 - 1, UB, VB, c, 0); Vert(p[2], x + w, r.y1 + 1, UB, VB, c, 0); Vert(p[3], x, r.y1 + 1, UB, VB, c, .20f * a); }
    Linea(x, r.y0 - 1, x, r.y1 + 1, 4.6f, rojo, (.74f + .26f * pulso) * a, (.74f + .26f * pulso) * a);
}
static void Cheuron(float x, float y, float dx, float dy, const Col &c, float a) {   // punta fina hacia (dx,dy)
    const float t = 4.f; Linea(x - dx * t - dy * t, y - dy * t - dx * t, x + dx, y + dy, 1.5f, c, a, a); Linea(x + dx, y + dy, x - dx * t + dy * t, y - dy * t + dx * t, 1.5f, c, a, a);
}
static float Trozo(char ic, int txt, float x, float y, const Col &c, float a) {   // icono + palabra; devuelve dónde sigue
    if (ic == 'A' || ic == 'B' || ic == 'X') { Arco(x + 9, y, 9, 0, 360, 1.3f, c, .8f * a, .8f * a); int i = ic == 'A' ? X_A : ic == 'X' ? X_X : X_B; Pal(i, x + 9 - le[i].w / k * .5f, y); x += 18; }
    else if (ic == 'R' || ic == 'L' || ic == 'S') { int i = ic == 'R' ? X_RS : ic == 'L' ? X_LBRB : X_START; float w = le[i].w / k; Linea(x, y - 8, x + w + 8, y - 8, 1.2f, c, .7f * a, .7f * a); Linea(x, y + 8, x + w + 8, y + 8, 1.2f, c, .7f * a, .7f * a); Linea(x, y - 8, x, y + 8, 1.2f, c, .7f * a, .7f * a); Linea(x + w + 8, y - 8, x + w + 8, y + 8, 1.2f, c, .7f * a, .7f * a); Pal(i, x + 4, y); x += w + 8; }
    else if (ic == 'h') { Cheuron(x + 5, y, -1, 0, c, .85f * a); Cheuron(x + 16, y, 1, 0, c, .85f * a); x += 21; }
    else if (ic == 'v') { Cheuron(x + 6, y - 5.5f, 0, -1, c, .85f * a); Cheuron(x + 6, y + 5.5f, 0, 1, c, .85f * a); x += 13; }
    else if (ic == 'u') { Cheuron(x + 6, y, 0, -1, c, .85f * a); x += 13; }
    return x + 7 + Pal(txt, x + 7, y) + 17;
}

static void Dibuja() {   // un fotograma, justo después de NavFrame y antes de presentar
    static DWORD ant = 0, desde = 0, ref0 = 0; static int scr = -1, mira = 0; static float fund = 0; static double T0 = 0; static Caja v; static bool cl = true, clp = false;
    if (!(marca || ayuda) || !NavActive() || !g_sysObj) return;
    DWORD now = GetTickCount(); float dt = (now - ant) / 1000.f; if (now - ant > 500) { fund = 0; ref0 = 0; } if (dt > .1f) dt = .1f; ant = now; T0 += dt;
    if (!p_ctx) {   // con Logo=0 nadie ha pedido aún las funciones de OpenGL
        HMODULE gl = GetModuleHandleA("opengl32.dll"); if (!gl) return; bool ok = true;
#define X(r,n,a) { FARPROC q = GetProcAddress(gl, #n); memcpy(&p_##n, &q, sizeof q); if (!q) ok = false; }
        LOGO_GL(X)
#undef X
        FARPROC q = GetProcAddress(gl, "wglGetProcAddress"); memcpy(&p_gpa, &q, sizeof q); q = GetProcAddress(gl, "wglGetCurrentContext"); if (!ok || !q || !p_gpa) { marca = ayuda = 0; return; } memcpy(&p_ctx, &q, sizeof q);
    }
    if (!p_ctx()) return;
    NavCtl *s = g_navCap ? NavFind(g_go.ref) : NavFind(g_nSel); if (s && !NavOk(*s)) s = 0;
    if (!s && !g_nKey) { NavCtl *h = g_lastW ? NavFind(Rd<DWORD>(g_lastW, 0x51C)) : 0; if (h && NavOk(*h)) s = h; }   // puntero libre: lo que señale
    const bool dlg = NavDlg(), item = s && NavItem(s); if (!s && !g_ncN && !g_sawArea) { fund = 0; return; }

    const int W0 = W, H0 = H; const float k0 = k, X00 = X0; W = Rd<int>(g_sysObj, 0x19); H = Rd<int>(g_sysObj, 0x1D); if (W < 320 || H < 240 || W > 8192 || H > 8192) { W = W0; H = H0; return; } k = H / 720.f; X0 = 0;
    Guarda g; g.Entra(); if (!Prepara() || !Letras()) { marca = ayuda = 0; g.Sale(); W = W0; H = H0; k = k0; X0 = X00; return; }
    const float pulso = .5f + .5f * sinf((float)fmod(T0, 1.7) * 6.2831853f / 1.7f), xp = 40, yp = 703; nq = 0; nPon = 0;
    if (scr != g_scr) fund = 0;
    if (s) {
        Caja r = De(*s); if (scr != g_scr || !ref0) v = r; if (ref0 != s->ref || scr != g_scr) { ref0 = s->ref; desde = now; mira = 0; }
        float q = 1 - expf(-dt * 24); v.x0 += (r.x0 - v.x0) * q; v.x1 += (r.x1 - v.x1) * q; v.y0 += (r.y0 - v.y0) * q; v.y1 += (r.y1 - v.y1) * q;
        static const DWORD ms[3] = {0, 350, 1300}; if (mira < 3 && now - desde >= ms[mira]) { ++mira; cl = Claro(r.x0 - 14, (r.y0 + r.y1) / 2, cl); clp = Claro(xp - 8, yp, clp); }
    } else ref0 = 0;
    scr = g_scr; fund += (1 - fund) * (1 - expf(-dt * 9));
    const Col tin = cl ? TINTA : BLANCO, roj = cl ? ROSC : VIVO;
    if (marca) {
        if (!item && !dlg) for (int i = 0; i < g_ncN; ++i) if (NavItem(&g_nc[i]) && NavState(&g_nc[i]) == 8) { Caja r = De(g_nc[i]); Linea(r.x0 - 11, r.y0 - 1, r.x0 - 11, r.y1 + 1, 2.2f, tin, .50f * fund, .50f * fund); }   // elegido por el juego, sin foco
        if (s) { if (item) Barra(v, pulso, tin, roj, fund); else Corchetes(v, pulso, tin, roj, fund); }
    }
    if (ayuda) {
        const Col c = clp ? GRIS : BLANCO; const float a = .85f * fund; float x = xp; const bool lista = NavListScr();
        if (g_navCap) { x = Pal(X_ASIGNA, x, yp) + x + 17; x = Trozo('S', X_CANCELAR, x, yp, c, a); }
        else if (g_navMapa && !dlg) { x = Trozo('A', X_PULSAR, x, yp, c, a); x = Trozo('B', X_ATRAS, x, yp, c, a); x = Trozo('h', X_BOTONES, x, yp, c, a); x = Trozo('R', X_MAPA, x, yp, c, a); x = Trozo('L', X_ZOOM, x, yp, c, a); }
        else if (item) { x = Trozo('A', X_ACEPTAR, x, yp, c, a); x = Trozo('B', X_ATRAS, x, yp, c, a); x = Trozo('v', X_LISTA, x, yp, c, a); x = Trozo('h', X_BOTONES, x, yp, c, a); }
        else if (dlg) { x = Trozo('A', X_ELEGIR, x, yp, c, a); x = Trozo('B', X_NO, x, yp, c, a); x = Trozo('h', X_MOVER, x, yp, c, a); }
        else if (lista) { x = Trozo('A', X_PULSAR, x, yp, c, a); x = Trozo('B', X_ATRAS, x, yp, c, a); x = Trozo('h', X_BOTONES, x, yp, c, a); x = Trozo('u', X_LISTA, x, yp, c, a); }
        else {
            const bool des = s && s->kind == K_SLIDER, tex = g_sawArea && !g_areaCtl; if (!des) x = Trozo('A', X_ELEGIR, x, yp, c, a); x = Trozo('B', X_ATRAS, x, yp, c, a);
            if (des) { x = Trozo('h', X_AJUSTAR, x, yp, c, a); x = Trozo('v', X_MOVER, x, yp, c, a); } else if (tex) { x = Trozo('v', X_DESPLAZAR, x, yp, c, a); x = Trozo('h', X_BOTONES, x, yp, c, a); }
            else { bool fila = true; for (int i = 1; i < g_ncN; ++i) if (fabsf(g_nc[i].y - g_nc[0].y) > 12) fila = false; x = Trozo(fila ? 'h' : 'v', X_MOVER, x, yp, c, a); }
        }
        if (verMando && g_navPag && !g_navCap && !dlg) { x = Trozo('X', X_VERMANDO, x, yp, c, a); if (g_grafNo) Pal(X_GRAF, x + 8, yp); }
        Suelta(tAtl); SueltaTextos(c, a);
    } else Suelta(tAtl);
    g.Sale(); W = W0; H = H0; k = k0; X0 = X00;
}
static void Iniciar(const char *ini) { verMando = GetPrivateProfileIntA("PAD", "AyudaMando", 1, ini) != 0; marca = GetPrivateProfileIntA("PAD", "FocoNav", 1, ini); ayuda = GetPrivateProfileIntA("PAD", "AyudaNav", 1, ini); dyT = (float)(int)GetPrivateProfileIntA("PAD", "FocoDy", -10, ini); dyD = (float)(int)GetPrivateProfileIntA("PAD", "FocoDyDlg", (int)dyT, ini); }
}
