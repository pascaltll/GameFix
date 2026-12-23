// c47_logo.h — logo giratorio del menú de Hitman: Codename 47 en alta calidad, dibujado en vivo con OpenGL.
// Se integra en c47-pad.asi con tres ganchos (ver parche-c47_pad-ya-fusionado.diff):
//   glFrustum   -> LogoFrustum():  reconoce la cámara del logo (FOV 91,6; fondo 550) y corrige el estirado vertical x1,33 de h1w
//   glVertex3fv -> LogoOculta():   en Logo=2 el logo, los anillos y las nubes originales se colapsan a un punto
//   glViewport  -> LogoFinPase():  al terminar ese pase dibuja el logo HD en el mismo cuadro
// Datos: scripts/c47-logo.bin (lo genera genera_logo.py en el equipo; deriva de la malla del juego, no se publica).
// Humo (con Logo=2): 1 (defecto) = anillo de nubes que rodea la base del logo y gira, como los dos GradientBanding_01 del original; 0 = nada.
// HumoFuerza=100 (opacidad, por ciento), HumoVelocidad=100 (por ciento de la velocidad de giro original).
// Logo=0 nada, 1 solo corrige el aspecto del original, 2 logo HD (sin datos o sin OpenGL suficiente se queda en 1).
#pragma once
#include <windows.h>
#include <GL/gl.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

