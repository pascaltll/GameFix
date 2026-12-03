# Changelog

## 0.1.2
- Adoptar un parche ya puesto a mano: el diálogo lo dice claro («El parche ya está puesto… no se copia nada; GameFix lo registra para poder deshacerlo») en vez de «3 ya estaban iguales», y el botón dice «Adoptar».

## 0.1.1
- Panel: el estado va en su propia línea (pastilla de color) y la descripción a todo lo ancho; antes el estado a la derecha apretaba la descripción en una columna estrecha.

## 0.1.0 (en desarrollo)
- Motor: recetas JSON por appid, búsqueda del juego por los manifiestos de Steam (sin recorrer el disco), fuentes zip local
  y release de GitHub (caché y SHA-256 fijado), plan de archivos con `*`/`**` y variables, copia de originales, deshacer,
  estados (no instalado, sin aplicar, ya puesto, aplicado, modificado), no parchea con el juego abierto.
- Recetas: Dead Space (2008) Vsync-Lag-Fix (DxWrapper) y Return to Castle Wolfenstein con iortcw (build Windows vía Proton),
  pasadas de los scripts `install_mod.sh` y `patch_rtcw.sh`.
- Plugin de Decky (sin root: corre como el usuario): panel con un bloque por juego, estado y Aplicar / Adoptar / Deshacer
  con confirmación previa que enseña qué archivos se copian, guardan o quitan. `tools/empaquetar.sh` y `tools/instalar.sh`.
- Terminal (`bin/gamefix`) y `--qam-status`.
