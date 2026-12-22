# Hitman: Codename 47 — cómo está hecho y qué aprendimos de los mods (2026-12-22)

Notas para retomar. Análisis hecho **sin ejecutar** los binarios de los mods: `objdump` y `strings` en el contenedor distrobox `fedora` (tiene `mingw32-gcc`/`g++` i686: sirve para compilar un `.asi` de 32 bits; también `objdump` y `winedbg`; no vi Ghidra ni radare2).

## Estructura del juego (Steam, 32 bits)
- `Hitman.Exe` mide ~20 KB: es solo un lanzador. El motor está en `System.dll`, `EngineData.dll`, `Globals.dll`, `GSC.dll` (scripts del juego), `Locale.dll`, `Sound.dll` y los renderizadores `RenderD3D.dll` / `RenderOpenGL.dll` (se elige en `Hitman.ini`: `DrawDll`).
- Textos de los menús: `Setup/locale.zip` → `resources.xml` (~220 KB, XML editable; «Start game», «Please select a profile»…).
- Diseño/gráficos de pantallas: paquetes zip (`Intro.zip`, `OptionsScreen.zip`, `AllLevels/*.zip`) con `Pack.SPK`, `Pack.LGT`, `PackRepeat.*` y fuentes. **Formato de `Pack.SPK` sin investigar**; no sé en qué paquete está el menú principal.
- Las teclas se guardan en `Hitman.cfg` (XML, códigos DirectInput): W=17, A=30, S=31, D=32, Shift=42, Z=44, X=45, E=18 (acción), Espacio=57, R=19, T=20, Q=16, B=48, M=50, F1=59, F2=60, G=34, F=33, H=35, V=47. El menú se maneja con teclado (Intro en «Start game», Tab/Intro en perfiles) y ratón.

## Mod de pantalla ancha (Nexus 3, MikhailRock) — cómo funciona
- `dsound.dll` = **Ultimate ASI Loader** (ThirteenAG): carga todo `scripts/*.asi`. Se ve en el proceso con `/proc/<pid>/maps`.
- `scripts/h1w.asi` (165 KB, solo importa KERNEL32): lee `scripts/h47.ini` (`[MAIN] Width Height Letterbox`, `[MISC] Subtitles Draw_Distance`), espera a que se cargue el módulo de render (`RenderD3D` o `RenderOpenGL`) con un hilo, **busca patrones de bytes** (por ejemplo `0F 84 05 01 00 00 8B 42 19 3D 00 02 00 00 7D 0F`) y escribe en el código con `VirtualProtect`: pone NOPs y cambia constantes float (relación de aspecto 0.75 = 3/4, 1.0, el FOV…).
- Conclusión: para modernizar la interfaz no hace falta el código fuente; se puede hacer un plugin `.asi` propio con la misma técnica (buscar patrón → parchear/enganchar). Compilar en `fedora` con `i686-w64-mingw32-g++ -shared`.
- El mod pone `DrawDll RenderOpenGL.dll` en `Hitman.ini`. Con él el menú sale 4:3 centrado y pequeño (1280×720 de ventana).

## Otros mods de Nexus
- Controller Support (8): solo perfil de **Xpadder** (Windows) → no sirve; de él sacamos qué teclas usa el autor.
- HitmanUnlocker (4): otro `dsound.dll`; choca con el cargador del mod de pantalla ancha, que ya trae `Draw_Distance`. Descartado.
- Parche en español (13, 126 MB): trae `hitman.exe` de **127 MB**, `h1w.dll`, `system.dll`, etc. de otra compilación (`EngineData.dll` y `gsc.dll` cambian ~75 % de sus bytes, mismo tamaño). Es otra build completa; **no se mezcla** con la de pantalla ancha. Sin probar.

## Lo que falta
1. Pulsar «Ok» en la lista de niveles con el cursor del mando (el cursor del juego va a ciegas; el stick derecho como ratón salta por la sensibilidad: ~5190 px por unidad de stick·segundo en horizontal en un marco de 1280×720, ~3380 en vertical; los valores pequeños caen en la zona muerta). El teclado no acepta «Ok» en la lista de niveles.
2. Comprobar en partida cada botón de `c47-mando`.
3. Abrir los paquetes zip (formato `Pack.SPK`) y localizar el menú principal.
4. Plugin `.asi` propio: navegación del menú con mando, escalado a 16:9 de menús y HUD.
5. Decidir si se usa el parche en español (otra build).

