// c47_extras.h — dirección de arte del menú principal de Hitman: Codename 47 (Extras=1). Se incluye desde c47_pad.cpp después de c47_logo.h.
// Todo se dibuja en vivo con líneas, texto de sistema (Times) y texturas calculadas al arrancar; no usa arte del juego ni ficheros.
//   Dibuja(0): DETRÁS del logo y de sus nubes: viñeta, visor de mira alrededor del logo, línea que lo une con el Agente 47 y ficha de contrato en el hueco.
//   Luz():     dentro del pase del logo (logo::luz), antes de sus nubes: contraste de silueta y destello que cruza el metal.
//   Dibuja(1): DELANTE: destello por el título y la figura, brasas, grano y velo de entrada.
// Orden con la atmósfera: extras::Dibuja(0) -> niebla de fondo -> logo::LogoFinPase() -> niebla de delante -> extras::Dibuja(1).
// El destello SUMA luz: sobre el papel blanco no se nota y sobre la tinta sí, así que la forma de las letras hace de máscara sin leer el búfer.
// Ini: Extras=0|1 (1), ExtrasFuerza=100 (opacidad, por ciento), ExtrasVineta=0|1 (1), ExtrasGrano=0|1 (1), ExtrasMetal=0|1 (1: contraste y destello del logo). Necesita Logo=2. Sin Ancho=1 no hay hueco para la ficha y no se dibuja.
// No dibuja niebla ni viento. Restaura el estado de OpenGL. Hilo del juego.
#pragma once
#include "c47_logo.h"

