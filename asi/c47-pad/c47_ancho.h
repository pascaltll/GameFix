// Menús 16:9 de verdad (Ancho=1 en c47-pad.ini). Se incluye desde c47_pad.cpp, después de Log().
// Lienzo lógico 853,33x480: el cuadro 640x480 del juego + 213,33. El plugin ya amplía ×(alto/480); aquí se ancla el menú al borde izquierdo:
//   - ZSTATECONTROLLER::Init (HitmanDlc) coloca la raíz de todas las pantallas en ((W-640)/2,(H-480)/2). Se intercepta esa llamada a SetPos y se resta
//     106,67 a X. Al mover la RAÍZ se mueven juntos arte, botones creados por código, textos y zonas de clic (se calculan con la posición global).
//   - El portátil (su raíz cuelga de «AllLevels/LapTopMain.zip») NO se mueve: allí el marco ancho lleva x=-106,67 en la escena y todo lo demás sigue centrado.
//   - La presentación de la misión (*_Pre.zip) tampoco se mueve: ver h_Estado. Su imagen ancha lleva x=-106,67 en la escena.
//   - ZFRAME (cuadros de diálogo) se centra a mano con (W-640)/2: se le devuelven los 106,67.
// Seguridad: solo se escribe si los bytes de alrededor son EXACTAMENTE los conocidos (HitmanDlc.dlc sha256 201af466…1cd7c1); si no, queda anotado y no se toca nada.
#pragma once
static int g_ancho = 0, g_anchoLogo = 0; static float g_hudK = 1.f;
static volatile bool g_izq = false;          // la última pantalla cargada está anclada a la izquierda (menú u Opciones, no portátil)
static float g_raizPos[3]; static void *volatile g_raiz = 0;            // su ZSTATECONTROLLER
static const float ANCHO_DX = 320.f / 3.f;   // (853,33-640)/2
static double g_tx = 0, g_ty = 0;            // tangentes de la cámara en curso (glFrustum): 0,4142 = InterfaceCamera (FOV 45)

typedef void (__attribute__((thiscall)) *PSetPos)(void *, float *);
static void SetPosReal(void *o, float *p) { (*(PSetPos **)o)[0x14C / 4](o, p); }
static const char *NomDe(void *o) { char **n = (char **)((char *)o + 0x34); if (IsBadReadPtr(n, 4) || !*n || IsBadStringPtrA(*n, 128)) return ""; return *n; }
static void *PadreDe(void *o) { void **p = (void **)((char *)o + 0x44); return IsBadReadPtr(p, 4) ? 0 : *p; }
static bool EsPortatil(const char *s) { for (; *s; ++s) if (!_strnicmp(s, "laptop", 6)) return true; return false; }

static void __fastcall h_Raiz(void *o, void *, float *p) {
    char cad[400]; int n = snprintf(cad, sizeof cad, "%s", NomDe(o)); bool lap = false; void *q = o;
    for (int i = 0; i < 8 && (q = PadreDe(q)) != 0; ++i) { const char *s = NomDe(q); if (EsPortatil(s)) lap = true; if (n > 0 && n < (int)sizeof cad - 80) n += snprintf(cad + n, sizeof cad - n, " < %.60s", s); }
    g_izq = !lap; g_raiz = lap ? 0 : o; if (!lap) p[0] -= ANCHO_DX; memcpy(g_raizPos, p, 12);
    if (n > 0 && n < (int)sizeof cad - 40) snprintf(cad + n, sizeof cad - n, " => %s x=%.2f", lap ? "portatil" : "izquierda", p[0]);
    Log("c47-pad: pantalla %s", cad); SetPosReal(o, p);
}
// Cada pantalla (estado) se da de alta en ZSTATECONTROLLER con vt+0x498(estado), después de colocar la raíz. La raíz de la presentación se llama igual que la del menú,
// así que solo aquí se sabe cuál es: si entra «StatePreScene», la raíz vuelve al centro antes de colgarle el estado. Se sustituye la entrada de la tabla virtual.
static void *r_Estado = 0;
static void __fastcall h_Estado(void *c, void *, void *est) {
    void **g = (void **)((char *)est + 8);
    if (g_izq && c == g_raiz && !IsBadReadPtr(g, 4) && *g && !_stricmp(NomDe(*g), "StatePreScene")) {
        g_raizPos[0] += ANCHO_DX; SetPosReal(c, g_raizPos); g_izq = false; g_raiz = 0; char t[16]; snprintf(t, sizeof t, "%.2f", g_raizPos[0]); Log("c47-pad: pantalla StatePreScene => presentacion, raiz centrada x=%s", t);
    }
    ((void (__attribute__((thiscall)) *)(void *, void *))r_Estado)(c, est);
}
static int ParchearEstado(BYTE *b) {   // vtable ZSTATECONTROLLER en RVA 1F5E38, entrada 0x498 → RVA 6DE90
    void **e = (void **)(b + 0x1F5E38 + 0x498); static const BYTE F[] = {0x56, 0x8B, 0x74, 0x24, 0x08, 0x57, 0x8B, 0xF9, 0x8B, 0x8F, 0xB1, 0, 0, 0}; DWORD old;
    if (IsBadReadPtr(e, 4)) return 0; if (*e == (void *)h_Estado) return 2;
    if (*e != b + 0x6DE90 || memcmp(*e, F, sizeof F) || !VirtualProtect(e, 4, PAGE_READWRITE, &old)) return 0;
    r_Estado = *e; *e = (void *)h_Estado; VirtualProtect(e, 4, old, &old); return 1;
}
extern "C" void __fastcall h_CuadroC(void *o, void *, float *p, int ejes) {
    if (ejes & 1) { void *r = g_raiz, *q = o; for (int i = 0; r && i < 10 && q; ++i, q = PadreDe(q)) if (q == r) { p[0] += ANCHO_DX; break; } }
    SetPosReal(o, p);
}
__attribute__((naked)) static void h_Cuadro() { __asm__("movl 4(%esp),%eax\n\tpushl %ebx\n\tpushl %eax\n\tcall @h_CuadroC@16\n\tret $4"); }   // EBX = ejes que se centran (bit 0 = X)

