// c47-pad.asi — mando (XInput) para Hitman: Codename 47. Plugin de ThirteenAG Ultimate ASI Loader (va en scripts/).
// Traduce el mando a teclado y ratón con SendInput (ratón relativo), con velocidades propias:
//   - Modo MENÚ (al arrancar): stick izquierdo o derecho = cursor, A = clic izq., X = clic der., B = Esc, cruceta = flechas, Start = Esc.
//   - Modo PARTIDA: stick izq. = W A S D, stick der. = mirar, RT = disparo, LB = clic der., A = E (acción), B = Espacio, X = R, Y = Q,
//     LT = Mayús (correr), RB = T, L3 = B (prismáticos), R3 = M (mapa), cruceta ▲▼ = rueda, ◀▶ = Z/X (inclinarse), Start = Esc.
//   - Ver/Back cambia entre los dos modos.
// Opciones en scripts/c47-pad.ini. No registra nunca lo que se pulsa: solo una línea al arrancar y otra al cambiar de modo.
#include <windows.h>
#include <math.h>
#include <stdio.h>

struct XPad { WORD b; BYTE lt, rt; SHORT lx, ly, rx, ry; };
struct XState { DWORD pk; XPad g; };
typedef DWORD (WINAPI *GetStateFn)(DWORD, XState *);

static GetStateFn g_get = 0;
static char g_dir[MAX_PATH];
static float g_look = 14.f, g_cursor = 9.f, g_dead = 0.22f;
static bool g_menu = true;

static void Log(const char *fmt, const char *s = "") {
    char p[MAX_PATH]; snprintf(p, sizeof p, "%sc47-pad.log", g_dir);
    FILE *f = fopen(p, "a"); if (!f) return;
    fprintf(f, fmt, s); fputc('\n', f); fclose(f);
}

static void Key(WORD sc, bool down, bool ext = false) {
    INPUT in = {}; in.type = INPUT_KEYBOARD; in.ki.wScan = sc;
    in.ki.dwFlags = KEYEVENTF_SCANCODE | (down ? 0 : KEYEVENTF_KEYUP) | (ext ? KEYEVENTF_EXTENDEDKEY : 0);
    SendInput(1, &in, sizeof in);
}
static void Mouse(DWORD flags, LONG dx = 0, LONG dy = 0, DWORD data = 0) {
    INPUT in = {}; in.type = INPUT_MOUSE; in.mi.dx = dx; in.mi.dy = dy; in.mi.dwFlags = flags; in.mi.mouseData = data;
    SendInput(1, &in, sizeof in);
}

// Una tecla/botón que sigue a un estado: solo envía en los cambios.
struct Hold { bool on = false; };
static void FollowKey(Hold &h, bool want, WORD sc, bool ext = false) { if (want != h.on) { h.on = want; Key(sc, want, ext); } }
static void FollowBtn(Hold &h, bool want, DWORD down, DWORD up) { if (want != h.on) { h.on = want; Mouse(want ? down : up); } }

static float Axis(SHORT v) { float f = v / 32767.f; return f < -1 ? -1 : f; }
// zona muerta radial + curva cuadrática (precisión fina cerca del centro)
static void Stick(SHORT sx, SHORT sy, float &ox, float &oy) {
    float x = Axis(sx), y = Axis(sy), m = sqrtf(x * x + y * y);
    if (m < g_dead) { ox = oy = 0; return; }
    float k = (m - g_dead) / (1.f - g_dead); if (k > 1) k = 1;
    k = k * k / m; ox = x * k; oy = y * k;
}