namespace extras {
using namespace logo;
static int act = 1, vineta = 1, grano = 1; static float F = 1.f; static bool medir = false;
static double T = 0, reloj = 0; static float ocupado = 0;                            // T: segundos desde que apareció el menú; ocupado: 1 con un diálogo abierto
static float k = 1, X0 = 0; static int W = 1280, H = 720; static bool visto = false;

// ---- Lienzo de 1280x720 (y hacia abajo) escalado a la pantalla; todo va en un solo lote por capa ----
struct P { float x, y, u, v; unsigned char c[4]; };
enum { MAXQ = 1400, TW = 1024, TH = 512 };
static P pv[MAXQ * 4]; static unsigned short pi_[MAXQ * 6]; static int nq = 0;
struct Col { float r, g, b; }; static const Col TINTA = {.13f, .17f, .22f}, GRIS = {.36f, .43f, .49f}, ROJO = {.44f, .055f, .05f};
static const float UB = .5f / TW, VB = .5f / TH;                                    // la esquina del atlas: texel blanco (0,0), perfil de línea (2..,0-33), punto suave (8-41,0-33)
static void Vert(P &p, float x, float y, float u, float v, const Col &c, float a) { p.x = X0 + x * k; p.y = y * k; p.u = u; p.v = v; a = a < 0 ? 0 : a > 1 ? 1 : a; p.c[0] = (unsigned char)(255 * c.r); p.c[1] = (unsigned char)(255 * c.g); p.c[2] = (unsigned char)(255 * c.b); p.c[3] = (unsigned char)(255 * a); }
// Línea con bordes suaves: grosor en unidades de 720; alfa distinto en cada punta
static void Linea(float x0, float y0, float x1, float y1, float g, const Col &c, float a0, float a1) {
    float dx = x1 - x0, dy = y1 - y0, l = sqrtf(dx * dx + dy * dy); if (nq >= MAXQ || l < .01f || (a0 <= .002f && a1 <= .002f)) return; float m = g * .5f + .5f / k; dx *= m / l; dy *= m / l; P *p = pv + 4 * nq++;
    const float u = 3.5f / TW, v0 = 1.f / TH, v1 = 33.f / TH; Vert(p[0], x0 - dy, y0 + dx, u, v0, c, a0); Vert(p[1], x1 - dy, y1 + dx, u, v0, c, a1); Vert(p[2], x1 + dy, y1 - dx, u, v1, c, a1); Vert(p[3], x0 + dy, y0 - dx, u, v1, c, a0);
}
static void Rect(float x0, float y0, float x1, float y1, const Col &c, float a) { if (nq >= MAXQ || a <= .002f) return; P *p = pv + 4 * nq++; Vert(p[0], x0, y0, UB, VB, c, a); Vert(p[1], x1, y0, UB, VB, c, a); Vert(p[2], x1, y1, UB, VB, c, a); Vert(p[3], x0, y1, UB, VB, c, a); }
static void Punto(float x, float y, float r, const Col &c, float a) { if (nq >= MAXQ || a <= .002f) return; P *p = pv + 4 * nq++; const float u0 = 8.5f / TW, u1 = 40.5f / TW, v0 = .5f / TH, v1 = 32.5f / TH; Vert(p[0], x - r, y - r, u0, v0, c, a); Vert(p[1], x + r, y - r, u1, v0, c, a); Vert(p[2], x + r, y + r, u1, v1, c, a); Vert(p[3], x - r, y + r, u0, v1, c, a); }
static const float GRA = .0174532925f;
static void Arco(float cx, float cy, float r, float a0, float a1, float g, const Col &c, float al0, float al1) {   // grados; 0 = derecha, sentido horario
    int n = (int)ceilf(fabsf(a1 - a0) / 3.f); if (n < 1) return; float x = cx + r * cosf(a0 * GRA), y = cy + r * sinf(a0 * GRA);
    for (int i = 1; i <= n; ++i) { float q = (float)i / n, a = (a0 + (a1 - a0) * q) * GRA, X = cx + r * cosf(a), Y = cy + r * sinf(a); Linea(x, y, X, Y, g, c, al0 + (al1 - al0) * (q - 1.f / n), al0 + (al1 - al0) * q); x = X; y = Y; }
}
static void Marca(float cx, float cy, float r0, float r1, float a, float g, const Col &c, float al) { float s = sinf(a * GRA), o = cosf(a * GRA); Linea(cx + r0 * o, cy + r0 * s, cx + r1 * o, cy + r1 * s, g, c, al, al); }
static float Sale(float t, float ini, float dur) { return logo::Suave(ini, ini + dur, t); }

// ---- Textos: una textura de solo alfa hecha con GDI al tamaño exacto de la pantalla ----
struct Contrato { const wchar_t *num, *lugar, *pos, *fecha; };
static const Contrato CON[] = {   // los destinos del propio juego; números y fechas, decorativos
    {L"No. 47-0112", L"Hong Kong", L"22\u00b017\u2032 N  114\u00b010\u2032 E", L"14.03.2000"}, {L"No. 47-0187", L"Colombia", L"04\u00b009\u2032 N  073\u00b038\u2032 W", L"02.06.2000"},
    {L"No. 47-0203", L"Budapest", L"47\u00b030\u2032 N  019\u00b003\u2032 E", L"21.08.2000"}, {L"No. 47-0231", L"Rotterdam", L"51\u00b055\u2032 N  004\u00b029\u2032 E", L"09.10.2000"},
    {L"No. 47-0260", L"Satu Mare", L"47\u00b047\u2032 N  022\u00b053\u2032 E", L"19.11.2000"}};
enum { NC = sizeof CON / sizeof CON[0], E_CON = NC * 4, E_LUG, E_POS, E_FEC, E_COD, NT };
struct Let { short x, y, w, h; }; static Let let[NT]; static unsigned char *atl = 0; static int hechoH = 0;
static GLuint tAtl = 0, tVin = 0, tGra = 0, tEsf = 0, tBar = 0; static HGLRC cx_ = 0;
static bool Textos() {
    if (!atl) atl = (unsigned char *)malloc(TW * TH); if (!atl) return false; memset(atl, 0, TW * TH);
    BITMAPINFO bi = {}; bi.bmiHeader.biSize = sizeof bi.bmiHeader; bi.bmiHeader.biWidth = TW; bi.bmiHeader.biHeight = -TH; bi.bmiHeader.biPlanes = 1; bi.bmiHeader.biBitCount = 32; void *px = 0; memset(let, 0, sizeof let);
    HDC dc = CreateCompatibleDC(0); HBITMAP bm = dc ? CreateDIBSection(dc, &bi, DIB_RGB_COLORS, &px, 0, 0) : 0; if (bm && px) {
        HGDIOBJ vb = SelectObject(dc, bm); HFONT f[3]; const float tam[3] = {29, 17, 14}; for (int i = 0; i < 3; ++i) f[i] = CreateFontW(-(int)(tam[i] * k + .5f), 0, 0, 0, FW_NORMAL, i < 2, 0, 0, DEFAULT_CHARSET, OUT_TT_PRECIS, CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY, FF_ROMAN | VARIABLE_PITCH, L"Times New Roman");
        SetTextColor(dc, RGB(255, 255, 255)); SetBkMode(dc, TRANSPARENT); HGDIOBJ vf = SelectObject(dc, f[0]); int x = 4, y = 40, alto = 0;
        for (int i = 0; i < NT; ++i) {
            const wchar_t *s = i < NC * 4 ? (&CON[i / 4].num)[i % 4] : i == E_CON ? L"Contract" : i == E_LUG ? L"Location" : i == E_POS ? L"Grid" : i == E_FEC ? L"Opened" : L"640509\u2013040147"; int fu = i == E_COD ? 2 : i < NC * 4 && i % 4 == 0 ? 0 : 1;
            SelectObject(dc, f[fu]); SetTextCharacterExtra(dc, fu == 2 ? (int)(2.2f * k + .5f) : 0); SIZE t = {}; int n = lstrlenW(s); GetTextExtentPoint32W(dc, s, n, &t); int w = t.cx + (int)(8 * k), h = t.cy + 2;   // la cursiva asoma por la derecha
            if (x + w + 4 > TW) { x = 4; y += alto + 3; alto = 0; } if (y + h > TH || w > TW - 8) continue; TextOutW(dc, x + 2, y + 1, s, n); let[i].x = (short)x; let[i].y = (short)y; let[i].w = (short)w; let[i].h = (short)h; x += w + 3; if (h > alto) alto = h;
        }
        GdiFlush(); const unsigned char *q = (const unsigned char *)px; for (int i = TW * 40; i < TW * TH; ++i) atl[i] = q[4 * i + 1];
        SelectObject(dc, vf); for (HFONT z : f) DeleteObject(z); SelectObject(dc, vb);
    }
    if (bm) DeleteObject(bm); if (dc) DeleteDC(dc);
    for (int y = 0; y < 34; ++y) for (int x = 0; x < 42; ++x) { unsigned char &o = atl[y * TW + x]; float d = fabsf(y - 16.5f) / 16; if (x < 2) o = 255; else if (x < 6) o = (unsigned char)(255 * logo::Suave(1.f, .12f, d)); else if (x >= 8) { float e = (x - 24.5f) / 16, r = sqrtf(e * e + d * d); o = r >= 1 ? 0 : (unsigned char)(255 * (1 - r) * (1 - r) * (1 + 2 * r)); } }
    return true;
}
static void Texto(int i, float x, float y, const Col &c, float a, float corte = 1.f) {   // x,y = esquina; corte: parte visible de izquierda a derecha
    const Let &l = let[i]; if (!l.w || nq >= MAXQ || a <= .002f || corte <= 0) return; float px = floorf(x * k + .5f) / k, py = floorf(y * k + .5f) / k, w = l.w * corte; P *p = pv + 4 * nq++;
    float u0 = (float)l.x / TW, u1 = (l.x + w) / TW, v0 = (float)l.y / TH, v1 = (float)(l.y + l.h) / TH; Vert(p[0], px, py, u0, v0, c, a); Vert(p[1], px + w / k, py, u1, v0, c, a); Vert(p[2], px + w / k, py + l.h / k, u1, v1, c, a); Vert(p[3], px, py + l.h / k, u0, v1, c, a);
}
static unsigned az = 0x47474747; static unsigned Azar() { az ^= az << 13; az ^= az >> 17; az ^= az << 5; return az; } static float Az(float a, float b) { return a + (b - a) * (Azar() & 0xFFFF) / 65535.f; }
static void Alfa(GLuint &t, int w, int h, const void *px, GLint wr, GLint fi) { logo::Tex(t, GL_ALPHA, GL_ALPHA, w, h, px, wr); p_glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, fi); p_glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, fi); }
static bool Prepara() {                                 // texturas; se rehacen con otro contexto o tamaño
    HGLRC c = p_ctx(); bool nuevo = c != cx_ || !tAtl || !p_glIsTexture(tAtl); if (!nuevo && hechoH == H) return true;
    if (!nuevo) p_glDeleteTextures(1, &tAtl); if (!Textos()) return false; Alfa(tAtl, TW, TH, atl, BORDE, GL_LINEAR); hechoH = H; if (!nuevo) return true; cx_ = c;
    static unsigned char b[256 * 256 * 3];
    for (int y = 0; y < 128; ++y) for (int x = 0; x < 256; ++x) { float u = (x + .5f) / 128 - 1, v = (y + .5f) / 64 - 1, r = sqrtf(u * u * .62f + v * v * .55f); float a = 255 * .40f * logo::Suave(.52f, 1.12f, r) + Az(0, 1); b[y * 256 + x] = (unsigned char)a; }
    logo::Tex(tVin, GL_LUMINANCE, GL_LUMINANCE, 256, 128, b, BORDE);
    for (int i = 0; i < 65536; ++i) { float a = Az(0, 1) * Az(0, 1); b[i] = (unsigned char)(255 * a); } Alfa(tGra, 256, 256, b, GL_REPEAT, GL_NEAREST);
    // Mapa esférico de contraste, en mezcla x2 (128 = neutro): frío y claro por arriba a la izquierda, canto oscuro contra el papel blanco y un rebote rojo muy bajo
    for (int y = 0; y < 128; ++y) for (int x = 0; x < 128; ++x) { float u = (x + .5f) / 64 - 1, v = (y + .5f) / 64 - 1, r = sqrtf(u * u + v * v); if (r > 1) r = 1; float an = atan2f(v, u);
        float osc = logo::Suave(.45f, 1.f, r), luz = logo::Suave(.30f, .55f, r) * logo::Suave(.86f, .62f, r) * powf(fmaxf(0, cosf(an - 2.2f)), 4), roj = logo::Suave(.55f, .9f, r) * powf(fmaxf(0, cosf(an + 1.0f)), 6);
        float g = .47f * (1 - .46f * osc) + .30f * luz; unsigned char *q = b + 3 * (y * 128 + x); q[0] = (unsigned char)(255 * fminf(1, g * .96f + .055f * roj)); q[1] = (unsigned char)(255 * fminf(1, g)); q[2] = (unsigned char)(255 * fminf(1, g * 1.05f + .02f * luz)); }
    logo::Tex(tEsf, GL_RGB, GL_RGB, 128, 128, b, BORDE);
    for (int i = 0; i < 128; ++i) { float d = (i + .5f) / 64 - 1, n = expf(-d * d * 90), a = expf(-d * d * 14) * .38f; float z = i == 0 || i == 127 ? 0 : n * .75f + a; b[i] = b[128 + i] = (unsigned char)(255 * fminf(1, z)); }   // núcleo fino y halo
    logo::Tex(tBar, GL_LUMINANCE, GL_LUMINANCE, 128, 2, b, BORDE);
    if (aviso) aviso("extras: texturas listas (%dx%d, texto %s)", W, H, let[0].w ? "sí" : "NO"); return true;
}

