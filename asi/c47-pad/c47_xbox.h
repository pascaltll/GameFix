// Nombres de botones de Xbox en la pantalla de controles (Xbox=1 texto, Xbox=2 iconos; 0 = nombres de teclado). Se incluye desde c47_pad.cpp.
// System.dll (RVA 0xCE20) da el nombre de cada tecla: «Mouse 1/2/3» son literales suyos y el resto sale de GetKeyNameTextA(código << 16).
// Se cambia el nombre, no la tecla: cada botón del mando emite siempre la misma tecla (Loop, modo partida), así que el rótulo sigue siendo
// cierto aunque se reasignen las acciones. Las teclas sin botón conservan su nombre.
// Xbox=2 necesita OptionsScreen.zip con los iconos (bytes 0x81..0x96 de times.ttf, mismo orden que NOMBRES en iconos.py).
#pragma once
namespace xbox {
static int modo = 0;
static int (WINAPI *r_Nombre)(LONG, LPSTR, int) = 0;
struct Tecla { WORD cod; const char *texto, *icono; };
static const Tecla teclas[] = {   // igual que la rama «partida» de Loop
    {0x11, "LS up", "\x89\x93"}, {0x1F, "LS down", "\x89\x94"}, {0x1E, "LS left", "\x89\x95"}, {0x20, "LS right", "\x89\x96"},
    {0x12, "(A)", "\x81"}, {0x39, "(B)", "\x82"}, {0x13, "(X)", "\x83"}, {0x10, "(Y)", "\x84"}, {0x2A, "LB", "\x85"}, {0x14, "RB", "\x86"},
    {0x30, "LS click", "\x8b"}, {0x32, "RS click", "\x8c"}, {0x2C, "D-pad left", "\x91"}, {0x2D, "D-pad right", "\x92"}, {0x01, "Start", "\x8d"},
    // La cruceta arriba/abajo es la rueda, que el juego une a SelectPrev1/SelectNext1: la misma orden que H/F (SelectPrev2/SelectNext2) de fábrica en este perfil.
    {0x23, "D-pad up", "\x8f"}, {0x21, "D-pad down", "\x90"},
};
static int WINAPI h_Nombre(LONG l, LPSTR s, int n) {
    WORD c = (WORD)((l >> 16) & 0x1FF);
    if (modo) for (const Tecla &t : teclas) if (t.cod == c && n > 0) { lstrcpynA(s, modo == 2 ? t.icono : t.texto, n); return lstrlenA(s); }
    return r_Nombre(l, s, n);
}
// Desde PatchModule: solo el GetKeyNameTextA de System.dll; de paso, los tres literales del ratón (8 bytes cada uno, en .data).
static bool Engancha(const char *mod, HMODULE m, const char *fn, void **&keep, void *&nw) {
    if (!modo || strcmp(fn, "GetKeyNameTextA") || _stricmp(mod, "System.dll")) return false;
    static const struct { DWORD rva; const char *de, *texto, *icono; } lit[] = {{0x3A2E4, "Mouse 1", "RT", "\x88"}, {0x3A2EC, "Mouse 2", "LT", "\x87"}};
    for (auto &q : lit) { char *p = (char *)m + q.rva; DWORD old;
        if (IsBadReadPtr(p, 8) || memcmp(p, q.de, 8)) continue;   // ya cambiado, u otra versión de System.dll
        if (VirtualProtect(p, 8, PAGE_READWRITE, &old)) { memset(p, 0, 8); lstrcpynA(p, modo == 2 ? q.icono : q.texto, 8); DWORD o2; VirtualProtect(p, 8, old, &o2); Log("c47-pad: rótulo de «%s» cambiado", q.de); } }
    nw = (void *)h_Nombre; keep = (void **)&r_Nombre; return true;
}
static void Iniciar(const char *ini) { modo = GetPrivateProfileIntA("PAD", "Xbox", 0, ini); if (modo < 0 || modo > 2) modo = 0; }
}