## Actualización (misma noche): herramientas y primeras pruebas
- **Ghidra 12.2** instalado en `~/Games/QAM/herramientas/ghidra/` (se ejecuta dentro del distrobox `fedora`, que ahora tiene también **JDK 25**: Ghidra 12.2 exige Java 25; el 21 no vale). Lanzador: `herramientas/c47-ghidra.sh <Dll> <cadena>…` (importa y analiza en `herramientas/ghidra-proy`, salida completa en `herramientas/ghidra-salida.txt`; script `ghidra-scripts/StrXrefs.java` lista las referencias a cadenas y descompila). Copias de las DLL a analizar en `herramientas/c47-analisis/`. `System.dll` ya analizada; las cadenas `Mouse wheel`, `MouseWheelInputList` salen **sin referencias directas** (tablas indirectas): hace falta buscar por otro camino.
- `OptionsScreen.zip` (el menú principal) lleva una escena con nodos `InterfaceCamera`, `MainWin`, **`MousePointer_03`**, `StateDisplay`, sliders, etc., y depende de `AllLevels/ZWindows.zip`, que no está en esta instalación. Es decir, el menú es una escena 3D con un puntero propio: **el «cursor» del menú es un garabato de pincel animado**, no la flecha del sistema.
- `RenderOpenGL.dll` importa `SetCursorPos`, `ClipCursor`, `ShowCursor` y tiene la variable `r_show_cursor`: el renderizador gestiona el ratón.
- **Sensibilidad del stick derecho como ratón**: con la de Steam por defecto el cursor del menú cruza la pantalla en una fracción de segundo (≈5000 px por unidad de stick·segundo en 1280×720). `c47-mando` ahora lleva `raton: {sensitivity: 35}` (la clave `sensitivity` del grupo `joystick_mouse`), con lo que la velocidad es mucho menor y el movimiento es no lineal (aceleración). Aún no consigo pulsar «Start game» a ciegas porque el puntero animado no se distingue del ruido de la animación del fondo en las capturas.
- Idea para el plugin `.asi`: dibujar/controlar el puntero desde dentro (o mover el cursor del sistema con `SetCursorPos` a posiciones de los botones del menú) y mapear el mando con XInput, en lugar de depender del stick como ratón.

## Referencias encontradas en Internet (22-12-2026) y lo que sirve de ellas
Clonadas (copia superficial, solo lectura) en `~/Games/QAM/herramientas/referencias/`:
- **0danny/re47** — decompilación (parcial, abandonada) de Codename 47 con nombres de clases: `ZInputActions`/`ZActionMap` (sistema de acciones; las `Action="…"` de `Hitman.cfg`), `ZConsole`, `zsysinterface`… Cubre `System.dll` al 50 %; **`EngineData`, `RenderOpenGL` y `HitmanDlc.dlc` casi sin hacer** (0 %). La GOG y la Steam parecen la misma build. Licencia: sin recursos del juego, solo código propio.
- **AdrienTD/47tools** (`spkview`, `spk2blender`) y **AdrienTD/c47edit** (editor de escenas, C++, GPL-3): leen/escriben `Pack.SPK` (formato de escena de C47: nodos con nombre, posiciones, `PNAM` = cadenas con terminador nulo).
- **Teariok/unity-hc47** y su artículo de Medium: extracción de `Pack.SPK` a Unity; no sale texturas/UV.
- Hilo «Classic Hitman Modding Thread» (hitmanforum.com/t/8878): formatos SPK/PAL/LGT/DXT/SDL; **no dice nada** de menús, 16:9, mandos ni navegación con flechas. `EnableScriptRTC 1` en `Hitman.ini` permite scripts `.sdl` modificados.
- `Hitman.ini` ya tiene `enableconsole`: el juego trae **consola** (`ZConsole`); sin explorar qué comandos hay (cursor, resolución…).

