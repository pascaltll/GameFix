# GameFix · estado y plan (2026-12-04, versión 0.11.2; actualizado 2026-12-20)

Para retomar el proyecto en otra sesión. El detalle de cada versión está en `CHANGELOG.md`. **Juegos sin mando (Steam Input propio, 2026-12-22): ver `docs/informe-juegos-sin-mando.md`.**

## Hecho y probado en la ROG Ally

| Parte | Estado |
|---|---|
| Motor de recetas (archivos, `.ini`, opciones de lanzamiento, dependencias, conflictos, deshacer) | ✔ |
| Página completa `/gamefix` (Parches · Mods · Partidas) y franja en la página de cada juego | ✔ |
| GTA III: Widescreen Fix + SilentPatch + GInput (stick derecho con controles «Classic») | ✔ jugado |
| Dead Space: arreglo de VSync/retraso | ✔ adoptado |
| Partidas: copias por juego (Ludusavi, Forgeinator, carpeta elegida), restaurar, copia al cerrar el juego | ✔ (GTA III, 02:28) |
| Partidas solo en juegos sin Steam Cloud + juegos que no son de Steam | ✔ (10 + 40) |
| Nubes por rclone: espejo Nextcloud, Google Drive, OneDrive | ✔ conectadas y subiendo |
| Pestaña Mods: Nexus (GraphQL), GameBanana (API), ModDB (1.ª página) juntos, filtros | ✔ empaquetado (0.8.0); falta que el usuario lo vea instalado |
| Base de datos aparte `../gamefix-db` (fichas por juego) | ✔ local, **sin publicar** |

## Decidido el 19-12-2026
- **Forge fuera de los arreglos y mods por ahora** (hecho en 0.9.0). Solo Steam y accesos que no son de Steam.
- **LibertyCity** como fuente de mods de GTA (hecho en 0.9.0, solo buscar y enlazar).
- **Partidas: Forgeinator y el plugin trabajan juntos.** Contrato en `docs/contrato-partidas.md`: pasos 1 (ficha, Forgeinator 3.73/3.74) 2 (GameFix la lee, 0.10.0) y 3 (grupo «De Forgeinator» en Partidas, 0.11.0) hechos; y 4 (Forgeinator copia antes de actualizar, 3.75) hechos: el contrato está completo en `dev`. Falta verlo en la Ally y una actualización real.

## Falta (en orden de prioridad propuesto)

1. **Ver la 0.8.0 instalada** (pestaña Mods con GTA III) y ajustar lo que pida el usuario.
2. **Descarga de Nexus permitida**: botón «Mod Manager Download» (`nxm://`) + clave de API gratuita del usuario → GameFix descarga e instala. No hacer scraping de descargas (normas de Nexus; ModDB prohíbe descargas automáticas en robots.txt).
3. **De mod a receta**: desde un mod probado, crear la receta (archivos a copiar, `.ini`, lanzamiento) con un asistente, sin escribir JSON. Hoy las recetas se escriben a mano en `recipes/`.
4. **Publicar gamefix-db** (pedir permiso) y que el plugin descargue `juegos.json` actualizado de GitHub (con la copia del plugin como respaldo). Mover las recetas allí.
5. Más fichas y recetas: juegos instalados que fallan en Proton (revisar la biblioteca).
6. Avisos de versión nueva de un parche aplicado (GitHub/URL).
7. Detectar la versión exacta del ejecutable (hash) para avisar de incompatibilidades.
8. Menores: icono distinto para «Sin probar» (hoy sale ✔); muchos accesos no-Steam salen como «toca para ver» (elegir carpeta).
9. Drive: crear `client_id` propio antes de que rclone retire el compartido (campo listo en Nubes).

## Cómo trabajar

- Rama `dev`; el usuario instala con `tools/instalar.sh` y pide «revisa y toma captura».
- Capturas y órdenes al QAM/Steam: `../qam-rail/scripts/qamctl.py` (`js '<expr>'`, `captura`).
- Backend desde la consola: `DeckyBackend.call("loader/call_plugin_method","GameFix","<método>", args…)`.
- Registro: `~/.local/state/gamefix/gamefix.log`.
