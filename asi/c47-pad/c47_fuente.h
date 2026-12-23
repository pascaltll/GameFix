// Letras nítidas (FuenteEscala=150..400 en c47-pad.ini; 100 = como el original). Se incluye desde c47_pad.cpp, después de Log() y DLog().
// HitmanDlc lleva FreeType 2 dentro. ZTTFONT (tipo 58) hace FT_Set_Char_Size(FontSize·64, 72 ppp) y dibuja cada letra, la primera vez que se usa,
// en una textura; el rectángulo de la letra mide los mismos píxeles que su dibujo, y el plugin lo amplía ×1,5 con filtro NEAREST: de ahí los escalones.
// Aquí se intercepta la única llamada al «dibujante» de letras (0FD4CD63 -> 0FD4D2D0):
//   1. se deja trabajar al original: medidas, avance y memoria de la letra son las del juego (la maquetación no cambia);
//   2. se vuelve a dibujar la misma letra a tamaño ×K en una textura aparte de 256x256 (tope del renderer) y se cambian solo textura y coordenadas UV;
//   3. se deja FreeType en su tamaño lógico (el juego lo usa para el interletraje).
// El renderer pone NEAREST en cada dibujo de texto: se cambia a LINEAR solo para esas texturas nuevas (glTexParameteri).
// Seguridad: si cualquiera de las firmas de código no coincide, no se escribe nada y queda anotado.
#pragma once
#include <malloc.h>
namespace fuente {
static int esc = 100, hud = 0; static float K = 1.f;
static BYTE *base = 0; static void (*enganchaGL)() = 0;
static LONG nLetras = 0, nFallos = 0;
template <class T> static T &En(void *p, int d) { return *(T *)((char *)p + d); }

typedef void *(__attribute__((thiscall)) *FGlifo)(void *, unsigned);
typedef int (__fastcall *FTam)(void *cara, int ancho, int alto, int ppx, int ppy);
typedef int (__fastcall *FLetra)(void *cara, unsigned letra, int modo);
typedef void (__fastcall *FMover)(void *contorno, int dx, int dy);
typedef int (__fastcall *FTrama)(void *lib, void *contorno, void *mapa);
typedef void *(__attribute__((thiscall)) *FAtlas)(void *);
static FGlifo oGlifo; static FTam ftTam; static FLetra ftLetra; static FMover ftMover; static FTrama ftTrama; static FAtlas nuevoAtlas;

struct Atlas { DWORD id; int x, y, sig, w, h; };                     // la misma estructura del juego (0x18 bytes)
struct Mapa { int filas, ancho, paso; BYTE *px; short grises; char modo, pal; void *paleta; };   // FT_Bitmap
static struct { void *f; Atlas *a; int k; } tabla[64]; static int nTabla = 0;
static int Hueco(void *f) { for (int i = 0; i < nTabla; ++i) if (tabla[i].f == f) return i; int i = nTabla < 64 ? nTabla++ : 0; tabla[i].f = f; tabla[i].a = 0; tabla[i].k = 0; return i; }

// --- OpenGL: qué texturas son nuestras ---
static void (WINAPI *r_TexParam)(unsigned, unsigned, int) = 0;
static void (WINAPI *r_TexSub)(unsigned, int, int, int, int, int, unsigned, unsigned, const void *) = 0;
static void (WINAPI *r_TexImage)(unsigned, int, int, int, int, int, unsigned, unsigned, const void *) = 0;
static unsigned mias[256]; static int nMias = 0; static bool subiendo = false;
static unsigned Atada() { static void (WINAPI *g)(unsigned, int *) = 0; if (!g) g = (void (WINAPI *)(unsigned, int *))GetProcAddress(GetModuleHandleA("opengl32.dll"), "glGetIntegerv"); int t = 0; if (g) g(0x8069, &t); return t; }
static int Mia(unsigned t) { for (int i = 0; i < nMias; ++i) if (mias[i] == t) return i; return -1; }
static void WINAPI h_TexParam(unsigned d, unsigned p, int v) {
    if (v == 0x2600 && d == 0x0DE1 && nMias && (p == 0x2800 || p == 0x2801) && Mia(Atada()) >= 0) v = 0x2601;
    r_TexParam(d, p, v);
}
static void WINAPI h_TexSub(unsigned d, int n, int x, int y, int w, int h, unsigned f, unsigned t, const void *px) {
    r_TexSub(d, n, x, y, w, h, f, t, px);
    if (subiendo && d == 0x0DE1) { unsigned a = Atada(); if (a && Mia(a) < 0 && nMias < 256) { mias[nMias++] = a; DLog("fuente: textura GL %u con filtro lineal (%d)", a, nMias); } }
}
static void WINAPI h_TexImage(unsigned d, int n, int fi, int w, int h, int b, unsigned f, unsigned t, const void *px) {
    if (nMias && d == 0x0DE1 && n == 0) { int i = Mia(Atada()); if (i >= 0) mias[i] = mias[--nMias]; }   // el número se reutiliza para otra textura
    r_TexImage(d, n, fi, w, h, b, f, t, px);
}
static bool EnganchaGL(const char *fn, void **&keep, void *&nw) {   // desde PatchModule
    if (esc <= 100) return false;
    if (!strcmp(fn, "glTexParameteri")) { nw = (void *)h_TexParam; keep = (void **)&r_TexParam; return true; }
    if (!strcmp(fn, "glTexSubImage2D")) { nw = (void *)h_TexSub; keep = (void **)&r_TexSub; return true; }
    if (!strcmp(fn, "glTexImage2D")) { nw = (void *)h_TexImage; keep = (void **)&r_TexImage; return true; }
    return false;
}

static bool EsHud(void *f) {   // las fuentes de «IngameDisplay» (HUD y subtítulos) se dibujan 1:1
    void *q = f; for (int i = 0; i < 8 && q && !IsBadReadPtr(q, 0x48); ++i, q = En<void *>(q, 0x44)) {
        const char *n = En<const char *>(q, 0x34); if (n && !IsBadStringPtrA(n, 128)) for (const char *s = n; *s; ++s) if (!_strnicmp(s, "IngameDisplay", 13)) return true; }
    return false;
}
static int Suelo(float v) { return (int)floorf(v + 0.001f); }
static int Techo(float v) { return (int)ceilf(v - 0.001f); }

// Redibuja la letra a ×K y cambia textura y UV de «g». No toca nada si algo no cuadra.
static bool Nitida(void *f, char *g, unsigned ch, int hueco) {
    void *cara = En<void *>(f, 0x1C0), *lib = En<void *>(f, 0x1BC); const int S = En<int>(f, 0x26C);
    if (!cara || !lib || S < 4 || S > 60) return false;
    int x0 = En<int>(g, 4), x1 = En<int>(g, 8), y0 = En<int>(g, 0xC), y1 = En<int>(g, 0x10); if (x1 <= x0 || y1 <= y0) return false;   // espacio
    if (ftTam(cara, 0, (int)(S * 64 * K + 0.5f), 72, 72)) return false;
    if (ftLetra(cara, ch, En<BYTE>(f, 0x275) ? 0 : 2)) return false;
    char *slot = En<char *>(cara, 0x54); if (!slot || En<DWORD>(slot, 0x48) != 0x6F75746C) return false;   // 'outl'
    float bx = En<int>(slot, 0x20) / 64.f, by = En<int>(slot, 0x24) / 64.f, bw = En<int>(slot, 0x18) / 64.f, bh = En<int>(slot, 0x1C) / 64.f;
    const float tol = 0.15f;   // si la letra grande asoma más de esto (px lógicos), el rectángulo crece 1 px por ese lado
    if (bx / K < x0 - tol) --x0; if ((bx + bw) / K > x1 + tol) ++x1; if (S - by / K < y0 - tol) --y0; if (S - (by - bh) / K > y1 + tol) ++y1;
    int X0 = Suelo(K * x0), X1 = Techo(K * x1), U0 = Suelo(K * (S - y1)), U1 = Techo(K * (S - y0)), w = X1 - X0, h = U1 - U0;
    if (w < 1 || h < 1 || w > 254 || h > 254) return false;
    // sitio en la textura, con 1 px transparente alrededor (la textura nace blanca opaca)
    Atlas *&a = tabla[hueco].a;
    if (a && a->x + w + 2 > a->w) { a->x = 0; a->y = a->sig; }
    if (!a || a->y + h + 2 > a->h) {
        void *ant = En<void *>(f, 0x277); int lado = En<int>(f, 0x270); En<int>(f, 0x270) = 256;
        a = (Atlas *)nuevoAtlas(f); En<int>(f, 0x270) = lado; En<void *>(f, 0x277) = ant; if (!a) return false;
    }
    BYTE *px = (BYTE *)calloc(w + 2, h + 2); if (!px) return false;
    BYTE *b2 = (BYTE *)calloc(w, h); if (!b2) { free(px); return false; }
    Mapa m = {h, w, w, b2, 256, 2, 0, 0}; char *con = slot + 0x6C;
    ftMover(con, -X0 * 64, -U0 * 64); int e = ftTrama(lib, con, &m);
    if (!e) for (int j = 0; j < h; ++j) memcpy(px + (j + 1) * (w + 2) + 1, b2 + j * w, w);
    free(b2); if (e) { free(px); return false; }
    typedef void *(__attribute__((thiscall)) *V0)(void *); typedef void *(__attribute__((thiscall)) *V1)(void *, DWORD);
    typedef int (__attribute__((thiscall)) *VI)(void *); typedef void (__attribute__((thiscall)) *V3)(void *, int, int, DWORD);
    char *sis = *En<char **>(base, 0x1F000C); void *tm = En<void *>(En<void *>(sis, 0x38F9), 0x10);
    void *im = En<V1 *>(tm, 0)[0x2C / 4](tm, a->id); void *su = im ? En<V0 *>(im, 0)[0](im) : 0; if (!su) { free(px); return false; }
    bool corto = En<VI *>(su, 0)[0xC / 4](su) == 1; const DWORD *tono = (const DWORD *)(base + 0x2442B8);   // tono[-c]: color para cobertura c
    V3 pon = En<V3 *>(su, 0)[0x28 / 4];
    for (int j = 0; j < h + 2; ++j) for (int i = 0; i < w + 2; ++i) { const DWORD *t = tono - px[j * (w + 2) + i]; pon(su, a->x + i, a->y + j, corto ? (DWORD) * (const WORD *)t : *t); }
    free(px); subiendo = true; En<V0 *>(im, 0)[1](im); subiendo = false; En<V1 *>(im, 0)[3](im, 1);   // subir y soltar, como el original
    double u0 = (a->x + 1 + K * x0 - X0) / a->w, u1 = (a->x + 1 + K * x1 - X0) / a->w, v0 = (a->y + 1 + U1 - K * (S - y0)) / a->h, v1 = (a->y + 1 + U1 - K * (S - y1)) / a->h;
    const double uv[8] = {u0, v1, u1, v1, u1, v0, u0, v0}; memcpy(g + 0x1C, uv, sizeof uv);
    En<int>(g, 4) = x0; En<int>(g, 8) = x1; En<int>(g, 0xC) = y0; En<int>(g, 0x10) = y1; En<DWORD>(g, 0x5C) = a->id;
    a->x += w + 2; if (a->y + h + 2 > a->sig) a->sig = a->y + h + 2;
    return true;
}
static void *__fastcall h_Glifo(void *f, void *, unsigned ch) {
    bool nueva = En<void *>(f, 0x277) == 0;      // fuente recién creada (la dirección puede ser la de una ya borrada)
    void *g = oGlifo(f, ch); if (!g || !base) return g;
    int i = Hueco(f); if (nueva || !tabla[i].k) { tabla[i].a = 0; tabla[i].k = !hud && EsHud(f) ? 1 : 2; if (enganchaGL) enganchaGL();
        const char *n = En<const char *>(f, 0x34); DLog("fuente: %s, %d px, x%.2f", n && !IsBadStringPtrA(n, 64) ? n : "?", En<int>(f, 0x26C), tabla[i].k == 2 ? K : 1.f); }
    if (tabla[i].k != 2 || !r_TexParam || !r_TexSub) return g;   // sin el filtro lineal no compensa
    bool ok = Nitida(f, (char *)g, ch, i); if (ok) ++nLetras; else if (En<int>(g, 8) > En<int>(g, 4) && ++nFallos < 20) DLog("fuente: letra %u sin redibujar", ch);
    ftTam(En<void *>(f, 0x1C0), 0, En<int>(f, 0x26C) * 64, 72, 72);   // siempre: el interletraje sigue en tamaño lógico
    return g;
}

struct Firma { const char *nom; DWORD rva; const char *hex; };
static const Firma firmas[] = {
    {"sitio", 0x8CD58, "8b5424248b7c2418528bcbe868050000894710"}, {"glifo", 0x8D2D0, "558bec83ec3c"}, {"atlas", 0x8D140, "558bec51"},
    {"tam", 0x1CE120, "83ec0853558bd985db578beac7442410000000000f841e01"}, {"letra", 0x1CD8B0, "568bf185f67509b8320000005ec204008b4e6885c98bc274"},
    {"mover", 0x1D0060, "8b41045633f6663971027e2c5355578b7c24148b288b5804"}, {"trama", 0x1D01F0, "8b44240483ec2085c0750bb81000000083c420c204008078"},
};
static bool Parchear(HMODULE mod) {
    BYTE *b = (BYTE *)mod, *c = b + 0x8CD63;
    if (IsBadReadPtr(b + 0x1D0200, 4)) return false;
    if (c[0] == 0xE8 && c + 5 + *(int *)(c + 1) == (BYTE *)h_Glifo) return true;
    for (const Firma &s : firmas) for (int i = 0; s.hex[2 * i]; ++i) { unsigned v = 0; sscanf(s.hex + 2 * i, "%2x", &v); if (b[s.rva + i] != (BYTE)v) { char t[80]; snprintf(t, sizeof t, "firma «%s»", s.nom); Log("c47-pad: letras NO aplicadas, HitmanDlc distinto (%s)", t); return false; } }
    oGlifo = (FGlifo)(b + 0x8D2D0); nuevoAtlas = (FAtlas)(b + 0x8D140); ftTam = (FTam)(b + 0x1CE120); ftLetra = (FLetra)(b + 0x1CD8B0); ftMover = (FMover)(b + 0x1D0060); ftTrama = (FTrama)(b + 0x1D01F0);
    nTabla = 0; base = b; DWORD old; if (!VirtualProtect(c, 5, PAGE_EXECUTE_READWRITE, &old)) return false;
    *(int *)(c + 1) = (int)((BYTE *)h_Glifo - (c + 5)); VirtualProtect(c, 5, old, &old); FlushInstructionCache(GetCurrentProcess(), c, 5);
    char t[40]; snprintf(t, sizeof t, "x%.2f, HUD %s", K, hud ? "incluido" : "sin tocar"); Log("c47-pad: letras nítidas aplicadas (%s)", t); return true;
}
struct Cad { USHORT l, m; WCHAR *b; }; struct Datos { ULONG f; const Cad *ruta, *nom; void *dir; ULONG tam; };
static void CALLBACK AlCargar(ULONG motivo, const Datos *d, void *) {   // antes de que se ejecute nada de la DLL, y en cada recarga
    if (motivo != 1 || !d || !d->nom || !d->nom->b || d->nom->l != 26) return;
    static const char N[] = "hitmandlc.dlc"; for (int i = 0; i < 13; ++i) { WCHAR a = d->nom->b[i]; if (a >= 'A' && a <= 'Z') a += 32; if (a != (WCHAR)N[i]) return; }
    Parchear((HMODULE)d->dir);
}
static void Iniciar(const char *ini, bool menuAmpliado, bool hudAmpliado, void (*gl)()) {
    esc = GetPrivateProfileIntA("PAD", "FuenteEscala", 100, ini); if (esc > 400) esc = 400;
    int h = GetPrivateProfileIntA("PAD", "FuenteHud", -1, ini); hud = h < 0 ? hudAmpliado : h; if (!menuAmpliado || esc <= 100) { esc = 100; return; }
    K = esc / 100.f; enganchaGL = gl;
    typedef LONG (NTAPI *FReg)(ULONG, void *, void *, void **); static void *ck = 0; FReg reg = (FReg)GetProcAddress(GetModuleHandleA("ntdll.dll"), "LdrRegisterDllNotification");
    if (HMODULE m = GetModuleHandleA("HitmanDlc.dlc")) Parchear(m);
    if (!reg || reg(0, (void *)AlCargar, 0, &ck)) Log("c47-pad: letras: sin aviso de carga de DLL, no se aplican");
}
}