## Dónde está de verdad la interfaz (Ghidra sobre `HitmanDlc.dlc`)
- **`HitmanDlc.dlc` (2,4 MB) es una DLL** con el código del juego: contiene las clases `ZWINDOWS`, `ZWINDOW`, `ZBUTTON`, `ZITEMBUTTON`, el grupo `_ZWINGROUP_StateConfigMainMenu`, `MouseConCam`, y la propiedad de entidad `ZGEOMREF MouseGeom; long X; long Y` (**el puntero del menú tiene coordenadas X, Y propias**), «OptionsScreen.zip», «ButtonBack/ButtonOk/ButtonMoreInfo», `ExitContextOnRButton`, `MSG_POINTERLISTSHOWCURSOR`. (`h1w.asi` parchea justo este módulo con escaneo de patrones.)
- Gran parte de esa lógica es **bytecode SDL interpretado** por una máquina virtual (se ve en la función descompilada `FUN_0fd17750`: `switch(*p & 0x3f)` con casos 1–11 sobre un flujo de bytes). La lógica de los menús no está como código x86 plano, sino en scripts de las escenas.
- Resultado práctico: para controlar el menú con precisión hay que (a) localizar el objeto «puntero» en memoria y **leer/escribir su X, Y** (da posición determinista y permite comprobar el resultado), y (b) leer de `Pack.SPK` las posiciones de los botones para saltar de uno a otro con la cruceta.
- Salida de Ghidra de esta ronda: `herramientas/ghidra-dlc.txt`.

## Pendiente (orden sugerido)
1. Encontrar en memoria el objeto puntero (X, Y) y leerlo desde `c47-pad.asi`; con eso medir la velocidad real, probar clics y saltar el cursor.
2. Posiciones de los botones del menú desde `Pack.SPK` (47tools/spkview como guía) → cruceta que salta entre opciones y flechas del teclado.
3. Pantalla completa de menús: el menú es una escena 4:3 con cámara de interfaz; hay que ver su proyección (`InterfaceCamera`) y las constantes 0.75 que ya parchea `h1w.asi`.
4. Consola del juego (`enableconsole`): listar comandos.

## Menú por teclado (probado 22-12-2026, con órdenes de archivo del plugin en Debug)
- El menú de C47 **sí se maneja con teclado**: en el menú principal **Intro** = «Start game»; en la lista de perfiles **Flecha abajo** selecciona y **Intro** acepta; en la lista de niveles igual (el elegido se resalta); luego **Intro** avanza el briefing (Mission, Target, Location, Equipment) y empieza la misión. Flecha derecha/Tab en el menú principal no muestran cambio visible.
- El juego **recentra el cursor en (640,360) y toma la diferencia** (ve `SetCursorPos(640,360)`, `ClipCursor(0,0,1280,720)`; nunca `GetCursorPos`): el ratón solo funciona relativo y con ganancia propia del juego.
- `c47-pad.asi` en modo menú: cruceta = flechas, A/Y = Intro, B/Start = Esc, RT = clic, sticks = cursor. Con `Debug=1` en `scripts/c47-pad.ini` hay sonda (`c47-pad-sonda.log`, máx. 600 líneas) y órdenes de prueba (`c47-pad-orden.txt`: `mover x y`, `clic`, `tecla sc`, `teclaex sc`).
- Sin confirmar: que el mando real (vía Steam Input) llegue al plugin con el juego en primer plano; el modo partida; si hace falta «Intro» en pantallas de pausa/opciones.

## Pantalla completa del menú: lo medido con el banco (22-12-2026)
Banco: `tools/c47_banco.py` (lanza el juego, salta intros con Esc, mide el arte del menú y da veredicto; variantes con `--ini Clave=Valor`; ~20-25 s por prueba). Sonda de trazas con `Debug=1`.
- Cada fotograma del menú hace **3 `glViewport`**: dos a pantalla completa (1280×720) y uno a la caja **(320,120,639,479)** (4:3 centrado) con **`glScissor(320,120,639,479)`** a juego. Las proyecciones son **`glFrustum` 16:9** (±2.07/±1.165 y ±1.576/±0.887: ya parcheadas por h1w.asi), así que el escenario 3D **ya está en 16:9 y lo recorta el scissor/viewport a la caja 4:3**.
- `MenuFit=1` (defecto) amplía la caja ×1,5 (960×720): amplía el **briefing y el portátil** (se ve), pero **el arte blanco del menú principal sigue midiendo 640 px** (x 320–959, y 142–579).
- `MenuFit=2` (viewport y scissor de la caja → pantalla completa) ensancha el escenario 3D (el humo gris llega hasta x=0) pero el arte blanco sigue a 640 px: **el arte no se dibuja con el viewport ni con `glDrawPixels`** (nunca se llama), **ni con `glOrtho`/`glMultMatrixf`/`glTranslatef`/`glScalef`/`glDrawElements`** durante el menú (no hay llamadas). Se dibuja con `glVertex3fv` (vértices 3D con z≈−195…−238 en la pasada de la caja).
- Por probar: transformar esos vértices (o la matriz modelview vigente al dibujar el arte), mirar `glTexCoord2fv`/`glBegin` para aislar el cuadro del arte, y ver si el arte es un quad 3D que se puede acercar a la cámara. La imagen gris cuadrada (~580×580 en x 160–740) que se ve en fotogramas de transición es una capa propia (¿puntero/rastro?).
- Las trazas pesadas (vértices, matrices) solo se enganchan con `Debug=1` (coste por llamada).