// ---- Estado: lo mismo que guarda y repone logo::Dibuja ----
struct Guarda {   // sin destructor a propósito: metería el manejo de excepciones de GCC y una DLL que el juego no tiene
    GLint ac, buf, eb, pr, mm;
    void Entra() { ac = 0x84C0; buf = eb = pr = 0; mm = GL_MODELVIEW;
        p_glPushAttrib(GL_ALL_ATTRIB_BITS); p_glPushClientAttrib(GL_CLIENT_ALL_ATTRIB_BITS); p_glPixelStorei(GL_UNPACK_ALIGNMENT, 1); p_glPixelStorei(GL_UNPACK_ROW_LENGTH, 0); p_glPixelStorei(GL_UNPACK_SKIP_PIXELS, 0); p_glPixelStorei(GL_UNPACK_SKIP_ROWS, 0); p_glGetIntegerv(GL_MATRIX_MODE, &mm);
        if (!x_active) { Ext(x_active, "glActiveTexture", "glActiveTextureARB"); Ext(x_bindBuf, "glBindBuffer", "glBindBufferARB"); Ext(x_prog, "glUseProgram"); }
        if (x_active) { p_glGetIntegerv(0x84E0, &ac); GLint nu = 1; p_glGetIntegerv(0x84E2, &nu); for (int u = (nu > 8 ? 8 : nu) - 1; u >= 0; --u) { x_active(0x84C0 + u); p_glDisable(GL_TEXTURE_1D); p_glDisable(GL_TEXTURE_2D); p_glDisable(0x806F); p_glDisable(0x8513); } }
        if (x_bindBuf) { p_glGetIntegerv(0x8894, &buf); p_glGetIntegerv(0x8895, &eb); if (buf) x_bindBuf(0x8892, 0); if (eb) x_bindBuf(0x8893, 0); }
        if (x_prog) { p_glGetIntegerv(0x8B8D, &pr); if (pr) x_prog(0); }
        static const GLenum fuera[] = {GL_LIGHTING, GL_FOG, GL_CULL_FACE, GL_ALPHA_TEST, GL_STENCIL_TEST, GL_SCISSOR_TEST, GL_DEPTH_TEST, GL_TEXTURE_GEN_S, GL_TEXTURE_GEN_T, GL_TEXTURE_GEN_R, GL_TEXTURE_GEN_Q, GL_COLOR_LOGIC_OP, GL_POLYGON_OFFSET_FILL, 0x8458}; for (GLenum e : fuera) p_glDisable(e);
        static const GLenum mats[] = {GL_NORMAL_ARRAY, GL_INDEX_ARRAY, GL_EDGE_FLAG_ARRAY}; for (GLenum e : mats) p_glDisableClientState(e); p_glEnableClientState(GL_VERTEX_ARRAY); p_glEnableClientState(GL_COLOR_ARRAY); p_glEnableClientState(GL_TEXTURE_COORD_ARRAY);
        p_glPolygonMode(GL_FRONT_AND_BACK, GL_FILL); p_glShadeModel(GL_SMOOTH); p_glDepthMask(0); p_glColorMask(1, 1, 1, 1); p_glEnable(GL_BLEND); p_glEnable(GL_TEXTURE_2D); p_glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_MODULATE); p_glViewport(0, 0, W, H);
        const float o[16] = {2.f / W, 0, 0, 0, 0, -2.f / H, 0, 0, 0, 0, 1, 0, -1, 1, 0, 1}; p_glMatrixMode(GL_TEXTURE); p_glPushMatrix(); p_glLoadIdentity(); p_glMatrixMode(GL_PROJECTION); p_glPushMatrix(); p_glLoadMatrixf(o); p_glMatrixMode(GL_MODELVIEW); p_glPushMatrix(); p_glLoadIdentity();
    }
    void Sale() {
        p_glMatrixMode(GL_TEXTURE); p_glPopMatrix(); p_glMatrixMode(GL_PROJECTION); p_glPopMatrix(); p_glMatrixMode(GL_MODELVIEW); p_glPopMatrix(); p_glMatrixMode(mm);
        if (pr) x_prog(pr); if (buf) x_bindBuf(0x8892, buf); if (eb) x_bindBuf(0x8893, eb); if (x_active) x_active(ac); p_glPopClientAttrib(); p_glPopAttrib();
    }
};
enum { MEZCLA, SUMA, RESTA, OSCURECE };                // RESTA y OSCURECE multiplican: el negro de las franjas no se aclara
static void Suelta(GLuint t, int modo_ = MEZCLA) {       // dibuja el lote
    if (!nq) return; static bool ind = false; if (!ind) { ind = true; for (int i = 0; i < MAXQ; ++i) { const int q[6] = {0, 1, 2, 0, 2, 3}; for (int j = 0; j < 6; ++j) pi_[6 * i + j] = (unsigned short)(4 * i + q[j]); } }
    p_glBindTexture(GL_TEXTURE_2D, t); p_glBlendFunc(modo_ == MEZCLA ? GL_SRC_ALPHA : modo_ == SUMA ? GL_ONE : GL_ZERO, modo_ == SUMA ? GL_ONE : modo_ == RESTA ? GL_ONE_MINUS_SRC_COLOR : GL_ONE_MINUS_SRC_ALPHA); p_glVertexPointer(2, GL_FLOAT, sizeof(P), &pv->x); p_glTexCoordPointer(2, GL_FLOAT, sizeof(P), &pv->u); p_glColorPointer(4, GL_UNSIGNED_BYTE, sizeof(P), pv->c);
    p_glDrawElements(GL_TRIANGLES, 6 * nq, GL_UNSIGNED_SHORT, pi_); nq = 0;
}
static void Lleno(float u0, float v0, float u1, float v1, const Col &c, float a) { P *p = pv; nq = 1; float w = W / k; Vert(p[0], 0, 0, u0, v0, c, a); Vert(p[1], w, 0, u1, v0, c, a); Vert(p[2], w, 720, u1, v1, c, a); Vert(p[3], 0, 720, u0, v1, c, a); for (int i = 0; i < 4; ++i) pv[i].x -= X0; }

