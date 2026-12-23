// Transiciones sin saltos (se incluye desde c47_pad.cpp después de c47_nav.h).
//  1) Búferes iguales. Mientras carga la pausa, el mapa o una misión, el juego solo dibuja la barra (glVertex3f) sobre lo que hubiera en el búfer trasero y
//     presenta. Con dos búferes eso alterna los dos últimos fotogramas: blanco/negro (parpadeo) o, andando, dos posiciones de cámara seguidas (parece un
//     zoom que se repite). Tras presentar se copia lo presentado al búfer nuevo, y así la barra avanza sobre una imagen quieta. Ini: Doble=1 (0 = como antes).
//  2) Ampliación ×1,5 solo para la interfaz. La marca «hay menú» dura 200 ms; al cerrar la pausa el mundo 3D se dibujaba esos 200 ms ampliado (zoom de cámara).
#pragma once
#include <initializer_list>
namespace doble {
#define DOBLE_GL(X) X(glPushClientAttrib) X(glPopClientAttrib) X(glColor4f) X(glBlendFunc) X(glPixelStorei) X(glPushAttrib) X(glPopAttrib) X(glMatrixMode) X(glPushMatrix) X(glPopMatrix) X(glLoadIdentity) X(glEnable) X(glDisable) X(glViewport) X(glColorMask) X(glDepthMask) X(glGenTextures) X(glDeleteTextures) \
 X(glBindTexture) X(glTexParameteri) X(glTexImage2D) X(glCopyTexSubImage2D) X(glTexEnvi) X(glBegin) X(glEnd) X(glVertex2f) X(glTexCoord2f) X(glGetIntegerv)
#define X(n) static decltype(&::n) p_##n = 0;
DOBLE_GL(X)
#undef X
static HGLRC (WINAPI *p_ctx)() = 0; static void (WINAPI *p_unidad)(GLenum) = 0;
static bool Funciones() {   // directas de opengl32: no pasan por los ganchos
    static int listo = 0; if (listo) return listo > 0; listo = -1; HMODULE gl = GetModuleHandleA("opengl32.dll"); if (!gl) { listo = 0; return false; }
#define X(n) { FARPROC q = GetProcAddress(gl, #n); if (!q) return false; memcpy(&p_##n, &q, sizeof q); }
    DOBLE_GL(X)
#undef X
    FARPROC q = GetProcAddress(gl, "wglGetCurrentContext"); if (!q) return false; memcpy(&p_ctx, &q, sizeof q);
    PROC (WINAPI *gpa)(LPCSTR) = 0; q = GetProcAddress(gl, "wglGetProcAddress"); if (q) { memcpy(&gpa, &q, sizeof q); PROC u = gpa("glActiveTexture"); memcpy(&p_unidad, &u, sizeof u); }
    listo = 1; return true;
}
static int modo = 1; static GLuint tex = 0; static HGLRC ctx = 0; static int A = 0, L = 0; static bool llena = false;
static long verts = 0;        // glVertex3fv desde la última presentación: 0 = fotograma de carga (solo barra)
static long fr = 1, frArte = 0, frCaja = 0, hechos = 0;
static bool Medida(HDC dc) {
    RECT r; HWND h = WindowFromDC(dc); if (!h || !GetClientRect(h, &r) || r.right < 64 || r.bottom < 64) return false;
    HGLRC c = p_ctx(); if (!c) return false;
    if (c != ctx || r.right != A || r.bottom != L || !tex) {
        if (tex && c == ctx) p_glDeleteTextures(1, &tex);
        ctx = c; A = r.right; L = r.bottom; tex = 0; llena = false; GLint t = 0; p_glGetIntegerv(GL_TEXTURE_BINDING_2D, &t);
        p_glGenTextures(1, &tex); p_glBindTexture(GL_TEXTURE_2D, tex); p_glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST); p_glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
        p_glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, A, L, 0, GL_RGB, GL_UNSIGNED_BYTE, 0); p_glBindTexture(GL_TEXTURE_2D, t);
    }
    return tex != 0;
}
static void Guarda(HDC dc) {   // justo antes de presentar
    llena = false; if (!modo || !Funciones() || !Medida(dc)) return;
    GLint t = 0; p_glGetIntegerv(GL_TEXTURE_BINDING_2D, &t); p_glBindTexture(GL_TEXTURE_2D, tex); p_glCopyTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, 0, 0, A, L); p_glBindTexture(GL_TEXTURE_2D, t); llena = true;
}
static void Repone() {         // justo después: el búfer que toca dibujar parte de la misma imagen
    if (!llena) return; llena = false; ++hechos;
    p_glPushAttrib(GL_ALL_ATTRIB_BITS); if (p_unidad) { p_unidad(0x84C1); p_glDisable(GL_TEXTURE_2D); p_unidad(0x84C0); } GLint mm = 0; p_glGetIntegerv(GL_MATRIX_MODE, &mm);
    p_glMatrixMode(GL_PROJECTION); p_glPushMatrix(); p_glLoadIdentity(); p_glMatrixMode(GL_TEXTURE); p_glPushMatrix(); p_glLoadIdentity(); p_glMatrixMode(GL_MODELVIEW); p_glPushMatrix(); p_glLoadIdentity();
    for (GLenum e : {GL_BLEND, GL_DEPTH_TEST, GL_ALPHA_TEST, GL_LIGHTING, GL_CULL_FACE, GL_FOG, GL_SCISSOR_TEST, GL_STENCIL_TEST}) p_glDisable(e);
    p_glViewport(0, 0, A, L); p_glColorMask(1, 1, 1, 1); p_glDepthMask(0); p_glEnable(GL_TEXTURE_2D); p_glBindTexture(GL_TEXTURE_2D, tex); p_glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_REPLACE);
    p_glBegin(GL_QUADS); for (int i = 0; i < 4; ++i) { float u = i == 1 || i == 2, v = i >= 2; p_glTexCoord2f(u, v); p_glVertex2f(2 * u - 1, 2 * v - 1); } p_glEnd();
    p_glMatrixMode(GL_MODELVIEW); p_glPopMatrix(); p_glMatrixMode(GL_TEXTURE); p_glPopMatrix(); p_glMatrixMode(GL_PROJECTION); p_glPopMatrix(); p_glMatrixMode(mm); p_glPopAttrib();
}
// ¿Lo que se está dibujando es interfaz? El cono de su cámara es siempre 0,4142 (FOV 45); el del mundo es otro. En la duda (arte o caja en este fotograma,
// o el puntero del menú aún en pantalla) se amplía como siempre.
static bool Mundo(double tx) {
    if (tx <= 0 || fabs(tx - 0.41421) < 0.004 || frArte == fr || frCaja == fr) return false;
    static long visto = 0; static bool fuera = false; if (visto != fr) { visto = fr; void *w = g_nav ? NavWindows() : 0; fuera = !w || !Rd<BYTE>(w, 0xD1); }
    return fuera;
}
}
