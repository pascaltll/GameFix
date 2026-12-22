# Informe: juegos sin compatibilidad total con Steam Deck (2026-12-22)

Para retomar el proyecto. Contexto: juegos de la biblioteca de la ROG Ally (Bazzite, Modo Juego) que no tienen la marca «Verificado» de Steam Deck, porque no manejan bien el mando. GameFix los arregla con recetas (`recipes/*.json`). Todo está en la rama `dev` de pascaltll/GameFix; nada de esto está publicado como versión.

Pruebas hechas con un **mando virtual** (Xbox 360 por `/dev/uinput`, script `padd.py` del scratchpad de la sesión, usa `mandoweb/pad.py`) y teclas enviadas solo al juego probado. «Sin confirmar» = no lo vi funcionar en este equipo.

## Mecanismo nuevo: Steam Input propio (clave `steaminput`)
- Módulos `gamefix/steaminput.py` y `gamefix/vdf.py`; pruebas en `tests/test_steaminput.py` (157 pruebas pasan).
- Parte de la plantilla «Teclado (WASD) y ratón» de Steam, cambia los botones y escribe `controller_xboxone.vdf` y `controller_xbox360.vdf` en `~/.local/share/Steam/steamapps/common/Steam Controller Configs/<usuario>/config/<appid>/`, con `"autosave" "1"` en `configset_controller_<tipo>.vdf`.
- Guarda lo anterior en `<copias>/steaminput/`; deshacer lo devuelve y, si cambiaste el archivo, lo respeta.
- **Steam la recoge al abrir el juego, sin reiniciar Steam** (comprobado).
- Si la copia en la nube difiere de la local, Steam muestra «Controller Conflict»: hay que elegir «Local Layout» y Continuar (sobrescribe la copia en la nube de ese juego). Pasó una vez (Blood Money). **Antes de enviar teclas tras lanzar un juego, haz captura:** ese diálogo se come las teclas.
- Teclas válidas de Steam: `UP_ARROW`, `LEFT_SHIFT`, `ENTER`, `TAB`, `ESCAPE`, `F6`…; ratón `RATON_IZQ/DER`, rueda `RUEDA_ARRIBA/ABAJO`.

## Estado por juego

| Juego (appid) | Qué se descubrió | Qué se hizo | Estado |
|---|---|---|---|
| **Max Payne** (12140) | Sin mando; JPEG falla en Ryzen; menú sin opciones de mando | Widescreen, resoluciones, parche binario Ryzen, esquema de mando moderno (Xidi), español (7z), invertir Y, tarjeta de controles, **menú «Mando» dentro del juego** con dibujo del mando generado al aplicar (`generate`) | ✔ probado en juego. Sin confirmar por ti: que los valores del menú persistan y afecten a la cámara, gyro, orden LB/RB, cruceta, quickload |
| **Max Payne 2** (12150) | Menú de controles con otra versión de RAS | Widescreen, resoluciones, texturas, menú «Mando» (parche derivado en el equipo; el repo no lleva texto del juego) + fondo generado | ✔ probado con capturas. **Falta**: traducción al español (el mod 24 de Nexus solo trae MP1) |
| **Hitman: Blood Money** (6860) | Sin soporte de mando; con 1080p el menú sale diminuto | Resoluciones (720p aplicada y recomendada), `bm-mando` (Steam Input) + tarjeta | ✔ mando probado: sticks mueven y giran, menú Escape. **Sin confirmar**: cruceta/armas, disparo, mira, qué hacen B (G) e Y (E) |
| **DOOM 3** (9050) | Teclas leídas de `DoomConfig.cfg`; menú principal exige ratón | `doom3-mando` + tarjeta | ✔ mover, mirar, Start abre menú. **Sin confirmar**: disparo, zoom, salto, agacharse, linterna, cruceta, PDA; el cursor del menú con el stick derecho (se probó con consola `Ctrl+Alt+1`) |
| **Return to Castle Wolfenstein** (9010) | El `WolfSP.exe` original **no arranca** («could not load OpenGL subsystem») | `rtcw-iortcw` (motor iortcw por Proton) aplicado; `rtcw-mando` aplicada | **Pendiente**: poner a mano en Steam › Propiedades la opción de lanzamiento `bash -c 'exec "${@/WolfSP.exe/ioWolfSP.x64.exe}"' -- %command%`; luego probar el mando |
| **Hitman: Contracts** (247430) | Opciones › Control setup solo tiene velocidad e invertir; «Button configuration» no se pudo leer | `hc-mando` copiada de Blood Money (mismo motor) | **Sin aplicar, teclas sin confirmar.** Leer las teclas reales en el juego antes de aplicar |
| **Hitman: Codename 47** (6900) | Ya tiene forzado **GE-Proton11-11** en Steam (lo puso el usuario). Mi primer intento salió negro (ese arranque no lo recuerdo con certeza que usara esa versión); el usuario lo abrió después y el **menú principal se ve bien** (800×600 centrado). Mi prueba manual con otras versiones no vale (error X fuera de Steam) | Nada | **Funciona con GE-Proton11-11.** Falta: leer sus teclas/Opciones y hacer `c47-mando`; probar el mando |
| **Fallout** (38400) / **Fallout 2** (38410) | Juegos de ratón; lanzador de Bethesda solo con clic | `fo1-mando`, `fo2-mando` (stick derecho = ratón, RT/A clic izq., LT/B clic der., flechas, atajos I C P B A W S Tab Intro F6) | `fo2-mando` aplicada, **sin comprobar en partida**: no logré pulsar «Jugar» con el cursor virtual. `fo1-mando` sin aplicar. Atajos **no leídos de ningún archivo** |
| **Quake** (2310) | Versión relanzada (2021) | Nada | Soporte nativo: Steam muestra «Recommended Template Layout: Gamepad». No necesita receta |
| **Prince of Persia** (2008, 19980) | Primer arranque instala DirectX (se aceptó con el teclado) | Nada | Soporte nativo: con el mando virtual Start pasa de «Press any key» y el stick mueve el menú. En partida sin probar |
| GTA III, Dead Space, Hitman 2 | — | Recetas ya existentes (GInput, widescreen, VSync, Enhanced) | Sin cambios hoy |

