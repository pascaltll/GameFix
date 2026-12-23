// Diagnóstico de la tecla Intro (solo Debug=1): dice en qué eslabón se pierde. Solo lee memoria. Escribe en c47-pad-nav.log, una línea «INTRO …» por pulsación.
// Camino en HitmanDlc: ventana del juego (WM_KEYDOWN) -> tabla de teclas sys+0xAB7+15·VK -> ZWINDOWS 0FD450D0 (cronómetro +0x11C+4·VK)
//   -> ZWINDOWS+0x53D (ZSTATECONTROLLER) -> estado actual +0xC3 / base +0xC7 -> StateIntro 0FD21600 (al SOLTAR Intro) -> «StateLoadGame».
#pragma once
static const char *DiagEstado(void *ctl, int off, char *b, int n) {
    snprintf(b, n, "-"); if (!NavObj(ctl) || IsBadReadPtr(ctl, 0xCC)) return b;
    void *s = Rd<void *>(ctl, off); if (!s || IsBadReadPtr(s, 12)) return b;
    void *g = Rd<void *>(s, 8); if (!g || IsBadReadPtr(g, 0x38)) return b;
    const char *t = Rd<const char *>(g, 0x34); if (t && !IsBadStringPtrA(t, 64)) snprintf(b, n, "%.40s", t); return b;
}
static void DiagIntro() {   // un fotograma, hilo del juego
    static int fase = 0, tabla = 0, fot = 0; static float crono = 0; static bool foco = false; static DWORD t0 = 0; static char a3[48], a7[48];
    if (!g_debug) return;
    bool p = (GetAsyncKeyState(VK_RETURN) & 0x8000) != 0; if (!p && !fase) return;
    void *w = NavWindows(); if (!w) { fase = 0; return; }
    void *ctl = Rd<void *>(w, 0x53D);
    if (p && fase != 1) { fase = 1; tabla = fot = 0; crono = 0; foco = false; DiagEstado(ctl, 0xC3, a3, sizeof a3); DiagEstado(ctl, 0xC7, a7, sizeof a7); }
    if (fase == 1) {
        ++fot; if (Rd<BYTE>(g_sysObj, 0xAB7 + 15 * VK_RETURN)) ++tabla;
        float c = Rd<float>(w, 0x11C + 4 * VK_RETURN); if (c > crono) crono = c;
        DWORD pid = 0; GetWindowThreadProcessId(GetForegroundWindow(), &pid); if (pid == GetCurrentProcessId()) foco = true;
        if (!p) { fase = 2; t0 = GetTickCount(); } return;
    }
    if (GetTickCount() - t0 < 400) return;
    fase = 0; char b3[48], b7[48]; DiagEstado(ctl, 0xC3, b3, sizeof b3); DiagEstado(ctl, 0xC7, b7, sizeof b7);
    bool cambio = strcmp(a3, b3) || strcmp(a7, b7);
    NavLog("INTRO ancho=%d nav=%d fotogramas=%d foco=%d tabla=%d crono=%.3f control=%d estado %s/%s -> %s/%s : %s", g_ancho, g_nav, fot, foco, tabla, crono, NavObj(ctl), a3, a7, b3, b7,
        cambio ? "avanza" : !tabla ? "NO llega a la ventana del juego (foco/mensajes), no es cosa del menú" : crono <= 0 ? "llega a la tabla pero ZWINDOWS no la cuenta (Nav=1 la anula a propósito en el menú principal)" : !NavObj(ctl) ? "ZWINDOWS sin controlador de estados" : "llega al controlador y el estado no cambia");
}