namespace logo {
static int modo = 2; static float gBanda = 1.1f, gNube = .30f, anchoBanda = 2.4f;   // ajustes de aspecto
static int humo = 1; static float gHumo = 1.f, gVel = 1.f; static bool ancho = false; static int panW = 1280, panH = 720;   // ancho: menú 16:9, el anillo puede salirse de la caja 4:3
static char ruta[MAX_PATH]; static void (*aviso)(const char *, ...) = 0;
static void (*luz)() = 0;   // extras: pases de luz sobre el metal, antes de las nubes
static bool enPase = false; static int vp[4] = {160, 0, 959, 719};                   // último glViewport real

// ---- OpenGL por GetProcAddress: así no pasa por los ganchos ni obliga a enlazar opengl32 ----
#define LOGO_GL(X) X(void,glPushAttrib,(GLbitfield)) X(void,glPopAttrib,()) X(void,glPushClientAttrib,(GLbitfield)) X(void,glPopClientAttrib,()) \
 X(void,glMatrixMode,(GLenum)) X(void,glPushMatrix,()) X(void,glPopMatrix,()) X(void,glLoadIdentity,()) X(void,glLoadMatrixf,(const GLfloat*)) \
 X(void,glFrustum,(GLdouble,GLdouble,GLdouble,GLdouble,GLdouble,GLdouble)) X(void,glEnable,(GLenum)) X(void,glDisable,(GLenum)) \
 X(void,glViewport,(GLint,GLint,GLsizei,GLsizei)) X(void,glClearColor,(GLclampf,GLclampf,GLclampf,GLclampf)) X(void,glClearDepth,(GLclampd)) X(void,glClear,(GLbitfield)) \
 X(void,glColorMask,(GLboolean,GLboolean,GLboolean,GLboolean)) X(void,glDepthMask,(GLboolean)) X(void,glDepthFunc,(GLenum)) X(void,glDepthRange,(GLclampd,GLclampd)) \
 X(void,glBlendFunc,(GLenum,GLenum)) X(void,glShadeModel,(GLenum)) X(void,glPolygonMode,(GLenum,GLenum)) X(void,glColor4f,(GLfloat,GLfloat,GLfloat,GLfloat)) \
 X(void,glGenTextures,(GLsizei,GLuint*)) X(void,glDeleteTextures,(GLsizei,const GLuint*)) X(void,glBindTexture,(GLenum,GLuint)) X(GLboolean,glIsTexture,(GLuint)) X(void,glTexParameteri,(GLenum,GLenum,GLint)) \
 X(void,glTexImage2D,(GLenum,GLint,GLint,GLsizei,GLsizei,GLint,GLenum,GLenum,const void*)) X(void,glPixelStorei,(GLenum,GLint)) X(void,glTexSubImage2D,(GLenum,GLint,GLint,GLint,GLsizei,GLsizei,GLenum,GLenum,const void*)) \
 X(void,glTexEnvi,(GLenum,GLenum,GLint)) X(void,glTexGeni,(GLenum,GLenum,GLint)) X(void,glTexGenfv,(GLenum,GLenum,const GLfloat*)) \
 X(void,glEnableClientState,(GLenum)) X(void,glDisableClientState,(GLenum)) X(void,glVertexPointer,(GLint,GLenum,GLsizei,const void*)) X(void,glNormalPointer,(GLenum,GLsizei,const void*)) \
 X(void,glColorPointer,(GLint,GLenum,GLsizei,const void*)) X(void,glTexCoordPointer,(GLint,GLenum,GLsizei,const void*)) X(void,glDrawElements,(GLenum,GLsizei,GLenum,const void*)) \
 X(void,glBegin,(GLenum)) X(void,glEnd,()) X(void,glVertex2f,(GLfloat,GLfloat)) X(void,glTexCoord2f,(GLfloat,GLfloat)) \
 X(void,glGetIntegerv,(GLenum,GLint*)) X(GLenum,glGetError,()) X(const GLubyte*,glGetString,(GLenum))
#define X(r,n,a) static r (WINAPI *p_##n) a = 0;
LOGO_GL(X)
#undef X
static HGLRC (WINAPI *p_ctx)() = 0; static PROC (WINAPI *p_gpa)(LPCSTR) = 0;
// Extensiones (opcionales: sin ellas se dibuja directo, sin suavizado de bordes)
static void (WINAPI *x_genFb)(int, GLuint *), (WINAPI *x_bindFb)(GLenum, GLuint), (WINAPI *x_delFb)(int, const GLuint *), (WINAPI *x_genRb)(int, GLuint *), (WINAPI *x_bindRb)(GLenum, GLuint), (WINAPI *x_delRb)(int, const GLuint *),
    (WINAPI *x_rbMs)(GLenum, int, GLenum, int, int), (WINAPI *x_fbRb)(GLenum, GLenum, GLenum, GLuint), (WINAPI *x_fbTex)(GLenum, GLenum, GLenum, GLuint, int),
    (WINAPI *x_blit)(int, int, int, int, int, int, int, int, GLbitfield, GLenum), (WINAPI *x_active)(GLenum), (WINAPI *x_bindBuf)(GLenum, GLuint), (WINAPI *x_prog)(GLuint);
static GLenum (WINAPI *x_fbOk)(GLenum);
template <class T> static bool Ext(T &f, const char *a, const char *b = 0) { PROC p = p_gpa(a); if (!p && b) p = p_gpa(b); memcpy(&f, &p, sizeof p); return p != 0; }

#pragma pack(push, 1)
struct Ver { float p[3]; short n[3]; unsigned char ao, x; };
#pragma pack(pop)
static Ver *V = 0; static unsigned *I = 0; static unsigned nv = 0, ni = 0, mw, mh, bw, bh, cw, ch; static unsigned char *D = 0, *mat, *ban, *nub, *col = 0;
static int listo = 0;                                  // 0 sin intentar, 1 cargado, -1 no se puede
static HGLRC ctx = 0; static GLuint tMat = 0, tNub = 0, tAni[2] = {0, 0}, tRes = 0, fbMs = 0, fbRes = 0, rbC = 0, rbD = 0; static int fw = 0, fh = 0; static bool hayFb = false;

// La textura de nubes del juego no casa por los bordes (al desplazarse se ve la costura): en el 20 % de cada borde se funde con ella misma desplazada medio cuadro, y se estira a 0-255.
static void SinCostura() {
    unsigned char *o = (unsigned char *)malloc(cw * ch); if (!o) return; memcpy(o, nub, cw * ch); float mn = 1e9f, mx = -1e9f, md = 0; for (unsigned i = 0; i < cw * ch; ++i) md += o[i]; md /= cw * ch;
    for (int paso = 0; paso < 2; ++paso) for (unsigned y = 0; y < ch; ++y) for (unsigned x = 0; x < cw; ++x) {
        float mx_ = (x + .5f) / cw, my_ = (y + .5f) / ch, a = sinf(1.5707963f * fminf(1, fminf(mx_, 1 - mx_) / .2f)), b = sinf(1.5707963f * fminf(1, fminf(my_, 1 - my_) / .2f)), k = a * a * b * b, q = (1 - a * a) * b * b, u = a * a * (1 - b * b), z = (1 - a * a) * (1 - b * b); unsigned X = (x + cw / 2) % cw, Y = (y + ch / 2) % ch;
        float v = (k * (o[y * cw + x] - md) + q * (o[y * cw + X] - md) + u * (o[Y * cw + x] - md) + z * (o[Y * cw + X] - md)) / sqrtf(k * k + q * q + u * u + z * z);   // la raíz conserva el contraste donde se mezclan
        if (!paso) { if (v < mn) mn = v; if (v > mx) mx = v; } else nub[y * cw + x] = (unsigned char)(255 * (v - mn) / (mx - mn + .01f));
    }
    free(o);
}
static bool Carga() {
    HMODULE gl = GetModuleHandleA("opengl32.dll"); if (!gl) return false;
#define X(r,n,a) { FARPROC q = GetProcAddress(gl, #n); memcpy(&p_##n, &q, sizeof q); if (!q) return false; }
    LOGO_GL(X)
#undef X
    FARPROC q = GetProcAddress(gl, "wglGetCurrentContext"); memcpy(&p_ctx, &q, sizeof q); q = GetProcAddress(gl, "wglGetProcAddress"); memcpy(&p_gpa, &q, sizeof q); if (!p_ctx || !p_gpa) return false;
    FILE *f = fopen(ruta, "rb"); if (!f) { if (aviso) aviso("logo: no se encuentra %s", ruta); return false; }
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET); D = (unsigned char *)malloc(n > 40 ? n : 40); bool ok = n > 40 && fread(D, 1, n, f) == (size_t)n; fclose(f);
    unsigned h[9]; if (ok) memcpy(h, D + 4, 36);
    ok = ok && !memcmp(D, "C47L", 4) && h[0] == 1 && h[1] && h[1] < 200000 && h[2] && h[2] < 2000000 && h[2] % 3 == 0; for (int k = 3; ok && k < 9; ++k) ok = h[k] >= 4 && h[k] <= 2048;
    if (ok) { nv = h[1]; ni = h[2]; mw = h[3]; mh = h[4]; bw = h[5]; bh = h[6]; cw = h[7]; ch = h[8]; ok = (unsigned long)n == 40 + nv * sizeof(Ver) + ni * 4 + mw * mh * 3 + bw * bh + cw * ch; }
    if (ok) { V = (Ver *)(D + 40); I = (unsigned *)(D + 40 + nv * sizeof(Ver)); mat = (unsigned char *)(I + ni); ban = mat + mw * mh * 3; nub = ban + bw * bh; for (unsigned k = 0; ok && k < ni; ++k) ok = I[k] < nv; ok = ok && !(cw & (cw - 1)) && !(ch & (ch - 1)); }
    if (ok) { col = (unsigned char *)malloc(nv * 8); ok = col != 0; }
    if (!ok) { if (aviso) aviso("logo: datos no válidos"); free(D); D = 0; return false; }
    SinCostura();
    for (unsigned k = 0; k < nv; ++k) { float a = V[k].ao / 255.f; col[4 * k] = col[4 * k + 1] = col[4 * k + 2] = (unsigned char)(255 * (.35f + .65f * a)); col[4 * k + 3] = 255; }
    return true;
}
static void Tex(GLuint &t, GLenum fin, GLenum fmt, int w, int h, const void *px, GLint wrap) {
    p_glGenTextures(1, &t); p_glBindTexture(GL_TEXTURE_2D, t); p_glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR); p_glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    p_glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, wrap); p_glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, wrap); p_glTexImage2D(GL_TEXTURE_2D, 0, fin, w, h, 0, fmt, GL_UNSIGNED_BYTE, px);
}
enum { AW = 512, AH = 64 };                            // textura de cada anillo de nubes: vuelta x alto
enum { FB = 0x8D40, RFB = 0x8CA8, DFB = 0x8CA9, RB = 0x8D41, C0 = 0x8CE0, DA = 0x8D00, COMPLETO = 0x8CD5, BORDE = 0x812F };
static void Contexto() {                               // (re)crea los objetos si el juego ha creado otro contexto
    HGLRC c = p_ctx(); if (c == ctx && tMat && p_glIsTexture(tMat)) return;
    ctx = c; fw = fh = 0; tRes = fbMs = fbRes = rbC = rbD = 0;
    Tex(tMat, GL_RGB, GL_RGB, mw, mh, mat, BORDE); Tex(tNub, GL_LUMINANCE, GL_LUMINANCE, cw, ch, nub, GL_REPEAT); 
    for (GLuint &t : tAni) { Tex(t, GL_RGBA, GL_RGBA, AW, AH, 0, BORDE); p_glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT); }
    x_active = 0; Ext(x_active, "glActiveTexture", "glActiveTextureARB"); Ext(x_bindBuf, "glBindBuffer", "glBindBufferARB"); Ext(x_prog, "glUseProgram");
    hayFb = Ext(x_genFb, "glGenFramebuffers") & Ext(x_bindFb, "glBindFramebuffer") & Ext(x_delFb, "glDeleteFramebuffers") & Ext(x_genRb, "glGenRenderbuffers") & Ext(x_bindRb, "glBindRenderbuffer") & Ext(x_delRb, "glDeleteRenderbuffers")
          & Ext(x_rbMs, "glRenderbufferStorageMultisample") & Ext(x_fbRb, "glFramebufferRenderbuffer") & Ext(x_fbTex, "glFramebufferTexture2D") & Ext(x_blit, "glBlitFramebuffer") & Ext(x_fbOk, "glCheckFramebufferStatus");