## Editar las escenas del menú con el código de c47edit (22-12-2026)
- **c47edit** (AdrienTD, GPL-3, solo Windows, release v0.1.109 de 2025) lee y guarda los zips de escena. Compilé una **herramienta de consola para Linux** con su lector (`~/Games/QAM/herramientas/spk2obj/`, `build.sh` en el contenedor fedora; necesita `classes.json` y los `Repeat.*` del juego en el directorio de trabajo): `spk2obj X.zip arbol | props <obj> | set <obj> <miembro> <n> <valor> <out.zip> | guardar out.zip | obj fuera.obj [filtro]`. Solo lee el zip original; el zip nuevo se instala a mano (respaldo en `~/Games/QAM/backups/c47-Intro.zip.orig`).
- **`Intro.zip` es la escena del menú.** Árbol: `StateSelectLevel/StateMain/StateCredits/StateNewGame/StateGfx…` (ZWINGROUP), `AllLevels/ZWindows.zip` (InterfaceCamera, MainWin, `MousePointer_03` en (100,100,11), 16×16), `MainMenu_LogoEffect_01.zip` (logo 3D, nubes), y **`StateMain\MainScreen_01` = ZWINOBJ** (el arte): `PicName "Bitmaps\Screens\Main\MainScreen_01.tga"`, `PicSize 640×480`, `PicSplits 27×29`, `Squares` (1,3 MB de teselas ya procesadas), **`OverrideSize` (2 float), `bOddAspect`**.
- **Resultado clave (banco, VEREDICTO AMPLIADO):** `MainScreen_01.OverrideSize = 960×720` + `bOddAspect = 1` **escala el arte** a 960×720 (anclado en su esquina superior izquierda, que no se mueve: queda desplazado a derecha/abajo). Pendiente: recolocar (`pos` de la ventana, p. ej. −160,−120) y ver los **textos de los botones** (Credits/Start game/Options/Quit), que se dibujan aparte y no se mueven con el arte.
- El zip guardado por la herramienta carga bien en el juego (renombra `PackRepeat.*` → `Pack.*`; `PFResMultiplier` de `StateMain` no hizo nada).
- Estas ediciones son **datos derivados del zip del usuario**: nada de ello se sube al repositorio; el parche final se generará en el equipo (receta `derive`).
- **Descartado (banco):** `InterfaceCamera.FOV` 45→30,9 no cambia nada (la capa de ventanas no pasa por esa cámara); `StateMain.PFResMultiplier` tampoco. Las ventanas (`MainScreen_01`) se dibujan en 1:1 sobre el cuadro centrado 640×480; solo `OverrideSize` del propio objeto las escala.
- **Los botones (Credits / Start game / Options / Quit game)** no son objetos de `Intro.zip`: `StateMain` solo contiene `MainScreen_01`. Su texto sale de `Setup/locale.zip` (`resources.xml`, ids `Credits`, `Options`, …) y su posición la fija **código de `HitmanDlc.dlc`** (la clase del estado, vtable `0x0feb78a8`, es solo un despachador de mensajes; el diseño no está ahí). Pendiente: localizar el dibujo de texto con coordenadas fijas (Ghidra sobre `ZWINOBJ`/fuentes `NewTimesRomanItalic18/20`, tipo 58) o descartar el enfoque y escalar todo desde el plugin.
- Scripts de Ghidra añadidos (`~/Games/QAM/herramientas/ghidra-scripts/`): `ImpCallers.java` (quién llama a una importación), `DecFn.java` (decompilar por nombre), `VtDec.java` (métodos de una vtable); `c47-ghidra.sh` acepta `SCRIPT=…`.

