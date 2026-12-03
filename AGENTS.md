# GameFix · notas para agentes

- Código: `gamefix/` (solo biblioteca estándar de Python ≥ 3.10). Recetas: `recipes/`. Pruebas: `tests/` (Steam falso en
  carpeta temporal; **nunca** probar aplicando sobre juegos reales sin permiso: usar `--prueba`).
- Ramas: `dev` (trabajo) y `main` (releases; etiqueta `vX.Y.Z` = release estable). Zips: `tools/empaquetar.sh [--dev N]`.
- Datos del usuario fuera del programa (XDG): config, backups, estado, caché. QAM sustituye la carpeta entera al actualizar.
- No subir zips de parches de terceros al repo. No publicar sin permiso. Responder en español. Dejar registro siempre.
