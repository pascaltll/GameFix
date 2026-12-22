# Juegos pendientes de revisar en la Ally (GameFix)

Fecha: **2026-12-23**. Documento de inventario; no se ha lanzado ningún juego ni modificado nada más.

## De dónde sale cada dato
- **[I]** `docs/informe-juegos-sin-mando.md` (2026-12-22): estados probados, Proton forzado por juego.
- **[E]** `ESTADO.md`: plan y juegos con receta antigua (GTA III, Dead Space, Hitman 2).
- **[R]** `recipes/*.json`: qué recetas existen (35 ficheros), por nombre y descripción.
- **[B]** `~/.local/share/Steam/steamapps/appmanifest_*.acf`: nombre y estado de instalación (StateFlags 4 = instalado; 6/70/516 = actualización o descarga pendiente). Solo se leyó la biblioteca principal; otras bibliotecas de Steam: sin dato.
- **[H]** `docs/hitman47-motor-y-mods.md` y lo que indicó el usuario sobre Codename 47.
- «Sin probar» = no hay ninguna prueba registrada en las fuentes. No se ha consultado ProtonDB ni PCGamingWiki: las mejoras de la columna «Mejora posible» son ideas, no datos verificados.

## Codename 47 (6900), trabajo grande en curso
| Parte | Estado |
|---|---|
| Arranque | Funciona con GE-Proton11-11 forzado en Steam; menú 800x600 centrado [I] |
| Recetas | `6900-widescreen` (OpenGL, 16:9, WASD), `6900-mando` (Steam Input, sin confirmar), `6900-pad` (plugin propio `c47-pad.asi`, XInput a teclado y ratón, menú con cursor) [R] |
| Plugin c47-pad | Con menú ampliado (según el usuario); el plugin se compila en `asi/c47-pad/` con mingw en el contenedor `fedora` [R][H] |
| Parpadeo | **Sin resolver**: aparece al iniciar la partida y al abrir Opciones/pausa; la prueba con MenuFit=0 no lo quitó (informado por el usuario). Se plantea un pequeño retardo antes de entrar a partida y antes de abrir el menú de pausa; sigue la ingeniería inversa |
| Arte HD | Pendiente. Menús en `locale.zip` (XML editable); gráficos en `Pack.SPK`, formato **sin investigar** [H] |
| Teclas/Opciones | Leer teclas reales y confirmar el mando en partida: sin dato de resultado final |

