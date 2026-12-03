# GameFix · notas para agentes

- Código: `gamefix/` (solo biblioteca estándar de Python ≥ 3.10). Recetas: `recipes/`. Pruebas: `tests/` (Steam falso en
  carpeta temporal; **nunca** probar aplicando sobre juegos reales sin permiso: usar `--prueba`).
- Plugin de Decky: `main.py` (backend, sin root) + `src/` (panel, `pnpm run build`). Instalar lo hace el usuario con
  `tools/instalar.sh` (sudo + reinicio de Decky): nunca reiniciar plugin_loader sin permiso.
- Ramas: `dev` (trabajo) y `main` (releases; etiqueta `vX.Y.Z` = release estable). Zip del plugin: `tools/empaquetar.sh` → `out/`.
- Datos del usuario fuera del programa (XDG): config, backups, estado, caché. QAM sustituye la carpeta entera al actualizar.
- No subir zips de parches de terceros al repo. No publicar sin permiso. Responder en español. Dejar registro siempre.