// ---- Visor y ficha ----
static const float CICLO = 18.f;                        // segundos por contrato
static void Visor(float cx, float cy, float t, float a) {
    const float R = 172, R2 = 190; float e = Sale(t, .35f, 1.5f), ent = Sale(t, .9f, 1.2f);
    Arco(cx, cy, R, -90, -90 + 360 * e, 1.f, TINTA, .42f * a, .42f * a);
    float g = t * 1.3f; for (int i = 0; i < 120; ++i) { if (i / 120.f > e) break; bool may = i % 10 == 0, med = i % 5 == 0; Marca(cx, cy, R + 3, R + (may ? 12 : med ? 8 : 5.5f), g + i * 3 - 90, may ? 1.4f : 1.f, TINTA, (may ? .55f : .30f) * a); }   // corona graduada, gira despacio
    for (int i = 0; i < 3; ++i) { float b = -t * 2.f + i * 120; Arco(cx, cy, R2, b, b + 74 * ent, 1.f, TINTA, .10f * a, .34f * a); Marca(cx, cy, R2 - 3, R2 + 3, b + 74 * ent, 1.f, TINTA, .40f * ent * a); }
    float r = 214 + t * 5.f; Arco(cx, cy, R2, r, r + 15 * ent, 2.f, ROJO, .0f, .85f * a);
    for (int i = 0; i < 4; ++i) {                         // postes de la mira: gruesos en el borde y finos hacia dentro
        float d = i * 90.f, q = 1 - ent; Marca(cx, cy, R - 24 + 24 * q, R, d, 2.6f, TINTA, .62f * a); Marca(cx, cy, R - 74 + 74 * q, R - 24, d, 1.f, TINTA, .40f * a * ent);
        if (i != 3) Marca(cx, cy, R2 + 5, R2 + 13, d, 1.f, TINTA, .45f * ent * a); }
}
static float Barras(float x, float y, float h, float a, float corte, float an) {   // código de barras de trazo propio
    static const unsigned char s[] = {2,1,1,2,3,1,1,1,2,2,1,3,1,1,2,1,1,3,2,1,1,1,3,2,1,2,1,1,2,3,1,1,1,2,1,2,3,1,2,1,1,1,2,2,1,1,3,1,1,2,2,1,1,3,1,2,1,1,2,1,2,3,1,1,2}; const int n = sizeof s; int tot = 0; for (unsigned char q : s) tot += q; float m = an / tot, p = x;
    for (int i = 0; i < n; ++i) { float w = s[i] * m; bool guia = i < 3 || i > n - 4; if (!(i & 1) && (p - x) / an <= corte) Rect(p, y, p + w, y + h + (guia ? 5 : 0), TINTA, a); p += w; } return m;
}
static void Ficha(float x, float y0, float t, float a) {   // x = margen izquierdo; y0 = línea que une el visor con la figura
    const float A = 186; float t1 = t - 1.5f; if (t1 < 0) return; int n = (int)(t1 / CICLO); float s = t1 - n * CICLO, fin = Sale(s, CICLO - .7f, .5f), fijo = Sale(t1, 0, .8f); const int c = 4 * (n % NC); a *= 1; float va = a * (1 - fin);
    float y = y0 - 172; Texto(E_CON, x - 2, y, GRIS, .85f * a * fijo); Texto(c, x - 2, y + 17, TINTA, .92f * va, Sale(s, .1f, .8f));
    y += 58; Linea(x, y, x + 34 * fijo, y, 2.f, ROJO, .85f * a, .85f * a); Linea(x + 40, y, x + 40 + (A - 40) * fijo, y, 1.f, TINTA, .40f * a, .40f * a);
    for (int i = 0; i < 3; ++i) { float yy = y + 9 + 24 * i; Texto(E_LUG + i, x - 2, yy, GRIS, .75f * a * Sale(t1, .2f + .15f * i, .5f)); const Let &l = let[c + 1 + i]; float w = l.w / k - 8; if (i == 1) { Texto(c + 2, x + A - w, yy, TINTA, .82f * va, Sale(s, .5f, .9f)); } else Texto(c + 1 + i, x + A - w, yy, TINTA, .82f * va, Sale(s, .3f + .4f * i, .7f)); }
    float yb = y0 + 14, an = 128, q = Sale(t1, .5f, 1.f); Barras(x, yb, 26, .72f * a, q, an); Texto(E_COD, x - 2, yb + 32, GRIS, .85f * a * q);
    float z = Sale(s, 1.2f, 1.1f); if (z > 0 && z < 1) { float xx = x - 6 + (an + 12) * z, b = sinf(3.14159f * z); Linea(xx, yb - 5, xx, yb + 34, 1.4f, ROJO, .9f * a * b, .9f * a * b); }   // lector que pasa al abrir cada ficha
}
static void Union(float xa, float xb, float y, float t, float a) {   // del visor a la figura, con puntos de corrección y un índice rojo que se desliza
    float e = Sale(t, 1.2f, 1.1f), x1 = xa + (xb - xa) * e; Linea(xa, y, x1, y, 1.f, TINTA, .45f * a, .30f * a);
    for (float x = xa + 14; x < x1 - 4 && x < xa + 14 * 8; x += 14) { int i = (int)((x - xa) / 14 + .5f); Linea(x, y - (i % 4 ? 2.5f : 5), x, y + (i % 4 ? 2.5f : 5), 1.f, TINTA, .40f * a, .40f * a); }
    float t1 = t - 1.5f; if (t1 < 0) return; int n = (int)(t1 / CICLO); float s = Sale(t1 - n * CICLO, 0, 2.6f), p0 = n ? .30f + .55f * ((n * 37 % 10) / 10.f) : 0, p1 = .30f + .55f * (((n + 1) * 37 % 10) / 10.f), x = xa + (xb - xa) * (p0 + (p1 - p0) * s);
    Linea(x, y - 6, x, y + 6, 1.6f, ROJO, .85f * a, .85f * a); Linea(x - 4, y - 6, x + 4, y - 6, 1.2f, ROJO, .85f * a, .85f * a); Linea(x - 4, y + 6, x + 4, y + 6, 1.2f, ROJO, .85f * a, .85f * a);
}
// ---- Destello: una sola luz que recorre la pantalla de izquierda a derecha (título, logo, figura) ----
static bool Paso(float &x) { float t = (float)T - 2.2f; if (t < 0) return false; t = fmodf(t, 13.f); if (t > 3.2f) return false; float q = t / 3.2f; x = -160 + 1600 * (q * .75f + .25f * q * q * (3 - 2 * q)); return true; }
static void Franja(float x, float an, float y0, float y1, float a, const Col &c, float fl) {   // franja inclinada, con la parte alta y baja apagadas (fl)
    const float in = .30f, ys[4] = {y0, y0 + fl, y1 - fl, y1}, al[4] = {0, 1, 1, 0}; for (int i = 0; i < 3; ++i) { P *p = pv + 4 * nq++; float xa = x - (ys[i] - 300) * in, xb = x - (ys[i + 1] - 300) * in; Col a0 = {c.r * a * al[i], c.g * a * al[i], c.b * a * al[i]}, a1 = {c.r * a * al[i + 1], c.g * a * al[i + 1], c.b * a * al[i + 1]};
        Vert(p[0], xa - an, ys[i], 0, .5f, a0, 1); Vert(p[1], xa + an, ys[i], 1, .5f, a0, 1); Vert(p[2], xb + an, ys[i + 1], 1, .5f, a1, 1); Vert(p[3], xb - an, ys[i + 1], 0, .5f, a1, 1); }
}
// ---- Brasas ----
struct Brasa { float x, y, vx, vy, r, t, d, f; }; static Brasa br[7]; static float prox = 3;
static void Brasas(float cx, float cy, float dt, float a) {
    prox -= dt; for (Brasa &b : br) {
        if (b.t >= b.d) { if (prox > 0 || T < 3) continue; prox = Az(.9f, 2.6f); float an = Az(0, 6.283f); b.x = cx + cosf(an) * Az(150, 260); b.y = cy + 70 + sinf(an) * Az(20, 60); b.vx = Az(6, 20); b.vy = Az(-26, -12); b.r = Az(1.3f, 2.5f); b.t = 0; b.d = Az(3.5f, 6); b.f = Az(0, 6); }
        b.t += dt; float q = b.t / b.d; if (q >= 1) continue; b.x += (b.vx + 9 * sinf(b.t * 1.7f + b.f)) * dt; b.y += b.vy * dt; float al = logo::Suave(0, .12f, q) * logo::Suave(1, .55f, q) * (.78f + .22f * sinf(b.t * 11 + b.f)); const Col viva = {.62f, .09f, .05f};
        Punto(b.x, b.y, b.r * 3.6f, ROJO, .22f * al * a); Punto(b.x, b.y, b.r * 1.5f, viva, al * a); }
}

