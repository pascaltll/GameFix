---
name: nexus-descarga
description: Descargar mods de Nexus Mods (cuenta gratuita) desde la Ally con el Chromium de Playwright y la sesión guardada; úsalo para buscar mods, listar archivos y bajarlos a ~/.local/share/gamefix/mods
---

# Descarga de mods de Nexus

Herramienta: `gamefix/tools/nexus_descarga.py` (se reejecuta sola dentro del venv del servicio local y bajo `xvfb-run`, así no toca la pantalla).

```
python3 tools/nexus_descarga.py buscar  <juego> "<texto>"        # nombre, id y URL
python3 tools/nexus_descarga.py archivos <juego> <mod>           # file_id y descripción
python3 tools/nexus_descarga.py bajar   <juego> <mod> <file_id>  # → ~/.local/share/gamefix/mods
```
`<juego>` es el nombre corto de la URL (`maxpayne`, `maxpayne2thefallofmaxpayne`, `hitmancodename47`…). Añade `--visible` si Nexus pide login o captcha: abre una ventana real, el usuario lo resuelve y la descarga se captura sola (la sesión queda en `~/.cache/catalog-service/nexus-profile-prueba-propio`, modo 700).

## Cómo funciona
- Perfil propio de Chromium (Chrome for Testing de Playwright) con la sesión guardada; al abrir importa las cookies de `nexusmods.com` del navegador de Steam (`~/.local/share/Steam/config/htmlcache/Default/Cookies`, formato v10: AES-128-CBC, PBKDF2 «peanuts»/«saltysalt»). **Nunca imprimir valores de cookies.**
- Cuenta gratuita: botón «Slow download» + `expect_download()`. El enlace `nxm://` no sirve.
- Si no hay sesión y no se usa `--visible`, termina con «NEXUS PIDE LOGIN O CAPTCHA».
- `curl` normal recibe 403 de Cloudflare; el navegador de Steam (iframe) no sirve porque Nexus manda `X-Frame-Options: SAMEORIGIN`.

## Reglas
- Descargar solo lo que el usuario pide; no redistribuir mods en repos (no subir `~/.local/share/gamefix/mods`).
- Tras bajar, anotar nombre, tamaño y sha256 (la herramienta los imprime) antes de integrarlo en una receta.
- Probado el 2026-12-23: mod 10 de Max Payne 2 (español, 212 MB) bajado sin intervención.

## Archivos grandes (>500 MB)
Nexus muestra un diálogo «Resumable download / Standard download» tras «Slow download»: la herramienta pulsa «Standard download» sola. Si falla, mira `~/qam-capturas/nexus-timeout.png` (se guarda al agotar el tiempo).

## Ventana visible en Modo Juego
Con `--visible` la ventana de Chromium se abre en `DISPLAY=:0`, pero gamescope solo muestra Steam o el juego. Para verla: cerrar el juego que esté delante (si lo lancé yo), buscar la ventana (`DISPLAY=:0 xdotool search --onlyvisible --class chrom`) y marcarla con
`DISPLAY=:0 xprop -id <id> -f STEAM_GAME 32c -set STEAM_GAME 769`; gamescope la pone delante (probado el 2026-12-23 con el mod 233 de GTA III). Lanzar así: `DISPLAY=:0 nohup python3 tools/nexus_descarga.py bajar <juego> <mod> <file_id> --visible &`.
- Si el archivo viene en `.rar`, GameFix no lo lee: reempaquetar a `.zip` (solo lo necesario) en `~/.local/share/gamefix/mods` y apuntar el sha256 del zip en la receta.
