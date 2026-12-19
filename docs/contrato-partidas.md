# Contrato de partidas entre Forgeinator y GameFix

Decidido el 19-12-2026: Forgeinator y el plugin trabajan juntos, sin duplicarse.

## Reparto
| Quién | Se encarga de |
|---|---|
| **Forgeinator** | Saber **dónde** están las partidas de cada juego suyo y **conservarlas** al actualizar o cambiar de versión (modo portátil, `preserve`). Lo declara en su ficha compartida. |
| **GameFix** | Las **copias**, la **restauración** y la **nube** (rclone) de las partidas de **todos** los juegos: Steam, accesos que no son de Steam y Forge. Lee lo que Forgeinator declara; nunca lo escribe. |
| **Steam (QAM Rail)** | Una sola sección «Partidas» donde se ven las tres clases de juego. |

Los **arreglos y mods** de GameFix no se aplican a juegos de Forge por ahora (0.9.0): el ensayo con Crash de PS4 no dio buen resultado.

## La ficha
`~/.local/share/forgeinator/juegos.json` (la escribe solo Forgeinator, `v: 1`) ya lleva por juego `key`, `steam_appid`, `title`, `installed_version`, `state`…
Se añade (campo opcional, `v` sigue en 1 porque quien no lo conoce lo ignora):

```json
"saves": {"portable": false,
          "paths": ["<dir>/saves", "~/.config/Juego/saves", "<prefix>/drive_c/users/steamuser/AppData/Local/Juego/saves"],
          "prefix": "<dir>/../proton-prefix",
          "exclude": ["*.key", "cache", "logs", "Partition*.img"]}
```

- `paths`: rutas con **marcadores**, sin rutas absolutas ni tu usuario: `<dir>` = carpeta del juego (`install_dir` de su `.toml`), `<prefix>` = prefijo de Proton (el campo `prefix` dice dónde está, dentro de `<dir>` o junto a él con `<dir>/../`), `~` = tu carpeta personal. Admiten `*` y `?`. Si una ruta no existe (p. ej. Quest 64 declara la de Proton y la nativa), se salta.
- `exclude`: nombres o patrones que **nunca** se copian ni se suben a una nube (se compara cada trozo de la ruta, sin mayúsculas): claves y identidades en línea, cachés, registros, imágenes de contenido. **GameFix debe respetarlo siempre.**
- `portable`: las partidas viven dentro de la carpeta del juego y el actualizador no las toca.
- Si falta `saves`, GameFix usa lo de hoy: lee el `.toml` del juego (`install_dir` y `preserve`).

## Lo que ya hace GameFix hoy
`gamefix/saves.py::forgeinator_rules` lee el `.toml` de Forgeinator y saca la carpeta y las rutas `preserve` que parecen de partidas. El contrato lo sustituye por la ficha cuando exista, sin romper lo actual.

## Por hacer (en este orden)
1. ✔ Forgeinator escribe `saves` en la ficha (3.73 y 3.74, en `dev`): 25 de 30 juegos, con marcadores y exclusiones, a partir de su tabla de partidas conocidas (`forgeinator/docs/donde-guardan.md`).
2. ✔ GameFix lee `saves` de la ficha antes que el `.toml`, valida las rutas y aplica siempre una lista de secretos (0.10.0, en `dev`).
3. ✔ Los juegos de Forge salen en «Partidas» (grupo «De Forgeinator») con «Copiar ahora», «Restaurar» y nube (0.11.0, en `dev`; sin confirmar en pantalla).
4. ✔ Al actualizar un juego, **Forgeinator** copia sus partidas antes de tocar nada (3.75, `partidas-previas/`) y no pisa las rutas declaradas; funciona sin GameFix. Las copias y la nube de GameFix se suman a esa.