## Tabla de juegos
| Juego (appid) | Estado en la Ally | Tratamiento existente | Qué falta revisar | Mejora posible | Prioridad |
|---|---|---|---|---|---|
| Hitman: Contracts (247430) | sin mando (sin aplicar) | `247430-mando` (copia de Blood Money; sin aplicar) [R][I] | Leer las teclas reales («Button configuration» no se pudo leer) antes de aplicar | Mando por Steam Input; resolución como en Blood Money (idea, sin verificar) | alta |
| Return to Castle Wolfenstein (9010) | roto (el exe original no arranca) | `9010-rtcw-iortcw` y `9010-mando` aplicadas [I] | Poner a mano la opción de lanzamiento en Steam y probar el mando en partida | Motor iortcw: resoluciones modernas, 64 bits | alta |
| Fallout 2 (38410) | sin probar en partida | `38410-mando` aplicada [I] | Llegar a partida, comprobar el cursor con el stick y los atajos (no leídos de ningún archivo) | Alternativa al cursor virtual; resolución HD (idea) | media |
| Fallout (38400) | sin probar | `38400-mando` sin aplicar [I] | Igual que Fallout 2 | Igual que Fallout 2 | media |
| Hitman: Blood Money (6860) | funciona con mando parcial | `6860-mando`, `6860-res-720/900/1080p` (720p recomendada) [R][I] | Cruceta/armas, disparo, mira, B (G) e Y (E) | Ajustar la distribución; revisar tamaño del menú a 1080p | media |
| DOOM 3 (9050) | funciona con mando parcial | `9050-mando` [R][I] | Disparo, zoom, salto, agacharse, linterna, cruceta, PDA; cursor del menú con el stick derecho | Mod/ajuste de menú para mando | media |
| Max Payne 2 (12150) | funciona | widescreen, resoluciones, texturas, menú Mando [R][I] | Traducción al español (el mod de Nexus solo trae MP1) | Español | media |
| Max Payne (12140) | funciona | widescreen, JPEG Ryzen, mando moderno, español, invertir Y, menú Mando [R][I] | Que los valores del menú persistan y afecten a cámara, gyro, LB/RB, cruceta, quickload (no confirmado por el usuario) | Ninguna urgente | baja |
| Hitman 2: Silent Assassin (6850) | sin dato | `6850-hitman2-enhanced` [R][E] | Sin dato de prueba reciente; mando no mencionado | Mando por Steam Input (mismo motor que Contracts/BM, idea) | media |
| Grand Theft Auto III (12100) | funciona (jugado) | Widescreen Fix, SilentPatch, GInput [E] | Nada pendiente en las fuentes | Ninguna | baja |
| Dead Space (2008) (17470) | funciona | `17470-dead-space-vsync-lag-fix`; Proton GE-Proton11-3 [R][I] | Nada pendiente | Ninguna | baja |
| Prince of Persia (19980) | nativo con mando; partida sin probar | Ninguna [I] | Probar en partida | Ninguna probable | baja |
| Quake (2310) | funciona (nativo, plantilla Gamepad) | Ninguna [I] | Nada | Ninguna | baja |
| Resident Evil (1996) (4249100), RE 2 (4249110), RE 3 (4249120), RE 0 (339340), RE 4 (254700), RE Revelations 2 (287290) | sin dato | Ninguna | Mirar si Steam anuncia plantilla Gamepad antes de escribir receta (paso 7 del informe) [I] | Según resultado: mando, resolución, parches de la comunidad | media |
| Dino Crisis (4249130) | sin dato | Ninguna | Igual: comprobar mando nativo | Por ver | media |
| Oblivion GOTY (22330), Alice: Madness Returns (19680), Metro 2033 Redux (286690), Black Mesa (362890), Half-Life 2 + episodios (220, 380, 420, 340), Dark Souls Remastered (570940), Hogwarts Legacy (990080), Lords of the Fallen (1501750), Project Borealis (2215490), Clair Obscur (3873750) | sin dato | Ninguna | Auditar la marca de Steam Deck y el Proton usado (es el paso 7 del informe) | Mods/parches y ajustes por juego | baja |
| Devil May Cry HD (631510), Dragon Ball FighterZ (678950), Cult of the Lamb (1313140), Coromon (1218210), It Takes Two (1426210), Overcooked 2 (728880), Forgive Me Father (1590910), Winter Burrow (3008740), Tails of Iron (1283410) | sin dato | Ninguna | Comprobar marca Deck | Ninguna conocida | baja |
| Recopilaciones y retro: Contra, Mega Man x3, Metal Slug (366250), Metal Gear, MGS Master Collection (bonus), DuckTales, Aladdin/Lion King, Streets of Rage 4, TMNT x2, Battletoads, Blazing Chrome, Chrono Trigger, FF IX, DOOM + DOOM II (2280), Mother Russia Bleeds, 80's Overdrive, Machinarium, Monument Valley, LIMBO (48000) | sin dato (Metal Slug usa GE-Proton11-3, LIMBO proton-stable [I]) | Ninguna | Comprobar mando y pantalla (en gran parte jugables con mando por diseño; sin dato) | Filtros/escalado por juego | baja |
| REANIMAL (2129530), Lost in Tandem Demo (3856270), No Man's Sky (275850) | sin dato; REANIMAL aparece con descarga/actualización pendiente (StateFlags 6) [B] | Solo versión de Proton forzada [I] | Comprobar por qué se fuerza esa versión | Revisar tras actualizar | baja |
| Half-Life 2 Episodios 1 y 2, Lost Coast (380, 420, 340) | actualización pendiente (StateFlags 70) [B] | Ninguna | Dejar terminar la actualización y probar | Por ver | baja |
| TMNT: Shredder's Revenge (1361510) | actualización pendiente (StateFlags 516) [B] | Ninguna | Igual | Por ver | baja |

## Siguiente tanda sugerida (5 juegos más rentables)
1. **RTCW (9010)**: la receta ya está lista; solo falta la opción de lanzamiento a mano y probar. Resultado inmediato.
2. **Hitman: Contracts (247430)**: leer teclas y aplicar `hc-mando`; reutiliza lo hecho en Blood Money.
3. **Fallout 2 (38410)** y luego Fallout (38400): llegar a partida y validar el cursor con el stick y los atajos.
4. **Hitman 2 (6850)**: misma familia que Contracts y Blood Money; revisar si necesita mando.
5. **Auditoría de Resident Evil (RE 1, 2, 3, 0, 4)**: varios juegos de golpe; basta mirar la plantilla de Steam y probar el mando antes de escribir recetas. Alternativa: cerrar pendientes de Blood Money/DOOM 3 (disparo, cruceta, botones).

## Sin confirmar
- Estado en la Ally de todos los juegos marcados «sin dato»: no hay prueba registrada.
- Marca de Steam Deck de cada juego: no se leyó la caché de compatibilidad de Steam ni ProtonDB.
- Otras bibliotecas de Steam (Witcher 3 292030, 2270, 2523720, GTA III DE 1546970 y Dead Space aparecen con Proton forzado en [I] pero algunas no tienen appmanifest en la biblioteca principal): sin dato de instalación.
- Resultado de la prueba de Codename 47 en partida y su arte HD: solo la información del usuario, sin verificar en ficheros.
- Appid 220 aparece en la biblioteca como «appid_220»; se asumió Half-Life 2 (sin verificar).
- «Left 4 Dead 2» (550) y su Authoring Tools (563) se omiten: proyecto aparte de mods.