static DWORD WINAPI Loop(LPVOID) {
    HMODULE x = 0; const char *names[] = {"xinput1_4.dll", "xinput1_3.dll", "xinput9_1_0.dll"};
    for (int tries = 0; tries < 200 && !x; ++tries) {
        for (auto n : names) if ((x = LoadLibraryA(n))) { Log("c47-pad: cargado %s", n); break; }
        if (!x) Sleep(500);
    }
    if (!x) { Log("c47-pad: no hay XInput"); return 0; }
    g_get = (GetStateFn)GetProcAddress(x, "XInputGetState");
    if (!g_get) return 0;
    Hold wK, aK, sK, dK, eK, spK, rK, qK, shK, tK, bK, mK, zK, xK, escK, entK, upK, dnK, ltK, rtK, lbL, aL, xL;
    WORD prev = 0; bool connected = false; DWORD lastWheelAt = 0;
    for (;;) {
        XState st = {};
        if (g_get(0, &st) != 0) { if (connected) { connected = false; } Sleep(250); continue; }
        if (!connected) { connected = true; Log("c47-pad: mando detectado"); }
        const XPad &p = st.g; auto B = [&](WORD m) { return (p.b & m) != 0; };
        if (B(0x20) && !(prev & 0x20)) {  // Back/Ver: cambia de modo
            g_menu = !g_menu;
            if (g_menu) { FollowKey(wK, false, 0x11); FollowKey(aK, false, 0x1E); FollowKey(sK, false, 0x1F); FollowKey(dK, false, 0x20); }
            Log("c47-pad: modo %s", g_menu ? "menu" : "partida");
        }
        float lx, ly, rx, ry; Stick(p.lx, p.ly, lx, ly); Stick(p.rx, p.ry, rx, ry);
        if (g_menu) {
            // cursor: cualquiera de los dos sticks
            float cx = lx + rx, cy = ly + ry;
            LONG dx = (LONG)lroundf(cx * g_cursor), dy = (LONG)lroundf(-cy * g_cursor);
            if (dx || dy) Mouse(MOUSEEVENTF_MOVE, dx, dy);
            FollowBtn(aL, B(0x1000) || p.rt > 128, MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP);
            FollowBtn(xL, B(0x4000), MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP);
            FollowKey(escK, B(0x2000) || B(0x10), 0x01);
            FollowKey(upK, B(0x1), 0x48, true); FollowKey(dnK, B(0x2), 0x50, true);
            FollowKey(zK, B(0x4), 0x4B, true); FollowKey(xK, B(0x8), 0x4D, true);
            FollowKey(entK, B(0x8000), 0x1C);
        } else {
            FollowKey(wK, ly > 0.25f, 0x11); FollowKey(sK, ly < -0.25f, 0x1F);
            FollowKey(aK, lx < -0.25f, 0x1E); FollowKey(dK, lx > 0.25f, 0x20);
            LONG dx = (LONG)lroundf(rx * g_look), dy = (LONG)lroundf(-ry * g_look);
            if (dx || dy) Mouse(MOUSEEVENTF_MOVE, dx, dy);
            FollowBtn(rtK, p.rt > 100, MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP);
            FollowBtn(lbL, B(0x100), MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP);
            FollowKey(eK, B(0x1000), 0x12); FollowKey(spK, B(0x2000), 0x39);
            FollowKey(rK, B(0x4000), 0x13); FollowKey(qK, B(0x8000), 0x10);
            FollowKey(shK, p.lt > 100, 0x2A); FollowKey(tK, B(0x200), 0x14);
            FollowKey(bK, B(0x40), 0x30); FollowKey(mK, B(0x80), 0x32);
            FollowKey(zK, B(0x4), 0x2C); FollowKey(xK, B(0x8), 0x2D);
            FollowKey(escK, B(0x10), 0x01);
            DWORD now = GetTickCount();
            if ((B(0x1) && !(prev & 0x1)) || (B(0x2) && !(prev & 0x2))) { if (now - lastWheelAt > 120) { Mouse(MOUSEEVENTF_WHEEL, 0, 0, B(0x1) ? WHEEL_DELTA : (DWORD)-WHEEL_DELTA); lastWheelAt = now; } }
            FollowKey(upK, false, 0x48, true); FollowKey(dnK, false, 0x50, true); FollowKey(entK, false, 0x1C);
        }
        prev = p.b; Sleep(8);
    }
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD why, LPVOID) {
    if (why == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(h);
        char p[MAX_PATH]; GetModuleFileNameA(h, p, MAX_PATH);
        char *s = strrchr(p, '\\'); if (s) s[1] = 0; snprintf(g_dir, sizeof g_dir, "%s", p);
        char ini[MAX_PATH]; snprintf(ini, sizeof ini, "%sc47-pad.ini", g_dir);
        if (GetPrivateProfileIntA("PAD", "Enabled", 1, ini) == 0) return TRUE;
        g_look = GetPrivateProfileIntA("PAD", "LookSpeed", 14, ini);
        g_cursor = GetPrivateProfileIntA("PAD", "CursorSpeed", 9, ini);
        g_dead = GetPrivateProfileIntA("PAD", "DeadzonePercent", 22, ini) / 100.f;
        CreateThread(0, 0, Loop, 0, 0, 0);
    }
    return TRUE;
}