#ifdef LOGO_SIN_LIENZO
    hayFb = false;                                     // solo para probar el camino sin suavizado
#endif
    if (aviso) aviso("logo: %u vértices, %u triángulos, suavizado %s, %s", nv, ni / 3, hayFb ? "sí" : "no", (const char *)p_glGetString(GL_RENDERER));
}
static bool Lienzo(int w, int h) {                     // lienzo multimuestra + textura; se rehace si cambia el tamaño
    if (!hayFb) return false; if (w == fw && h == fh) return true;
    if (fbMs) { x_delFb(1, &fbMs); x_delFb(1, &fbRes); x_delRb(1, &rbC); x_delRb(1, &rbD); p_glDeleteTextures(1, &tRes); fbMs = 0; }
    GLint mx = 0, fr = 0, fd = 0, rb = 0; p_glGetIntegerv(0x8D57, &mx); p_glGetIntegerv(0x8CA6, &fd); p_glGetIntegerv(0x8CAA, &fr); p_glGetIntegerv(0x8CA7, &rb); int s = mx >= 8 ? 8 : mx >= 4 ? 4 : mx;
    x_genFb(1, &fbMs); x_genFb(1, &fbRes); x_genRb(1, &rbC); x_genRb(1, &rbD);
    x_bindRb(RB, rbC); x_rbMs(RB, s, 0x8058, w, h); x_bindRb(RB, rbD); x_rbMs(RB, s, 0x81A6, w, h); x_bindRb(RB, rb);   // RGBA8 / DEPTH24
    x_bindFb(FB, fbMs); x_fbRb(FB, C0, RB, rbC); x_fbRb(FB, DA, RB, rbD); bool ok = x_fbOk(FB) == COMPLETO;
    Tex(tRes, 0x8058, GL_RGBA, w, h, 0, BORDE); x_bindFb(FB, fbRes); x_fbTex(FB, C0, GL_TEXTURE_2D, tRes, 0); ok = ok && x_fbOk(FB) == COMPLETO;
    x_bindFb(DFB, fd); x_bindFb(RFB, fr); fw = w; fh = h; if (!ok) { hayFb = false; if (aviso) aviso("logo: lienzo incompleto, dibujo directo"); } return ok;
}

