// c47_atmosfera.h — neblina, viento y luz en vivo para el menú principal de Hitman: Codename 47. Se incluye desde c47_pad.cpp después de c47_logo.h (usa sus punteros de OpenGL).
//   glFrustum   -> Camara():   reconoce el pase de la escena del logo, la misma señal que usa c47_logo.h. Solo el menú principal lo tiene: en las demás pantallas no se dibuja nada.
//   glViewport  -> Dibuja(0) / logo / Dibuja(1) y luego Pase():  capas de detrás y de delante del logo, en el mismo cuadro y siempre bajo el puntero.
//   glBegin y glVertex3fv -> Poligono() y Vertice():  cuentan los polígonos del primer pase para meter la niebla justo DESPUÉS del arte y ANTES de los textos.
//     El corte se aprende del cuadro anterior; mientras no se sepa, la niebla sale en Dibuja(0), encima de los textos, donde la máscara la deja muy tenue.
// Todo es procedural (dos texturas de ruido que casan por los bordes y un atlas de motas), generado al arrancar en un hilo aparte.
// Ini: Atmosfera=0|1 (1), AtmosferaFuerza=100 (opacidad, %), Viento=100 (velocidad, ráfagas y cantidad de motas, %; 0 = niebla casi quieta y sin motas).
// Enganche común para otros efectos: atmosfera::extra = funcion; se llama con (capa 0 = detrás del logo, 1 = delante; segundos desde el cuadro anterior) y el estado de OpenGL
// ya guardado y limpio: proyección en píxeles lógicos (ancho anchoL x 480, origen arriba a la izquierda), mezcla de alfa premultiplicado, sin profundidad. Se restaura al volver.
#pragma once
namespace atmosfera {
static int activa = 1; static float fuerza = 1.f, viento = 1.f; static bool ancho = false; static float dxLogo = 0;
static void (*aviso)(const char *, ...) = 0; static void (*extra)(int capa, double dt) = 0;
static float anchoL = 853.333f;                          // ancho lógico del menú: 853,33 (16:9) o 640 (4:3)
static float S(float a, float b, float x) { x = (x - a) / (b - a); x = x < 0 ? 0 : x > 1 ? 1 : x; return x * x * (3 - 2 * x); }
static unsigned sem = 0x47474747u; static float Az() { sem ^= sem << 13; sem ^= sem >> 17; sem ^= sem << 5; return (sem >> 8) / 16777216.f; }

// ---- Texturas procedurales ----
enum { T = 512, TM = 64, NX = 44, NY = 32, NV = (NX + 1) * (NY + 1), MAXP = 260 };
static unsigned char *px[2] = {0, 0}, *pxM = 0; static volatile LONG lista = 0;
static float Reti(int x, int y, int s) { unsigned h = x * 374761393u + y * 668265263u + s * 2147483647u; h = (h ^ (h >> 13)) * 1274126177u; h ^= h >> 16; return (h & 0xFFFF) / 65535.f; }
static float *Fbm(int fx, int fy, int oct, int s) {      // suma de octavas en mosaico; tablas por columna: rápido también en 32 bits
    float *r = (float *)calloc(T * T, sizeof(float)); if (!r) return 0; static int ix[T], ix1[T]; static float tx[T]; float a = .5f;
    for (int o = 0; o < oct; ++o, fx *= 2, fy *= 2, a *= .52f) {
        for (int x = 0; x < T; ++x) { float u = (float)x * fx / T; int i = (int)u; float f = u - i; ix[x] = i; ix1[x] = (i + 1) % fx; tx[x] = f * f * f * (f * (f * 6 - 15) + 10); }
        float *g0 = (float *)malloc(2 * fx * sizeof(float)); if (!g0) { free(r); return 0; } float *g1 = g0 + fx; int ult = -1;
        for (int y = 0; y < T; ++y) { float v = (float)y * fy / T; int j = (int)v; float f = v - j, t = f * f * f * (f * (f * 6 - 15) + 10); if (j != ult) { ult = j; for (int k = 0; k < fx; ++k) { g0[k] = Reti(k, j, s + o); g1[k] = Reti(k, (j + 1) % fy, s + o); } }
            float *q = r + y * T; for (int x = 0; x < T; ++x) { float p0 = g0[ix[x]] + (g0[ix1[x]] - g0[ix[x]]) * tx[x], p1 = g1[ix[x]] + (g1[ix1[x]] - g1[ix[x]]) * tx[x]; q[x] += a * (p0 + (p1 - p0) * t); } }
        free(g0);
    }
    return r;
}
static unsigned char *Niebla(int fx, int fy, float tuerce, float lo, float hi, int s) {   // ruido retorcido por otro ruido: volutas y jirones en vez de manchas
    float *a = Fbm(fx, fy, 6, s), *b = Fbm(3, 3, 4, s + 50); unsigned char *o = (unsigned char *)malloc(T * T); if (!a || !b || !o) { free(a); free(b); free(o); return 0; }
    float mn = 1e9f, mx = -1e9f; for (int i = 0; i < T * T; ++i) { if (a[i] < mn) mn = a[i]; if (a[i] > mx) mx = a[i]; }
    for (int y = 0; y < T; ++y) for (int x = 0; x < T; ++x) {
        float w = b[y * T + x] - .5f, z = b[((y + 191) & (T - 1)) * T + ((x + 83) & (T - 1))] - .5f, u = x + w * tuerce + 4 * T, v = y + z * tuerce * .7f + 4 * T; int i = (int)u, j = (int)v; float p = u - i, q = v - j;
        int i0 = i & (T - 1), i1 = (i + 1) & (T - 1), j0 = (j & (T - 1)) * T, j1 = ((j + 1) & (T - 1)) * T; float r = (a[j0 + i0] * (1 - p) + a[j0 + i1] * p) * (1 - q) + (a[j1 + i0] * (1 - p) + a[j1 + i1] * p) * q;
        o[y * T + x] = (unsigned char)(255 * S(lo, hi, (r - mn) / (mx - mn)));
    }
    free(a); free(b); return o;
}
static DWORD WINAPI Genera(LPVOID) {
    px[0] = Niebla(4, 4, 150, .30f, .84f, 11); px[1] = Niebla(3, 11, 90, .36f, .86f, 71); pxM = (unsigned char *)calloc(TM * TM, 1);
    if (pxM) for (int y = 0; y < TM; ++y) for (int x = 0; x < TM; ++x) {   // atlas 2x2: mota suave, mota desenfocada, dos copos de ceniza irregulares
        int c = (y / 32) * 2 + x / 32; float u = ((x & 31) - 15.5f) / 15.f, v = ((y & 31) - 15.5f) / 15.f, r = sqrtf(u * u + v * v), an = atan2f(v, u), f;
        if (c == 0) f = S(1, .25f, r); else if (c == 1) f = S(1, 0, r); else f = S(1, .72f, r / ((c == 2 ? .62f : .55f) + .20f * sinf(an * 2 + c) + .13f * sinf(an * 5 + 2 * c)));
        pxM[y * TM + x] = (unsigned char)(255 * f);
    }
    InterlockedExchange(&lista, px[0] && px[1] && pxM ? 1 : -1); return 0;
}

// ---- Dónde puede haber niebla. (x, y) en píxeles lógicos; d = distancia al borde derecho, donde van anclados la figura y los botones ----
static float Hueco(float v, float a, float b, float m) { return S(a - m, a, v) * (1 - S(b, b + m, v)); }
static float Protege(float x, float y) {                 // 1 = libre; baja en título, versión, fila de botones, cara de 47 y franjas de tinta
    float d = anchoL - x, k = S(38, 66, y) * (1 - S(396, 450, y));
    k *= 1 - .94f * (1 - S(350, 540, x)) * (1 - S(110, 170, y)); k *= 1 - .97f * (1 - S(62, 100, d)) * (1 - S(40, 62, y));
    k *= 1 - .74f * (1 - S(350, 560, d)) * Hueco(y, 396, 420, 34);
    float u = (d - 119) / 44, v = (y - 172) / 50; k *= 1 - .72f * (1 - S(.45f, 1.35f, sqrtf(u * u + v * v))); return k;
}
static float Mascara(int m, float x, float y) {
    float d = anchoL - x, u = (d - 108) / 150, v = (y - 322) / 84, fig = expf(-(u * u + v * v)), p = Protege(x, y);
    if (m == 0) return p * (.30f + .70f * S(130, 370, y) + .25f * fig);
    if (m == 1) return p * S(235, 395, y);
    if (m == 2) return p * fig;
    if (m == 3) return p * Hueco(y, 150, 390, 90);      // ráfagas
    return p * S(255, 385, y) * (1 - .65f * S(430, 620, x));   // por delante del logo
}
struct Capa { int tex; float ex, ey, vel, raf, r, g, b, a; int m; float on; };   // ex, ey = tamaño del mosaico; vel, raf = px/s en calma y lo que añade la ráfaga; on = ondulación
static const Capa capas[] = {
    {0, 1180, 760,  7,  26, .70f, .75f, .82f, .62f, 0, .020f},    // fondo
    {1,  930, 470, 14,  60, .55f, .61f, .70f, .50f, 0, .026f},    // jirones
    {0,  640, 350, 25, 105, .49f, .55f, .64f, .66f, 1, .034f},    // suelo
    {0,  430, 310, 17,  85, .80f, .84f, .91f, 1.05f, 2, .045f},    // humo claro sobre la figura
    {1,  520, 330, 23,  95, .50f, .56f, .66f, .68f, 2, .050f},    // y su sombra
    {1, 1040, 540, 10,  45, .74f, .60f, .50f, .17f, 0, .022f},    // cálida, muy tenue
    {1, 1500, 250, 70, 420, .46f, .51f, .59f, .00f, 3, .015f},    // ráfaga: su opacidad es la de la ráfaga
    {0,  800, 390, 33, 140, .70f, .75f, .83f, .46f, 4, .036f},    // delante del logo
};
enum { NC = sizeof capas / sizeof *capas, DELANTE = 7, RAFAGA = 6 };
struct VN { float x, y, u, v; unsigned char c[4]; };
static VN malla[NV]; static unsigned short ind[NX * NY * 6]; static unsigned char masc[NC][NV]; static double desp[NC]; static float hechaPara = 0;
enum { RA = 96, RR = 5 }; static float rx[RR + 1][RA + 1], ry[RR + 1][RA + 1], rk[RR + 1][RA + 1]; static VN rayo[(RR + 1) * (RA + 1)]; static unsigned short rind[RR * RA * 6];
static void Prepara() {
    anchoL = ancho ? 853.3333f : 640.f; if (hechaPara == anchoL) return; hechaPara = anchoL; int n = 0;
    for (int j = 0; j <= NY; ++j) for (int i = 0; i <= NX; ++i) { int k = j * (NX + 1) + i; malla[k].x = anchoL * i / NX; malla[k].y = 480.f * j / NY; for (int c = 0; c < NC; ++c) { float f = Mascara(capas[c].m, malla[k].x, malla[k].y); masc[c][k] = (unsigned char)(255 * (f > 1 ? 1 : f)); } }
    for (int j = 0; j < NY; ++j) for (int i = 0; i < NX; ++i) { int a = j * (NX + 1) + i, b = a + NX + 1, q[6] = {a, b, a + 1, a + 1, b, b + 1}; for (int z : q) ind[n++] = (unsigned short)z; }
    n = 0; const float cx = anchoL / 2 - 114.5f + dxLogo, cy = 262.f;   // centro del logo en pantalla: su posición proyectada con su cámara
    for (int j = 0; j <= RR; ++j) for (int i = 0; i <= RA; ++i) { float an = 6.2831853f * i / RA, r = 30 + 330.f * j / RR; rx[j][i] = cx + r * cosf(an) * 1.15f; ry[j][i] = cy + r * sinf(an) * .85f; float q = 1 - (float)j / RR; rk[j][i] = q * sqrtf(q) * Protege(rx[j][i], ry[j][i]); }
    for (int j = 0; j < RR; ++j) for (int i = 0; i < RA; ++i) { int a = j * (RA + 1) + i, b = a + RA + 1, q[6] = {a, b, a + 1, a + 1, b, b + 1}; for (int z : q) rind[n++] = (unsigned short)z; }
}

// ---- Viento ----
static double reloj = 0, rIni = 2.5; static float rDur = 3.2f, rFza = .8f, entra = 0;
static float Rafaga(double t) { float u = (float)(t - rIni); return u <= 0 || u >= rDur ? 0 : rFza * S(0, 1.0f, u) * (1 - S(rDur - 1.6f, rDur, u)); }   // 0..1; el frente cruza la pantalla en ~1 s
struct Mota { float x, y, z, fa, gi, tam; unsigned char t, c, d; }; static Mota mo[MAXP]; static int nm = 0; static VN vm[MAXP * 4]; static unsigned short im[MAXP * 6];
static void Nace(Mota &m, bool borde) {
    float q = Az(); m.d = q < .24f; m.z = m.d ? 1.15f + .9f * Az() : .45f + .6f * Az(); m.x = borde ? -12 - 60 * Az() : anchoL * Az(); m.y = 60 + 380 * sqrtf(Az()); m.fa = 6.28f * Az(); m.gi = 6.28f * Az();
    float k = Az(); m.c = k < .70f ? 0 : k < .92f ? 1 : 2; k = Az(); bool g = m.d && k < .30f; m.t = g ? 1 : k < .55f ? 0 : k < .78f ? 2 : 3; m.tam = g ? 3.2f + 3.2f * Az() : (m.t >= 2 ? 1.5f : 1.0f) + 1.2f * Az();   // semilado lógico
}
static void Avanza(double dt) {
    reloj += dt; if (reloj > rIni + rDur + 1.5) { rIni = reloj + 3.5 + 6 * Az(); rDur = 2.8f + 2.4f * Az(); rFza = .55f + .45f * Az(); }
    entra += (float)dt / 1.4f; if (entra > 1) entra = 1; float g = Rafaga(reloj - .5) * (viento < 1 ? viento : 1), ve = .35f + .65f * viento;
    for (int c = 0; c < NC; ++c) desp[c] = fmod(desp[c] + dt * (capas[c].vel * ve + capas[c].raf * g * viento) / capas[c].ex, 1.0);
    int n = (int)(190 * (viento > 1.35f ? 1.35f : viento)); if (n > MAXP) n = MAXP; while (nm < n) Nace(mo[nm++], false); nm = n; float s = (float)reloj;
    for (int i = 0; i < nm; ++i) { Mota &m = mo[i]; float r = Rafaga(reloj - m.x / 850), v = (15 + 235 * r) * m.z * viento, o = sinf(s * 1.3f + m.fa) + .6f * sinf(s * 2.9f + m.fa * 3);
        m.x += (float)dt * (v + 4 * o); m.y += (float)dt * (o * (6 + 26 * r) * m.z + 3.5f - 12 * r); m.gi += (float)dt * (.6f + 5 * r) * (m.fa > 3.14f ? 1 : -1); if (m.x > anchoL + 14 || m.y > 446 || m.y < 40) Nace(m, true); }
}

// ---- Dibujo ----
static HGLRC (WINAPI *p_ctx)() = 0; static void (WINAPI *x_active)(GLenum) = 0, (WINAPI *x_bindBuf)(GLenum, GLuint) = 0, (WINAPI *x_prog)(GLuint) = 0;
static HGLRC ctx = 0; static GLuint tex[3] = {0, 0, 0}; static int gl = 0;
static bool PreparaGL() {
    if (gl) return gl > 0; gl = -1; HMODULE h = GetModuleHandleA("opengl32.dll"); if (!h) { gl = 0; return false; }
#define X(r,n,a) if (!logo::p_##n) { FARPROC q = GetProcAddress(h, #n); memcpy(&logo::p_##n, &q, sizeof q); if (!q) return false; }
    LOGO_GL(X)
#undef X
    FARPROC q = GetProcAddress(h, "wglGetCurrentContext"); memcpy(&p_ctx, &q, sizeof q); PROC (WINAPI *gpa)(LPCSTR) = 0; q = GetProcAddress(h, "wglGetProcAddress"); memcpy(&gpa, &q, sizeof q); if (!p_ctx || !gpa) return false;
    PROC e = gpa("glActiveTexture"); if (!e) e = gpa("glActiveTextureARB"); memcpy(&x_active, &e, sizeof e); e = gpa("glBindBuffer"); if (!e) e = gpa("glBindBufferARB"); memcpy(&x_bindBuf, &e, sizeof e); e = gpa("glUseProgram"); memcpy(&x_prog, &e, sizeof e);
    gl = 1; return true;
}
static void Texturas() {
    HGLRC c = p_ctx(); if (c == ctx && tex[0] && logo::p_glIsTexture(tex[0])) return; ctx = c;
    for (int i = 0; i < 3; ++i) logo::Tex(tex[i], GL_INTENSITY8, GL_LUMINANCE, i < 2 ? T : TM, i < 2 ? T : TM, i < 2 ? px[i] : pxM, i < 2 ? GL_REPEAT : logo::BORDE);
    if (aviso) aviso("atmósfera: texturas listas (%dx%d), fuerza %.0f %%, viento %.0f %%, %s", (int)T, (int)T, fuerza * 100, viento * 100, ancho ? "16:9" : "4:3");
}
static void Lista(const VN *v, const unsigned short *i, int n) {
    using namespace logo; p_glVertexPointer(2, GL_FLOAT, sizeof(VN), &v->x); p_glTexCoordPointer(2, GL_FLOAT, sizeof(VN), &v->u); p_glColorPointer(4, GL_UNSIGNED_BYTE, sizeof(VN), v->c); p_glDrawElements(GL_TRIANGLES, n, GL_UNSIGNED_SHORT, i);
}
static void PintaCapa(int c, float al) {
    const Capa &k = capas[c]; al *= fuerza * entra; if (al <= .004f) return; if (al > 1.15f) al = 1.15f; float s = (float)reloj, U[NX + 1], V0[NX + 1], V1[NX + 1], d = (float)desp[c];
    for (int i = 0; i <= NX; ++i) { float x = malla[i].x; U[i] = x / k.ex - d + .17f * c; V0[i] = sinf(x * .011f + s * .23f + c); V1[i] = cosf(x * .011f + s * .23f + c); }
    unsigned r = (unsigned)(256 * k.r), g = (unsigned)(256 * k.g), b = (unsigned)(256 * k.b), A = (unsigned)(256 * al); const unsigned char *m = masc[c]; VN *o = malla;
    for (int j = 0; j <= NY; ++j) {
        float y = 480.f * j / NY, v = y / k.ey + .31f * c + .02f * sinf(s * .11f + c), sy = sinf(y * .017f - s * .19f), cy = cosf(y * .017f - s * .19f), du = k.on * sinf(y * .021f + s * .31f + 2 * c);
        for (int i = 0; i <= NX; ++i, ++o, ++m) { o->u = U[i] + du; o->v = v + k.on * (V0[i] * cy + V1[i] * sy); unsigned a = *m * A >> 8; if (a > 255) a = 255; o->c[0] = (unsigned char)(a * r >> 8); o->c[1] = (unsigned char)(a * g >> 8); o->c[2] = (unsigned char)(a * b >> 8); o->c[3] = (unsigned char)a; }
    }
    logo::p_glBindTexture(GL_TEXTURE_2D, tex[k.tex]); Lista(malla, ind, NX * NY * 6);
}
static void PintaRayos() {                                // luz fría detrás del logo: aclara la niebla en abanico; sobre el blanco del arte no se nota, y es lo que se busca
    float s = (float)reloj, w[RA + 1]; for (int i = 0; i <= RA; ++i) { float a = 6.2831853f * i / RA, q = .5f + .22f * sinf(3 * a + s * .13f) + .17f * sinf(7 * a - s * .21f) + .10f * sinf(13 * a + s * .17f + 1); w[i] = S(.30f, .95f, q); }
    VN *o = rayo; float f = 255 * .66f * entra * (fuerza > 1 ? 1 : fuerza); for (int j = 0; j <= RR; ++j) for (int i = 0; i <= RA; ++i, ++o) { float a = f * rk[j][i] * (.25f + .75f * w[i]); o->x = rx[j][i]; o->y = ry[j][i]; o->c[0] = (unsigned char)(a * .95f); o->c[1] = (unsigned char)(a * .98f); o->c[2] = o->c[3] = (unsigned char)a; }
    logo::p_glDisable(GL_TEXTURE_2D); Lista(rayo, rind, RR * RA * 6); logo::p_glEnable(GL_TEXTURE_2D);
}
static void PintaMotas(int d) {
    static const float col[3][4] = {{.20f, .23f, .28f, .62f}, {.90f, .93f, .97f, .70f}, {.52f, .24f, .15f, .60f}}; int n = 0; VN *o = vm; float f = entra * (fuerza > 1.4f ? 1.4f : fuerza);
    for (int i = 0; i < nm; ++i) { const Mota &m = mo[i]; if (m.d != d) continue; float a = col[m.c][3] * f * Protege(m.x, m.y) * S(-10, 40, m.x) * (.65f + .35f * sinf((float)reloj * .9f + m.fa)); if (m.t == 1) a *= .34f; if (a > 1) a = 1; if (a < .012f) continue;
        float r = Rafaga(reloj - m.x / 850) * viento, l = m.tam * (1 + (m.t == 1 ? .8f : 3.2f) * (r > 1.5f ? 1.5f : r)), h = m.tam * (1 - .25f * (r > 1 ? 1 : r)), g = m.t < 2 ? .12f * sinf(m.fa + (float)reloj) : m.gi * (1 - (r > 1 ? 1 : r)), c = cosf(g), s = sinf(g), u0 = (m.t & 1) * .5f, v0 = (m.t >> 1) * .5f;
        for (int k = 0; k < 4; ++k, ++o) { float X = (k == 1 || k == 2) ? l : -l, Y = k >= 2 ? h : -h; o->x = m.x + X * c - Y * s; o->y = m.y + X * s + Y * c; o->u = u0 + ((k == 1 || k == 2) ? .5f : 0); o->v = v0 + (k >= 2 ? .5f : 0); for (int z = 0; z < 3; ++z) o->c[z] = (unsigned char)(255 * a * col[m.c][z]); o->c[3] = (unsigned char)(255 * a); }
        static const int q[6] = {0, 1, 2, 0, 2, 3}; int b = (int)(o - vm) - 4; for (int z : q) im[n++] = (unsigned short)(b + z); }
    if (n) { logo::p_glBindTexture(GL_TEXTURE_2D, tex[2]); Lista(vm, im, n); }
}
static double Ahora() { static LARGE_INTEGER f = {}; LARGE_INTEGER a; if (!f.QuadPart) QueryPerformanceFrequency(&f); QueryPerformanceCounter(&a); return (double)a.QuadPart / f.QuadPart; }
static double tPrev = 0, dtCuadro = 0, gasto = 0, gastoMax = 0, gastoCuadro = 0; static int nCuadros = 0;
static void Pinta(int capa) {                             // capa 0 = detrás del logo, 1 = delante. Guarda y restaura todo el estado, igual que logo::Dibuja
    using namespace logo; double t0 = Ahora();
    if (capa == 0) { dtCuadro = tPrev > 0 ? t0 - tPrev : 0; tPrev = t0; if (dtCuadro > .4 || dtCuadro < 0) { entra = 0; dtCuadro = 0; } if (dtCuadro > .1) dtCuadro = .1; Prepara(); Avanza(dtCuadro); }   // al volver al menú entra con un fundido
    const int W = panW, H = panH; if (W < 64 || H < 64) return;
    GLint act = 0x84C0, buf = 0, ebuf = 0, prog = 0, mm = GL_MODELVIEW;
    p_glPushAttrib(GL_ALL_ATTRIB_BITS); p_glPushClientAttrib(GL_CLIENT_ALL_ATTRIB_BITS); p_glPixelStorei(GL_UNPACK_ALIGNMENT, 1); p_glPixelStorei(GL_UNPACK_ROW_LENGTH, 0); p_glPixelStorei(GL_UNPACK_SKIP_PIXELS, 0); p_glPixelStorei(GL_UNPACK_SKIP_ROWS, 0); p_glGetIntegerv(GL_MATRIX_MODE, &mm);
    if (x_active) { p_glGetIntegerv(0x84E0, &act); GLint nu = 1; p_glGetIntegerv(0x84E2, &nu); for (int u = (nu > 8 ? 8 : nu) - 1; u >= 0; --u) { atmosfera::x_active(0x84C0 + u); p_glDisable(GL_TEXTURE_1D); p_glDisable(GL_TEXTURE_2D); p_glDisable(0x806F); p_glDisable(0x8513); } }
    if (atmosfera::x_bindBuf) { p_glGetIntegerv(0x8894, &buf); p_glGetIntegerv(0x8895, &ebuf); if (buf) atmosfera::x_bindBuf(0x8892, 0); if (ebuf) atmosfera::x_bindBuf(0x8893, 0); }
    if (atmosfera::x_prog) { p_glGetIntegerv(0x8B8D, &prog); if (prog) atmosfera::x_prog(0); }
    static const GLenum fuera[] = {GL_LIGHTING, GL_FOG, GL_CULL_FACE, GL_ALPHA_TEST, GL_STENCIL_TEST, GL_DEPTH_TEST, GL_TEXTURE_GEN_S, GL_TEXTURE_GEN_T, GL_TEXTURE_GEN_R, GL_TEXTURE_GEN_Q, GL_COLOR_LOGIC_OP, GL_POLYGON_OFFSET_FILL, GL_COLOR_MATERIAL, 0x8458};
    for (GLenum e : fuera) p_glDisable(e);
    static const GLenum mats[] = {GL_NORMAL_ARRAY, GL_INDEX_ARRAY, GL_EDGE_FLAG_ARRAY}; for (GLenum e : mats) p_glDisableClientState(e);
    Texturas(); int vw = ancho ? W : H * 4 / 3, vx = (W - vw) / 2; p_glViewport(vx, 0, vw, H); p_glDisable(GL_SCISSOR_TEST);   // en 4:3, solo la caja del menú (la malla no se sale)
    p_glPolygonMode(GL_FRONT_AND_BACK, GL_FILL); p_glShadeModel(GL_SMOOTH); p_glDepthMask(0); p_glColorMask(1, 1, 1, 1); p_glEnable(GL_BLEND); p_glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA);
    float id[16] = {1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1}, pr[16] = {2 / anchoL, 0, 0, 0, 0, -2 / 480.f, 0, 0, 0, 0, 1, 0, -1, 1, 0, 1};
    p_glMatrixMode(GL_TEXTURE); p_glPushMatrix(); p_glLoadMatrixf(id); p_glMatrixMode(GL_PROJECTION); p_glPushMatrix(); p_glLoadMatrixf(pr); p_glMatrixMode(GL_MODELVIEW); p_glPushMatrix(); p_glLoadMatrixf(id);
    p_glEnable(GL_TEXTURE_2D); p_glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_MODULATE); p_glEnableClientState(GL_VERTEX_ARRAY); p_glEnableClientState(GL_TEXTURE_COORD_ARRAY); p_glEnableClientState(GL_COLOR_ARRAY);
    float g = Rafaga(reloj - .5) * (viento > 1.5f ? 1.5f : viento);
    if (capa == 0) { for (int c = 0; c < DELANTE; ++c) { if (c == RAFAGA) { PintaCapa(c, .55f * g); continue; } PintaCapa(c, capas[c].a * (1 + .18f * g)); } PintaRayos(); PintaMotas(0); }
    else { PintaCapa(DELANTE, capas[DELANTE].a * (1 + .25f * g)); PintaMotas(1); }
    if (extra) extra(capa, dtCuadro);
    p_glMatrixMode(GL_TEXTURE); p_glPopMatrix(); p_glMatrixMode(GL_PROJECTION); p_glPopMatrix(); p_glMatrixMode(GL_MODELVIEW); p_glPopMatrix(); p_glMatrixMode(mm);
    if (prog) atmosfera::x_prog(prog); if (buf) atmosfera::x_bindBuf(0x8892, buf); if (ebuf) atmosfera::x_bindBuf(0x8893, ebuf); if (atmosfera::x_active) atmosfera::x_active(act);
    p_glPopClientAttrib(); p_glPopAttrib();
    gastoCuadro += Ahora() - t0; if (capa == 1) { gasto += gastoCuadro; if (gastoCuadro > gastoMax) gastoMax = gastoCuadro; gastoCuadro = 0; if (++nCuadros == 300) { if (aviso) aviso("atmósfera: CPU %.2f ms de media, %.2f máx. en 300 cuadros", gasto / .3, gastoMax * 1000); nCuadros = 0; gasto = gastoMax = 0; } }
}