## Cosas que quedaron tocadas en la máquina
- Blood Money: perfil «PRUEBA» creado en el juego; «Don't ask again» elegido en su selector de Steam; copia en la nube de su distribución sobrescrita (Local Layout).
- Codename 47 y Fallout 2: selector de Steam en «Preguntar cada vez» (sin cambiar).
- Layouts de Steam Input aplicados: Blood Money, DOOM 3, RTCW, Fallout 2. Deshacer: `python3 -m gamefix.cli deshacer <id>`.
- Registro cronológico: `~/Games/QAM/backups/registro-instalaciones.txt`. Copias previas de los configset: `~/Games/QAM/backups/steaminput-configset-20261222/`.

## Siguientes pasos sugeridos (por prioridad)
1. RTCW: opción de lanzamiento en Steam y prueba en partida.
2. Fallout 2: llegar a partida (ratón/teclado físico o táctil), comprobar el cursor con el stick y los atajos.
3. Contracts: leer sus teclas en el juego y corregir `hc-mando` antes de aplicarla.
4. Blood Money/DOOM 3: probar a la vista disparo, cruceta y botones sin confirmar.
5. Codename 47: ya arranca con GE-Proton11-11; hacer su receta de mando.
6. Max Payne 2: español.
7. Auditar otros juegos sin la marca de Deck (RE 2/3/4, etc.): mirar primero si Steam anuncia plantilla «Gamepad» (nativo) antes de escribir una receta.

## Método que funcionó
Lanzar con `systemd-run --user --collect --quiet --on-active=1 steam steam://rungameid/<id>`, un juego a la vez; captura del gamescope y reducirla antes de leerla; teclas con `xdotool` solo al juego; mando virtual por FIFO (`press a 0.3`, `hold ly -0.9 2.5`). Cerrar con el PID del `reaper` del juego, no a ciegas (el lanzador de Prince of Persia sobrevivió a un cierre).

## Versiones de Proton forzadas por juego (config.vdf, 2026-12-22)
Por defecto `proton_11`. Con otra: Codename 47 (6900) GE-Proton11-11; REANIMAL (2129530), Lost in Tandem Demo (3856270) y Witcher 3 (292030) GE-Proton11-11; Dead Space 2008 (17470) y Metal Slug (366250) GE-Proton11-3; GTA III DE (1546970) GE-Proton11-5; 2270 GE-Proton10-34; No Man's Sky (275850) y LIMBO (48000) proton-stable; 2523720 Proton Experimental. Steam solo lee el cambio al arrancar: se cambia en Propiedades › Compatibilidad.

## Pendientes de otros proyectos (anotados 2026-12-22)
- QAM Rail: las aplicaciones AppImage (Gears) no abren en la capa X.
- QAM Rail: analizar la conexión de la navegación con mando; hay zonas nuevas a las que no se llega con las flechas.