// ---- Animación: los mismos giros que los scripts ZGEOM_Spin del original (Speed x 60 grados/s, ejes del padre, orden Z-X-Y) ----
struct M3 { double m[3][3]; };                          // filas = ejes locales en el mundo del juego (x derecha, y arriba, z hacia el fondo)
static void Gira(M3 &a, double rx, double ry, double rz) {
    double cx = cos(rx), sx = sin(rx), cy = cos(ry), sy = sin(ry), cz = cos(rz), sz = sin(rz), t;
    for (auto &r : a.m) { double &x = r[0], &y = r[1], &z = r[2]; t = x * cz - y * sz; y = x * sz + y * cz; x = t; t = y * cx - z * sx; z = y * sx + z * cx; y = t; t = z * sy + x * cy; z = z * cy - x * sy; x = t; }
}
static void Orto(M3 &a) {                               // evita la deriva numérica al girar durante horas
    for (int i = 0; i < 3; ++i) { for (int j = 0; j < i; ++j) { double d = 0; for (int k = 0; k < 3; ++k) d += a.m[i][k] * a.m[j][k]; for (int k = 0; k < 3; ++k) a.m[i][k] -= d * a.m[j][k]; } double l = 0; for (double v : a.m[i]) l += v * v; l = 1 / sqrt(l); for (double &v : a.m[i]) v *= l; }
}
static const double GR = 3.14159265358979 / 180;
static M3 mL = {{{1, 0, 0}, {0, .5, -.8660254}, {0, .8660254, .5}}}, mB[2] = {{{{1, 0, 0}, {0, .9848078, .1736482}, {0, -.1736482, .9848078}}}, {{{1, 0, 0}, {0, .9848078, .1736482}, {0, -.1736482, .9848078}}}};
static const double pL[3] = {-81.9262, -36.3787, -92.1804}, pB[3] = {-81.9262, -36.3265, -99.1399}, camZ = -314.914;
static const double vB[2][3] = {{.13, 2.7, .7}, {-.36, 2.2, .1}}; static double fase = 0;
static void Avanza(double dt) {
    if (dt > .25) dt = .25;                             // tras una carga o una pausa sigue donde estaba
    fase += dt; double k = dt * 60 * GR; Gira(mL, 0, .15 * k, 0); Orto(mL);
    for (int b = 0; b < 2; ++b) { int n = 1 + (int)(dt * 60); for (int i = 0; i < n; ++i) Gira(mB[b], vB[b][0] * k * gVel / n, vB[b][1] * k * gVel / n, vB[b][2] * k * gVel / n); Orto(mB[b]); }
}
static float Banda(double u, double v) {                // textura de la banda, bilineal; fuera del anillo, nada
    if (v <= 0 || v >= 1) return 0; double x = (u - floor(u)) * bw, y = v * (bh - 1); int x0 = (int)x % bw, x1 = (x0 + 1) % bw, y0 = (int)y, y1 = y0 + 1 < (int)bh ? y0 + 1 : y0; float a = (float)(x - floor(x)), b = (float)(y - y0);
    return ((ban[y0 * bw + x0] * (1 - a) + ban[y0 * bw + x1] * a) * (1 - b) + (ban[y1 * bw + x0] * (1 - a) + ban[y1 * bw + x1] * a) * b) / 255.f;
}
// Reflejo de los dos anillos en cada vértice: rayo reflejado contra el cilindro (radio 120, alto 40) de cada anillo. El metal es satinado: se ensancha.
static void Reflejos(unsigned char *c) {
    float L[3][3], B[2][3][3]; for (int i = 0; i < 3; ++i) for (int j = 0; j < 3; ++j) { L[i][j] = (float)mL.m[i][j]; B[0][i][j] = (float)mB[0].m[i][j]; B[1][i][j] = (float)mB[1].m[i][j]; }
    for (unsigned k = 0; k < nv; ++k) {
        const Ver &v = V[k]; float p[3], n[3], d[3], l = 0;
        for (int j = 0; j < 3; ++j) { p[j] = v.p[0] * L[0][j] + v.p[1] * L[1][j] + v.p[2] * L[2][j] + (float)pL[j]; n[j] = (v.n[0] * L[0][j] + v.n[1] * L[1][j] + v.n[2] * L[2][j]) / 32767.f; }
        d[0] = p[0]; d[1] = p[1]; d[2] = p[2] - (float)camZ; l = 1 / sqrtf(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]); float q = 0; for (int j = 0; j < 3; ++j) { d[j] *= l; q += d[j] * n[j]; } for (int j = 0; j < 3; ++j) d[j] -= 2 * q * n[j];
        float s = 0;
        for (int b = 0; b < 2; ++b) {
            float o[3], e[3]; for (int i = 0; i < 3; ++i) { o[i] = e[i] = 0; for (int j = 0; j < 3; ++j) { o[i] += (p[j] - (float)pB[j]) * B[b][i][j]; e[i] += d[j] * B[b][i][j]; } }
            float A = e[0] * e[0] + e[2] * e[2]; if (A < 1e-4f) continue; float H = o[0] * e[0] + o[2] * e[2], C = o[0] * o[0] + o[2] * o[2] - 14400.f, R = H * H - A * C; if (R <= 0) continue;
            float t = (-H + sqrtf(R)) / A; if (t <= 0) continue; float y = o[1] + t * e[1]; if (fabsf(y) >= 20 * anchoBanda) continue;
            s += Banda(atan2f(o[2] + t * e[2], o[0] + t * e[0]) / 6.2831853, .5 - y / (40 * anchoBanda));
        }
        s *= gBanda * (.35f + .65f * v.ao / 255.f); int g = (int)(255 * s); if (g > 255) g = 255; c[4 * k] = (unsigned char)(g * .92f); c[4 * k + 1] = (unsigned char)(g * .97f); c[4 * k + 2] = (unsigned char)g; c[4 * k + 3] = 255;
    }
}
static int Nube(int u, int v); static float Suave(float a, float b, float x);
// ---- Anillo de nubes: geometría de GradientBanding_01 y #0 (cilindro de radio 120 y alto 40 centrado bajo el logo, x2, cada uno con su giro y su bamboleo) ----
// En el original se suman como luz, invisibles sobre blanco: aquí la misma intensidad se usa como opacidad de un humo gris azulado. La textura de cada anillo
// es la banda original (gira con la malla) por un detalle de nubes que va más despacio, para que se lea como humo y no como un parpadeo.
struct VA { float p[3], t[2]; unsigned char c[4]; };
enum { SEG = 72, FIL = 8, CAP = 3 };
static VA aV[2][CAP * (SEG + 1) * (FIL + 1)]; static unsigned short aI[CAP * SEG * FIL * 6]; static unsigned char aT[AW * AH * 4];
static const float ALTO = 30.f;                          // semialto con flecos (el original, 20 con bordes ya difuminados)
static void Anillos() {
    static bool hecho = false; static unsigned char nu[AH][AW], bo[AH]; static short de[AH][AW];
    if (!hecho) {
        hecho = true; int n = 0; for (int c = 0; c < CAP; ++c) for (int j = 0; j < FIL; ++j) for (int i = 0; i < SEG; ++i) { int a = c * (SEG + 1) * (FIL + 1) + j * (SEG + 1) + i, b = a + SEG + 1; int q[6] = {a, b, a + 1, a + 1, b, b + 1}; for (int z : q) aI[n++] = (unsigned short)z; }
        for (int j = 0; j < AH; ++j) { float w = (j + .5f) / AH * 2 - 1; bo[j] = (unsigned char)(255 * Suave(1.f, .55f, fabsf(w)));
            for (int i = 0; i < AW; ++i) { int u = i * (int)(cw * 256) / AW, v = j * (int)(ch * 256) / AH; int g = Nube(u * 2, v * 3 / 5), m = Nube(u * 5 + g * 12, v * 6 / 5 + g * 12 + 9000), f = (g * 160 + m * 96) >> 8;   // vueltas enteras: no hay costura
                nu[j][i] = (unsigned char)(255 * Suave(.10f, .72f, f / 255.f)); de[j][i] = (short)((m - 128) * 14 / 128); } }
    }
    for (int b = 0; b < 2; ++b) {
        double giro = (1 - fmod(fase * (vB[b][1] * 60 - 28) * gVel / 360 + b * .37, 1.0)) * AW; int d0 = (int)giro, fr = (int)((giro - d0) * 256);   // el detalle gira a 28 grados/s en el mundo
        for (int j = 0; j < AH; ++j) for (int i = 0; i < AW; ++i) {
            int k0 = (i + d0) & (AW - 1), k1 = (k0 + 1) & (AW - 1), n = (nu[j][k0] * (256 - fr) + nu[j][k1] * fr) >> 8, d = (de[j][k0] * (256 - fr) + de[j][k1] * fr) / 256;
            int y = (int)bh / 2 + (int)((j - AH / 2) * (ALTO / 20.f) * bh / AH) + d, a = 0; if (y >= 0 && y < (int)bh) a = ban[y * bw + i * bw / AW] * 583 >> 8;   // 112 (máximo de la banda) -> 255
            a = a * (70 + n * 185 / 255) / 255 * bo[j] / 255; unsigned char *q = aT + 4 * (j * AW + i); q[0] = q[1] = q[2] = q[3] = (unsigned char)(a > 255 ? 255 : a);
        }
        p_glBindTexture(GL_TEXTURE_2D, tAni[b]); p_glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, AW, AH, GL_RGBA, GL_UNSIGNED_BYTE, aT);
        VA *o = aV[b]; float M[3][3]; for (int i = 0; i < 3; ++i) for (int j = 0; j < 3; ++j) M[i][j] = (float)mB[b].m[i][j];
        for (int c = 0; c < CAP; ++c) for (int j = 0; j <= FIL; ++j) for (int i = 0; i <= SEG; ++i, ++o) {
            float an = 6.2831853f * i / SEG, cs = cosf(an), sn = sinf(an), R = 113.f + 7 * c, l[3] = {R * cs, ALTO * (2.f * j / FIL - 1), R * sn}, w[3], nx[3];
            for (int k = 0; k < 3; ++k) { w[k] = l[0] * M[0][k] + l[1] * M[1][k] + l[2] * M[2][k] + (float)pB[k]; nx[k] = cs * M[0][k] + sn * M[2][k]; }
            float z = w[2] - (float)camZ, q = fabsf(nx[0] * w[0] + nx[1] * w[1] + nx[2] * z) / sqrtf(w[0] * w[0] + w[1] * w[1] + z * z), yp = w[1] / (z * .7712f), cerca = Suave(230.f, 100.f, z);
            float a = .54f * gHumo * Suave(.02f, .60f, q) * Suave(-.86f, -.62f, yp) * (1 - .10f * cerca);   // se apaga de canto, y antes de la franja negra de abajo
            if (a > 1) a = 1; o->p[0] = w[0]; o->p[1] = w[1]; o->p[2] = -z; o->t[0] = .75f + (float)i / SEG; o->t[1] = (float)j / FIL;
            o->c[0] = (unsigned char)(255 * a * (.44f + .20f * cerca)); o->c[1] = (unsigned char)(255 * a * (.49f + .20f * cerca)); o->c[2] = (unsigned char)(255 * a * (.56f + .19f * cerca)); o->c[3] = (unsigned char)(255 * a);
        }
    }
}
static void PintaAnillos() {                             // después del metal, con su profundidad: por detrás lo tapa el logo y por delante lo vela
    p_glMatrixMode(GL_TEXTURE); p_glPushMatrix(); p_glLoadIdentity(); p_glMatrixMode(GL_MODELVIEW); p_glPushMatrix(); p_glLoadIdentity(); p_glColorMask(1, 1, 1, 1); p_glDepthMask(0); p_glEnable(GL_BLEND); p_glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA);
    p_glDisableClientState(GL_NORMAL_ARRAY); p_glEnableClientState(GL_COLOR_ARRAY); p_glEnableClientState(GL_TEXTURE_COORD_ARRAY); p_glEnable(GL_TEXTURE_2D); p_glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_MODULATE);
    for (int b = 0; b < 2; ++b) { p_glBindTexture(GL_TEXTURE_2D, tAni[b]); p_glVertexPointer(3, GL_FLOAT, sizeof(VA), aV[b]->p); p_glTexCoordPointer(2, GL_FLOAT, sizeof(VA), aV[b]->t); p_glColorPointer(4, GL_UNSIGNED_BYTE, sizeof(VA), aV[b]->c); p_glDrawElements(GL_TRIANGLES, CAP * SEG * FIL * 6, GL_UNSIGNED_SHORT, aI); }
    p_glDisableClientState(GL_TEXTURE_COORD_ARRAY); p_glDisable(GL_BLEND); p_glPopMatrix(); p_glMatrixMode(GL_TEXTURE); p_glPopMatrix(); p_glMatrixMode(GL_MODELVIEW);
}
// (x,y,w,h): dónde se dibuja. (bx,by,bw_,bh_): la caja 4:3 del juego, que fija el centro y la escala aunque el lienzo sea mayor.
static void Escena(int x, int y, int w, int h, int bx, int by, int bw_, int bh_) {
    const double tv = 1.028278 * .75, e = 5 * tv / (bh_ / 2.0), mx = bx + bw_ / 2.0, my = by + bh_ / 2.0;   // vertical fijo, como en 4:3
    p_glViewport(x, y, w, h); p_glMatrixMode(GL_PROJECTION); p_glLoadIdentity(); p_glFrustum((x - mx) * e, (x + w - mx) * e, (y - my) * e, (y + h - my) * e, 5, 1100);
    float mv[16] = {0}; for (int i = 0; i < 3; ++i) { mv[4 * i] = (float)mL.m[i][0]; mv[4 * i + 1] = (float)mL.m[i][1]; mv[4 * i + 2] = -(float)mL.m[i][2]; } mv[12] = (float)pL[0]; mv[13] = (float)pL[1]; mv[14] = -(float)(pL[2] - camZ); mv[15] = 1;
    p_glMatrixMode(GL_MODELVIEW); p_glLoadMatrixf(mv);
    p_glEnable(GL_DEPTH_TEST); p_glDepthFunc(GL_LEQUAL); p_glDepthMask(1); p_glDepthRange(0, 1); p_glColorMask(1, 1, 1, 1); p_glShadeModel(GL_SMOOTH);
    p_glEnableClientState(GL_VERTEX_ARRAY); p_glVertexPointer(3, GL_FLOAT, sizeof(Ver), V->p); p_glEnableClientState(GL_NORMAL_ARRAY); p_glNormalPointer(GL_SHORT, sizeof(Ver), V->n);
    p_glEnableClientState(GL_COLOR_ARRAY); p_glColorPointer(4, GL_UNSIGNED_BYTE, 0, col); p_glEnable(GL_NORMALIZE);
    // 1) metal: mapa de reflejo esférico x sombra propia
    p_glEnable(GL_TEXTURE_2D); p_glBindTexture(GL_TEXTURE_2D, tMat); p_glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_MODULATE);
    p_glMatrixMode(GL_TEXTURE); p_glPushMatrix(); p_glLoadIdentity();
    p_glTexGeni(GL_S, GL_TEXTURE_GEN_MODE, GL_SPHERE_MAP); p_glTexGeni(GL_T, GL_TEXTURE_GEN_MODE, GL_SPHERE_MAP); p_glEnable(GL_TEXTURE_GEN_S); p_glEnable(GL_TEXTURE_GEN_T);
    p_glDisable(GL_BLEND); p_glDrawElements(GL_TRIANGLES, ni, GL_UNSIGNED_INT, I);
    // 2) y 3) suman luz sin tocar el alfa: anillos por vértice y velo de nubes (proyectado, sube 0,1 vueltas/s como ScrollTexture)
    p_glColorMask(1, 1, 1, 0); p_glDepthMask(0); p_glEnable(GL_BLEND); p_glBlendFunc(GL_ONE, GL_ONE);
    p_glDisable(GL_TEXTURE_2D); Reflejos(col + 4 * nv); p_glColorPointer(4, GL_UNSIGNED_BYTE, 0, col + 4 * nv); p_glDrawElements(GL_TRIANGLES, ni, GL_UNSIGNED_INT, I);
    p_glDisableClientState(GL_COLOR_ARRAY); p_glColor4f(gNube * .45f, gNube * .45f, gNube * .45f, 1); p_glEnable(GL_TEXTURE_2D); p_glBindTexture(GL_TEXTURE_2D, tNub);
    float ps[4] = {-1 / 280.f, 0, 0, 0}, pt[4] = {0, -1 / 280.f, 0, (float)fmod(.1 * fase, 1.0)}, id[16] = {1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1};
    p_glMatrixMode(GL_MODELVIEW); p_glPushMatrix(); p_glLoadMatrixf(id); p_glTexGenfv(GL_S, GL_EYE_PLANE, ps); p_glTexGenfv(GL_T, GL_EYE_PLANE, pt); p_glPopMatrix();
    p_glTexGeni(GL_S, GL_TEXTURE_GEN_MODE, GL_EYE_LINEAR); p_glTexGeni(GL_T, GL_TEXTURE_GEN_MODE, GL_EYE_LINEAR); p_glDrawElements(GL_TRIANGLES, ni, GL_UNSIGNED_INT, I);
    p_glMatrixMode(GL_TEXTURE); p_glPopMatrix(); p_glMatrixMode(GL_MODELVIEW); p_glColorMask(1, 1, 1, 1); p_glDisable(GL_TEXTURE_GEN_S); p_glDisable(GL_TEXTURE_GEN_T); p_glDisable(GL_BLEND);
    if (luz) luz();
    if (humo) PintaAnillos();
}
// ---- Nube con la textura del original y rectángulo final ----
// En enteros: en 32 bits sin SSE la versión con decimales era ~50 veces más lenta. Coordenadas en 1/256 de texel.
static inline int Nube(int u, int v) {                  // textura de nubes 0-255, bilineal, en mosaico (lados potencia de 2, comprobado al cargar)
    int a = u & 255, b = v & 255, x0 = (u >> 8) & (cw - 1), x1 = (x0 + 1) & (cw - 1); const unsigned char *f = nub + ((v >> 8) & (ch - 1)) * cw, *g = nub + (((v >> 8) + 1) & (ch - 1)) * cw;
    return ((f[x0] * (256 - a) + f[x1] * a) * (256 - b) + (g[x0] * (256 - a) + g[x1] * a) * b) >> 16;
}
static float Suave(float a, float b, float x) { x = (x - a) / (b - a); x = x < 0 ? 0 : x > 1 ? 1 : x; return x * x * (3 - 2 * x); }
static void Lamina(GLuint t, float x0, float y0, float x1, float y1) {   // rectángulo con textura de alfa ya multiplicado, en -1..1 del cuadro
    p_glMatrixMode(GL_PROJECTION); p_glLoadIdentity(); p_glMatrixMode(GL_MODELVIEW); p_glLoadIdentity(); p_glMatrixMode(GL_TEXTURE); p_glPushMatrix(); p_glLoadIdentity();
    p_glDisable(GL_DEPTH_TEST); p_glDepthMask(0); p_glEnable(GL_BLEND); p_glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA); p_glColorMask(1, 1, 1, 1); p_glEnable(GL_TEXTURE_2D); p_glBindTexture(GL_TEXTURE_2D, t); p_glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_REPLACE); p_glColor4f(1, 1, 1, 1);
    p_glBegin(GL_QUADS); p_glTexCoord2f(0, 0); p_glVertex2f(x0, y0); p_glTexCoord2f(1, 0); p_glVertex2f(x1, y0); p_glTexCoord2f(1, 1); p_glVertex2f(x1, y1); p_glTexCoord2f(0, 1); p_glVertex2f(x0, y1); p_glEnd(); p_glPopMatrix();
}
static void Dibuja(double dt) {
    Avanza(dt); int x = vp[0], y = vp[1], w = vp[2], h = vp[3]; if (w < 64 || h < 64 || w > 8192 || h > 8192) return;
    GLint act = 0x84C0, buf = 0, ebuf = 0, prog = 0, mm = GL_MODELVIEW, fd = 0, fr = 0;
    p_glPushAttrib(GL_ALL_ATTRIB_BITS); p_glPushClientAttrib(GL_CLIENT_ALL_ATTRIB_BITS); p_glPixelStorei(GL_UNPACK_ALIGNMENT, 1); p_glPixelStorei(GL_UNPACK_ROW_LENGTH, 0); p_glPixelStorei(GL_UNPACK_SKIP_PIXELS, 0); p_glPixelStorei(GL_UNPACK_SKIP_ROWS, 0);
    Contexto(); p_glGetIntegerv(GL_MATRIX_MODE, &mm);
    if (x_active) { p_glGetIntegerv(0x84E0, &act); GLint nu = 1; p_glGetIntegerv(0x84E2, &nu); for (int u = (nu > 8 ? 8 : nu) - 1; u >= 0; --u) { x_active(0x84C0 + u); p_glDisable(GL_TEXTURE_1D); p_glDisable(GL_TEXTURE_2D); p_glDisable(0x806F); p_glDisable(0x8513); } }
    if (x_bindBuf) { p_glGetIntegerv(0x8894, &buf); p_glGetIntegerv(0x8895, &ebuf); if (buf) x_bindBuf(0x8892, 0); if (ebuf) x_bindBuf(0x8893, 0); }
    if (x_prog) { p_glGetIntegerv(0x8B8D, &prog); if (prog) x_prog(0); }
    static const GLenum fuera[] = {GL_LIGHTING, GL_FOG, GL_CULL_FACE, GL_ALPHA_TEST, GL_STENCIL_TEST, GL_SCISSOR_TEST, GL_BLEND, GL_TEXTURE_GEN_S, GL_TEXTURE_GEN_T, GL_TEXTURE_GEN_R, GL_TEXTURE_GEN_Q, GL_COLOR_LOGIC_OP, GL_POLYGON_OFFSET_FILL, GL_COLOR_MATERIAL, 0x8458};
    for (GLenum e : fuera) p_glDisable(e);
    static const GLenum mats[] = {GL_VERTEX_ARRAY, GL_NORMAL_ARRAY, GL_COLOR_ARRAY, GL_TEXTURE_COORD_ARRAY, GL_INDEX_ARRAY, GL_EDGE_FLAG_ARRAY}; for (GLenum e : mats) p_glDisableClientState(e);
    p_glPolygonMode(GL_FRONT_AND_BACK, GL_FILL); p_glMatrixMode(GL_PROJECTION); p_glPushMatrix(); p_glMatrixMode(GL_MODELVIEW); p_glPushMatrix();
    if (humo) Anillos();
    int X = x, Y = y, A = w, L = h; if (ancho && humo && panW > w && panH >= h) { X = 0; Y = 0; A = panW; L = panH; }   // en 16:9 el lienzo es toda la pantalla: el anillo no se corta en el borde de la caja
    if (Lienzo(A, L)) {
        p_glGetIntegerv(0x8CA6, &fd); p_glGetIntegerv(0x8CAA, &fr); x_bindFb(FB, fbMs); p_glColorMask(1, 1, 1, 1); p_glDepthMask(1); p_glClearColor(0, 0, 0, 0); p_glClearDepth(1); p_glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT); p_glEnable(0x809D);
        p_glPushAttrib(GL_VIEWPORT_BIT); Escena(0, 0, A, L, x - X, y - Y, w, h); p_glPopAttrib(); x_bindFb(RFB, fbMs); x_bindFb(DFB, fbRes); x_blit(0, 0, A, L, 0, 0, A, L, GL_COLOR_BUFFER_BIT, GL_NEAREST); x_bindFb(DFB, fd); x_bindFb(RFB, fr);
        // los bordes suavizados llegan con el alfa ya multiplicado
        p_glViewport(X, Y, A, L); Lamina(tRes, -1, -1, 1, 1);
    } else { p_glDepthMask(1); p_glClearDepth(1); p_glClear(GL_DEPTH_BUFFER_BIT); Escena(X, Y, A, L, x, y, w, h); }
    p_glMatrixMode(GL_PROJECTION); p_glPopMatrix(); p_glMatrixMode(GL_MODELVIEW); p_glPopMatrix(); p_glMatrixMode(mm);
    if (prog) x_prog(prog); if (buf) x_bindBuf(0x8892, buf); if (ebuf) x_bindBuf(0x8893, ebuf); if (x_active) x_active(act);
    p_glPopClientAttrib(); p_glPopAttrib();
}