## Menú ampliado desde el plugin (22-12-2026) — FUNCIONA
- La capa de ventanas (arte `MainScreen_01`, textos de botones, listas, puntero) se dibuja en la pasada de **pantalla completa** con quads por `glVertex3fv` en el espacio de `InterfaceCamera`: z = −60 (arte y texto; el arte ocupa x −12,43…12,23, y ±9,32 → 4:3) y z = −11 (puntero). Con la proyección 16:9 (semialto 13,98 a z=−60), multiplicar x e y de esos vértices por **k = alto_pantalla/480 (=1,5)** deja el cuadro 4:3 a **960×720 centrado** y lo bastante nítido (ver banco: «AMPLIADO», arte x 160–1119).
- Implementado en `c47-pad.asi` (`Zoom2D=4`, defecto): `h_V3v` escala x,y mientras el menú está activo (≤200 ms desde la última vista de la caja 4:3) y la vista actual es la de pantalla completa. Probado en menú principal, perfiles y niveles (texto y botones alineados con el arte).
- Sin confirmar: puntero/clic con el cursor (se dibuja ×1,5 mientras la lógica sigue en coordenadas 640×480: debería casar, pero no se ha probado el clic), briefing, opciones, créditos, y que no afecte al HUD en partida (solo actúa con la caja 4:3 activa).

## Puntero y clic con el menú ampliado (22-12-2026)
- El puntero se lee en la sonda (quad z=−11, primer vértice, línea `PUNTERO x y`): al ×1,5 el puntero visible y el botón resaltado coinciden (hover «Start game» comprobado). El cursor se movía bien con eventos de X (`xdotool mousemove_relative`: ganancia ≈1,30 unidades lógicas por px) pero **no** con `SendInput` relativo del plugin en las pruebas del banco (el juego no recentraba el cursor); con tu mando sí se vio recentrar (`SetCursorPos(640,360)` tras mover el stick), así que depende de que la ventana tenga el foco real. Sin confirmar con el mando real y el menú ampliado.
- **El clic necesita pulsación sostenida (~0,2 s):** `xdotool click` instantáneo se ignora (el juego sondea el botón); con `mousedown`, 0,2 s, `mouseup` abre «Start game». `RT` en el plugin mantiene el botón mientras se pulsa, así que vale.
- Errata: el hook `glVertex3fv` (necesario para el zoom) estaba condicionado a Debug en dedd7b2 → sin Debug **no** ampliaba; corregido (las trazas pesadas pasan a `Traza=1`).
- Informe de agentes: `~/Games/QAM/herramientas/informes/agente-2-pantallas.md` (el cuadro 640×480 es `(W-640)/2,(H-480)/2` en enteros en HitmanDlc: `SUB EAX,0x280`/`0x1e0`; el briefing usa viewports/scissors de ScrollArea y mapa que deben escalarse igual que los vértices) y `agente-3-parpadeo.md`.

## Parpadeo al iniciar misión / abrir Opciones (23-12-2026) — sin resolver
- Sigue con `MenuFit=0` → no lo causa nuestra ampliación.
- Anillo de eventos (`Anillo=1`, orden `volcar`, `c47-pad-anillo.log`): el juego presenta ~40 fps constantes (máx. 96 ms entre swaps, 3 huecos >60 ms en 24 s); todos los `SwapBuffers` vienen de `Present` (RVA 0x4915 de RenderOpenGL); **ninguno** del manejador de `WM_PAINT` (RVA 0x4D5F) → hipótesis «WM_PAINT presenta búfer vacío» sin apoyo en esa captura.
- Brillo medio (25 puntos del búfer trasero) sin oscilaciones fotograma a fotograma en el arranque de misión; hay tramos casi negros de ~4–7 s (carga) con brillo estable 1–2.
- Ventanas de X estables al abrir/cerrar Opciones.
- `PaintSwap=1` omite los swaps de WM_PAINT (no usado: no se observaron). Informe estático: `informes/agente-7-arquitectura.md` §7.