static double msC = 0; static int nC = 0; static void Suma(const LARGE_INTEGER &q0) { LARGE_INTEGER q1, fr; QueryPerformanceCounter(&q1); QueryPerformanceFrequency(&fr); msC += 1000.0 * (q1.QuadPart - q0.QuadPart) / fr.QuadPart; }
static bool Sitio(float &cx, float &cy) {               // centro del logo en el lienzo; sigue a AnchoLogo y al modo 4:3
    W = panW; H = panH; if (W < 640 || H < 480) return false; k = H / 720.f; X0 = (W - 1280 * k) / 2; cx = (vp[0] + vp[2] * .5f - X0) / k - 172; cy = 376; return true;
}
static void Dibuja(int capa, bool dialogo = false) {    // llamar solo cuando el pase del logo está activo
    if (!act || listo != 1) return; LARGE_INTEGER fr, q0; QueryPerformanceFrequency(&fr); QueryPerformanceCounter(&q0); float cx, cy; if (!Sitio(cx, cy)) return;
    static float dt = 0; if (capa == 0) { double n = (double)q0.QuadPart / fr.QuadPart, d = n - reloj; reloj = n; if (d > .6) { T = 0; d = 0; ocupado = 0; for (Brasa &b : br) b.t = b.d = 0; prox = 3; } if (d > .1) d = .1; dt = (float)d; T += d; ocupado += dialogo ? (1 - ocupado) * fminf(1, dt * 12) : -ocupado * fminf(1, dt * 6); }
    { Guarda g; g.Entra(); if (!Prepara()) { act = 0; g.Sale(); return; } nq = 0; float t = (float)T, a = F * (1 - ocupado);
        if (capa == 0) {
            if (vineta) { const Col v = {.76f * F / 1.5f, .69f * F / 1.5f, .58f * F / 1.5f}; Lleno(0, 0, 1, 1, v, 1); Suelta(tVin, RESTA); }
            Visor(cx, cy, t, a);
            if (ancho) { float x = 712; if (cx < 400) x -= 80; Union(cx + 203, 893, cy, t, a); Ficha(x, cy, t, a); }
            Suelta(tAtl);
        } else {
            float x; const float dx = ancho ? 0 : 160; if (Paso(x)) { static const Col f = {.86f, .94f, 1.f}; const float ti = logo::Suave(760, 590, x - dx); if (ti > 0) Franja(x, 85, 62, 116, .62f * ti * F, f, 7); const float al = logo::Suave(760, 900, x + dx) * logo::Suave(1270, 1130, x + dx); if (al > 0) Franja(x, 190, 116, 480, .17f * al * F, f, 120); Suelta(tBar, SUMA); }
            Brasas(cx, cy, dt, a); Suelta(tAtl);
            if (grano) { static float gu = 0, gv = 0, tg = 0; if ((tg += dt) > .07f) { tg = 0; gu = Az(0, 1); gv = Az(0, 1); gu = floorf(gu * 256) / 256; gv = floorf(gv * 256) / 256; } Lleno(gu, gv, gu + W / 256.f, gv + H / 256.f, TINTA, .055f * F); Suelta(tGra, OSCURECE); }
            float v = 1 - logo::Suave(0, visto ? .55f : 1.3f, t); if (v > .002f) { static const Col b = {.988f, .988f, .992f}; const float ys[4] = {50, 64, 640, 664}, al[4] = {0, 1, 1, 0}; for (int i = 0; i < 3; ++i) { P *p = pv + 4 * nq++; float x0 = ancho ? -X0 / k : 160, x1 = ancho ? x0 + W / k : 1120; Vert(p[0], x0, ys[i], UB, VB, b, v * al[i]); Vert(p[1], x1, ys[i], UB, VB, b, v * al[i]); Vert(p[2], x1, ys[i + 1], UB, VB, b, v * al[i + 1]); Vert(p[3], x0, ys[i + 1], UB, VB, b, v * al[i + 1]); } Suelta(tAtl); }
            else visto = true;
        } g.Sale(); }
    if (medir) { Suma(q0); if (capa == 1 && ++nC == 300) { if (aviso) aviso("extras: %.3f ms de CPU por fotograma", msC / nC); msC = 0; nC = 0; } }
}
// En el pase del logo, con su geometría y matrices puestas y la profundidad ya escrita (GL_LEQUAL): 1) contraste x2 por mapa esférico; 2) destello si toca.
// La malla (fija) vive en la memoria de la GPU para no volver a enviarla en estos pases; si no hay búferes se usan los punteros que ya puso el logo.
static GLuint vbo[2] = {0, 0}; static HGLRC cvbo = 0;
static bool Malla() {
    static void (WINAPI *gen)(int, GLuint *) = 0; static void (WINAPI *dat)(GLenum, ptrdiff_t, const void *, GLenum) = 0;
    if (cvbo != cx_) { cvbo = cx_; vbo[0] = vbo[1] = 0; if (x_bindBuf && Ext(gen, "glGenBuffers", "glGenBuffersARB") && Ext(dat, "glBufferData", "glBufferDataARB")) { gen(2, vbo); x_bindBuf(0x8892, vbo[0]); dat(0x8892, nv * sizeof(Ver), V, 0x88E4); x_bindBuf(0x8893, vbo[1]); dat(0x8893, ni * 4, I, 0x88E4); } }
    if (!vbo[0]) return false; x_bindBuf(0x8892, vbo[0]); x_bindBuf(0x8893, vbo[1]); p_glVertexPointer(3, GL_FLOAT, sizeof(Ver), (const void *)0); p_glNormalPointer(GL_SHORT, sizeof(Ver), (const void *)12); return true;
}
static void Luz() {
    if (!act || !tEsf || !tBar || hechoH != H) return; LARGE_INTEGER q0; QueryPerformanceCounter(&q0); const bool gpu = Malla(); const void *ind = gpu ? 0 : I; p_glDisableClientState(GL_COLOR_ARRAY); p_glColorMask(1, 1, 1, 0); p_glDepthMask(0); p_glEnable(GL_BLEND); p_glEnable(GL_TEXTURE_2D); p_glColor4f(1, 1, 1, 1); p_glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_REPLACE); p_glEnable(GL_TEXTURE_GEN_S); p_glEnable(GL_TEXTURE_GEN_T);
    p_glMatrixMode(GL_TEXTURE); p_glPushMatrix(); float an = .35f * sinf((float)T * .23f), c = cosf(an), s = sinf(an); const float m[16] = {c, s, 0, 0, -s, c, 0, 0, 0, 0, 1, 0, .5f - .5f * c + .5f * s, .5f - .5f * s - .5f * c, 0, 1}; p_glLoadMatrixf(m);
    p_glTexGeni(GL_S, GL_TEXTURE_GEN_MODE, GL_SPHERE_MAP); p_glTexGeni(GL_T, GL_TEXTURE_GEN_MODE, GL_SPHERE_MAP); p_glBindTexture(GL_TEXTURE_2D, tEsf); p_glBlendFunc(GL_DST_COLOR, GL_SRC_COLOR); p_glDrawElements(GL_TRIANGLES, ni, GL_UNSIGNED_INT, ind); p_glLoadIdentity();
    float x; if (Paso(x) && x > 60 && x < 900) {
        float cx = (vp[0] + vp[2] * .5f - X0) / k, e = 222.7f / 466.8f, xe = (x - cx) * e, an_ = 85 * e; const float ps[4] = {.5f / an_, -.15f / an_, 0, .5f - .5f * (xe + 18 * e) / an_}, pt[4] = {0, 0, 0, .5f}, id[16] = {1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1};
        p_glMatrixMode(GL_MODELVIEW); p_glPushMatrix(); p_glLoadMatrixf(id); p_glTexGenfv(GL_S, GL_EYE_PLANE, ps); p_glTexGenfv(GL_T, GL_EYE_PLANE, pt); p_glPopMatrix(); p_glTexGeni(GL_S, GL_TEXTURE_GEN_MODE, GL_EYE_LINEAR); p_glTexGeni(GL_T, GL_TEXTURE_GEN_MODE, GL_EYE_LINEAR);
        p_glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_MODULATE); p_glColor4f(.62f * F, .70f * F, .78f * F, 1); p_glBindTexture(GL_TEXTURE_2D, tBar); p_glBlendFunc(GL_ONE, GL_ONE); p_glDrawElements(GL_TRIANGLES, ni, GL_UNSIGNED_INT, ind);
    }
    p_glMatrixMode(GL_TEXTURE); p_glPopMatrix(); p_glMatrixMode(GL_MODELVIEW); p_glColorMask(1, 1, 1, 1); p_glDisable(GL_TEXTURE_GEN_S); p_glDisable(GL_TEXTURE_GEN_T); p_glDisable(GL_BLEND); if (gpu) { x_bindBuf(0x8892, 0); x_bindBuf(0x8893, 0); } if (medir) Suma(q0);
}
static void Iniciar(const char *ini, bool dbg) {
    act = GetPrivateProfileIntA("PAD", "Extras", 1, ini) != 0; F = GetPrivateProfileIntA("PAD", "ExtrasFuerza", 100, ini) / 100.f; if (F <= 0) act = 0; if (F > 1.5f) F = 1.5f;
    vineta = GetPrivateProfileIntA("PAD", "ExtrasVineta", 1, ini); grano = GetPrivateProfileIntA("PAD", "ExtrasGrano", 1, ini); medir = dbg; logo::luz = act && GetPrivateProfileIntA("PAD", "ExtrasMetal", 1, ini) ? Luz : 0;
}
}