// ---- Ganchos ----
static void LogoInicio(const char *dir, const char *ini, void (*log)(const char *, ...)) {
    aviso = log; snprintf(ruta, sizeof ruta, "%sc47-logo.bin", dir); modo = GetPrivateProfileIntA("PAD", "Logo", 2, ini);
    humo = GetPrivateProfileIntA("PAD", "Humo", 1, ini); gHumo = GetPrivateProfileIntA("PAD", "HumoFuerza", 100, ini) / 100.f; if (gHumo <= 0) humo = 0;
    gVel = GetPrivateProfileIntA("PAD", "HumoVelocidad", 100, ini) / 100.f; ancho = GetPrivateProfileIntA("PAD", "Ancho", 0, ini) != 0 && GetPrivateProfileIntA("PAD", "MenuFit", 1, ini) != 0;
    gBanda = GetPrivateProfileIntA("PAD", "LogoAnillos", 110, ini) / 100.f; gNube = GetPrivateProfileIntA("PAD", "LogoNubes", 30, ini) / 100.f;
}
static void LogoViewport(int x, int y, int w, int h) { vp[0] = x; vp[1] = y; vp[2] = w; vp[3] = h; if (x == 0 && y == 0 && w >= 1000) { panW = w; panH = h; } }   // valores finales, después de la ampliación
// Devuelve true si ha cambiado el cono. La cámara del logo es la única con tan(FOV/2)=1,0283 y fondo 2x550.
static bool LogoFrustum(double &l, double &r, double &b, double &t, double n, double f) {
    if (modo <= 0 || n <= 0 || fabs(r / n - 1.02828) > .006 || fabs(f - 1100) > 2) return false;
    if (modo >= 2 && listo == 0) listo = Carga() ? 1 : -1;
    enPase = true; double k = r * vp[3] / vp[2]; if (vp[2] <= 0 || vp[3] <= 0) return false; b = -k; t = k; return true;
}
static bool LogoOculta() { return enPase && modo >= 2 && listo == 1; }
static void LogoFinPase() {                              // llamar al principio de cada glViewport del juego
    if (!enPase) return; enPase = false; if (modo < 2 || listo != 1) return;
    static LARGE_INTEGER fr = {}, an = {}; LARGE_INTEGER a; if (!fr.QuadPart) QueryPerformanceFrequency(&fr); QueryPerformanceCounter(&a);
    double dt = an.QuadPart ? (double)(a.QuadPart - an.QuadPart) / fr.QuadPart : 0; an = a; Dibuja(dt);
}
}