// RVA de la llamada (6 bytes FF 9x 4C 01 00 00 → E8 rel32 90) y firma del código que la rodea
struct Sitio { const char *nom; DWORD ini; const char *firma; DWORD call; void *a; };
static const Sitio g_sitios[] = {
    {"raiz", 0x6DA57, "2d80020000992bc2d1f88944240cdb44240cd95c24108b018b401d2de0010000992bc28b16d1f88944240cdb44240c8d442410508bced95c2418ff924c010000", 0x6DA91, (void *)h_Raiz},
    {"cuadro", 0x5CD5D, "8b0f8b49198bc1992bc2d1f8894424288d8180fdffffdb442428992bc2d1f8d864241889442428da642428d95c240cf6c302742f8b178b4a1d8bc1992bc2d1f8894424288d8120feffffdb442428992bc2d1f8d864241c89442428da642428d95c24108b068d4c240c518bceff904c0100005f5e5b83c418c20400", 0x5CDC9, (void *)h_Cuadro},
};
static int ParchearSitio(BYTE *b, const Sitio &s) {   // 1 = escrito, 2 = ya estaba, 0 = no coincide
    int n = (int)strlen(s.firma) / 2; BYTE *c = b + s.call; if (IsBadReadPtr(b + s.ini, n)) return 0;
    if (c[0] == 0xE8 && c + 5 + *(int *)(c + 1) == (BYTE *)s.a) return 2;
    for (int i = 0; i < n; ++i) { unsigned v = 0; sscanf(s.firma + 2 * i, "%2x", &v); if (b[s.ini + i] != (BYTE)v) return 0; }
    DWORD old; if (!VirtualProtect(c, 6, PAGE_EXECUTE_READWRITE, &old)) return 0;
    c[0] = 0xE8; *(int *)(c + 1) = (int)((BYTE *)s.a - (c + 5)); c[5] = 0x90;
    VirtualProtect(c, 6, old, &old); FlushInstructionCache(GetCurrentProcess(), c, 6); return 1;
}
// Botones que el código alinea a la derecha en x=630 (fila inferior del menú, Sí/No, Ok/Cancel de perfiles, niveles y partida nueva) y el texto de versión:
// solo existen en Intro.zip. Pasan a x=843,33 (853,33-10) para quedar junto al borde derecho real. {RVA de la firma, firma, posición del float}
struct Derecha { DWORD rva; const char *firma; int pos; };
static const Derecha g_der[] = {
    {0x611A3, "c744240800801d44c744240c0000c843c74424100000a040", 4}, {0x61B9A, "c744240800801d44c744240c0000c843c74424100000a040", 4},
    {0x613CB, "8b066a0068000020426800801d448bceff90b0040000", 10},    {0x7BFBF, "c744240400801d44c74424080000c843c744240c0000a040", 4},
    {0x7D5AD, "c744240400801d44c74424080000c843c744240c0000a040", 4}, {0x7E008, "c744240800801d44c744240c0000c843c74424100000a040", 4},
};
static int ParchearDerecha(BYTE *b) {
    int hechos = 0; const float x = 640.f + 2 * ANCHO_DX - 10.f;
    for (const Derecha &d : g_der) {
        int n = (int)strlen(d.firma) / 2; bool ok = !IsBadReadPtr(b + d.rva, n);
        for (int i = 0; ok && i < n; ++i) { unsigned v = 0; sscanf(d.firma + 2 * i, "%2x", &v); ok = b[d.rva + i] == (BYTE)v; }
        DWORD old; if (!ok || !VirtualProtect(b + d.rva + d.pos, 4, PAGE_EXECUTE_READWRITE, &old)) continue;
        memcpy(b + d.rva + d.pos, &x, 4); VirtualProtect(b + d.rva + d.pos, 4, old, &old); FlushInstructionCache(GetCurrentProcess(), b + d.rva, n); ++hechos;
    }
    return hechos;
}
static bool ParchearDlc(HMODULE m) {
    // o todo o nada: sin la raíz desplazada no tiene sentido corregir los cuadros
    int r = ParchearSitio((BYTE *)m, g_sitios[0]), q = r ? ParchearSitio((BYTE *)m, g_sitios[1]) : 0;
    if (r == 1 || !r) { char t[96]; snprintf(t, sizeof t, "raiz=%d cuadro=%d derecha=%d/6 presentacion=%d", r, q, r == 1 ? ParchearDerecha((BYTE *)m) : 0, r ? ParchearEstado((BYTE *)m) : 0); Log(r ? "c47-pad: ancho aplicado (%s)" : "c47-pad: ancho NO aplicado, HitmanDlc distinto (%s)", t); }
    return r != 0;
}
// Aviso de carga de DLL (ntdll): se parchea antes de que se ejecute nada de HitmanDlc, también si el motor la descarga y la vuelve a cargar al cambiar de misión.
struct LdrCad { USHORT l, m; WCHAR *b; }; struct LdrDatos { ULONG f; const LdrCad *ruta, *base; void *dir; ULONG tam; };
static void CALLBACK AlCargar(ULONG motivo, const LdrDatos *d, void *) {
    if (motivo != 1 || !d || !d->base || !d->base->b) return;
    static const WCHAR N[] = L"HitmanDlc.dlc"; if (d->base->l / 2 != 13) return;
    for (int i = 0; i < 13; ++i) { WCHAR a = d->base->b[i], b = N[i]; if (a >= 'A' && a <= 'Z') a += 32; if (b >= 'A' && b <= 'Z') b += 32; if (a != b) return; }
    ParchearDlc((HMODULE)d->dir);
}
static DWORD WINAPI VigilaDlc(LPVOID) {   // respaldo si el aviso no existe o falló
    HMODULE ant = 0; for (;;) { HMODULE m = GetModuleHandleA("HitmanDlc.dlc"); if (m && m != ant) ParchearDlc(m); ant = m; Sleep(m ? 50 : 2); }
}
static void AnchoIniciar() {
    if (!g_ancho) return;
    typedef LONG (NTAPI *FReg)(ULONG, void *, void *, void **); static void *ck = 0;
    FReg reg = (FReg)GetProcAddress(GetModuleHandleA("ntdll.dll"), "LdrRegisterDllNotification");
    if (!reg || reg(0, (void *)AlCargar, 0, &ck) != 0) Log("c47-pad: sin aviso de carga de DLL, se vigila por sondeo");
    CreateThread(0, 0, VigilaDlc, 0, 0, 0);
}
// Esquina del fondo ancho: |x|=0,2761·|z|, |y|=0,1553·|z| (853,33x480 lógicos centrados); vale para menú (z=-60), Opciones (-120) y portátil
static bool EsquinaAncha(const float *v) {
    if (!g_ancho || v[2] > -45.f || v[2] < -135.f) return false;
    float az = -v[2], rx = fabsf(v[0]) / az, ry = fabsf(v[1]) / az;
    return rx > 0.2745f && rx < 0.2780f && ry > 0.1545f && ry < 0.1565f;
}
// ¿Es un viewport/recorte de la interfaz (dentro del cuadro 640x480 centrado)? Con la raíz a la izquierda las listas (perfiles, niveles) tienen viewport propio que
// se va 106,67 px con ella (320+100 -> 313; 320+40 -> 253) y se sale del cuadro: se admite el lienzo de 853. Fuera de menú/Opciones, los límites de siempre.
static bool EnCaja(int x, int y, int w, int h) { int m = g_ancho && g_izq ? 107 : 0; return x >= 320 - m && y >= 120 && x + w <= 961 + m && y + h <= 601 && w > 0 && h > 0; }
// Desplazamiento de la caja 4:3 exacta (cámara del logotipo del menú), en píxeles ya ampliados
static int DxCaja(int x, int y, int w, int h, float k) { return g_ancho && g_anchoLogo && g_izq && x == 320 && y == 120 && w == 639 && h == 479 ? -(int)(ANCHO_DX * k + 0.5f) : 0; }
// HUD en partida: el juego ya lo ancla a los bordes reales (izquierda en 10 px, derecha en W-175 y W-339) pero a 1:1. Se amplía cada esquina desde su borde.
static bool HudVertice(const float *v, float *o, int W, int H) {
    if (g_hudK <= 1.f || v[2] > -1.f || fabs(g_tx - 0.41421) > 0.002 || g_ty <= 0) return false;
    float az = -v[2], px = W / 2.f * (1 + v[0] / (az * (float)g_tx)), py = H / 2.f * (1 - v[1] / (az * (float)g_ty));
    if (py < 0 || py > H * 0.6f || px < 0 || px > W) return false;
    if (px < W * 0.3f) px *= g_hudK; else if (px > W - 400.f) px = W - (W - px) * g_hudK; else return false;
    py *= g_hudK; o[0] = (px * 2 / W - 1) * az * (float)g_tx; o[1] = (1 - py * 2 / H) * az * (float)g_ty; o[2] = v[2]; return true;
}