// ---- Momento del dibujo ----
static bool camara = false, pase1 = false, finLogo = false, pintada = false, permiso = false; static DWORD tLogo = 0; static int nPol = 0, ultArte = 0, corte = 0, corteSig = 0, nVert = 0; static float caja[4];
static bool Lista_() { return activa && lista == 1 && PreparaGL(); }
static void CierraPoligono() {                            // ¿era del arte? Toca el borde de la pantalla o es grande en los dos sentidos; una letra, nunca
    if (nVert >= 3) { float an = caja[1] - caja[0], al = caja[3] - caja[2], m = anchoL / 2 - 2;
        if ((an > 40 && al > 40) || caja[0] < -m || caja[1] > m || caja[2] < -238 || caja[3] > 238) { ultArte = nPol; if (pintada && pase1) { pintada = false; static int av = 0; if (nPol > corte && av++ < 5 && aviso) aviso("atmósfera: arte después de la niebla (polígono %d), se repite antes del logo", nPol); } } }
    nVert = 0;
}
static void Poligono() {                                  // antes de cada glBegin del juego
    if (!pase1) return; CierraPoligono(); ++nPol;
    if (corte > 1 && nPol == corte && !pintada && permiso && GetTickCount() - tLogo < 150 && Lista_()) { permiso = false; Pinta(0); pintada = true; }   // permiso: como mucho un cuadro de más al salir del menú
}
static void Vertice(const float *v) {                     // valores del juego, sin ampliar; 0,15533 = semialto del menú / distancia
    if (!pase1) return; if (v[2] > -45.f || v[2] < -75.f) return; float k = 240.f / (.15533f * -v[2]), x = v[0] * k, y = v[1] * k;
    if (!nVert++) { caja[0] = caja[1] = x; caja[2] = caja[3] = y; } else { if (x < caja[0]) caja[0] = x; if (x > caja[1]) caja[1] = x; if (y < caja[2]) caja[2] = y; if (y > caja[3]) caja[3] = y; }
}
static void Camara(double r, double n, double f) { if (activa && n > 0 && fabs(r / n - 1.02828) <= .006 && fabs(f - 1100) <= 2) camara = true; }
static void Dibuja(int capa) {                            // al principio de cada glViewport del juego: 0 antes de logo::LogoFinPase(), 1 después
    if (!camara) return; if (capa == 0) { if (GetTickCount() - tLogo >= 150) pintada = false; if (corte != corteSig) { corte = corteSig; static int av = 0; if (av++ < 10 && aviso) aviso("atmósfera: la niebla entra en el polígono %d", corte); } if (!pintada && Lista_()) { Pinta(0); pintada = true; } return; }
    camara = false; finLogo = true; if (pintada && Lista_()) Pinta(1); pintada = false; permiso = true; tLogo = GetTickCount();
}
static void Pase(int w) {                                 // después de lo anterior, con el ancho original del glViewport
    if (!activa) return; if (pase1) { CierraPoligono(); if (ultArte) corteSig = ultArte + 1; } pase1 = !finLogo && w >= 1000; finLogo = false; nPol = ultArte = nVert = 0;
}
static void Iniciar(const char *ini, bool ancho_, float dx, void (*log)(const char *, ...)) {
    aviso = log; activa = GetPrivateProfileIntA("PAD", "Atmosfera", 1, ini) != 0 && GetPrivateProfileIntA("PAD", "MenuFit", 1, ini) == 1; ancho = ancho_; dxLogo = dx; anchoL = ancho ? 853.3333f : 640.f;
    fuerza = GetPrivateProfileIntA("PAD", "AtmosferaFuerza", 100, ini) / 100.f; viento = GetPrivateProfileIntA("PAD", "Viento", 100, ini) / 100.f; if (fuerza < 0) fuerza = 0; if (fuerza > 2) fuerza = 2; if (viento < 0) viento = 0; if (viento > 3) viento = 3;
    if (fuerza == 0) activa = 0; if (activa) CreateThread(0, 0, Genera, 0, 0, 0);
}
}
