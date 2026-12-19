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
"saves": {"paths": ["saves", "memcards"], "portable": false}
```

- `paths`: rutas **relativas a la carpeta del juego** (sin tu usuario ni rutas absolutas, como pide la ficha). GameFix saca la carpeta base del `.toml` del juego (`install_dir`), como hoy. Solo rutas de partidas (nada de cachés ni registros).
- `portable`: las partidas viven dentro de la carpeta del juego y el actualizador no las toca.
- Si falta `saves`, GameFix usa lo de hoy: lee el `.toml` del juego (`install_dir` y `preserve`).

## Lo que ya hace GameFix hoy
`gamefix/saves.py::forgeinator_rules` lee el `.toml` de Forgeinator y saca la carpeta y las rutas `preserve` que parecen de partidas. El contrato lo sustituye por la ficha cuando exista, sin romper lo actual.

## Por hacer (en este orden)
1. ✔ Forgeinator escribe `saves` en la ficha (3.73, en `dev`; hoy 5 de 30 juegos la declaran, el resto no tiene `preserve` ni modo portátil).
2. GameFix lee `saves` de la ficha antes que el `.toml`.
3. Los juegos de Forge salen en «Partidas» de Steam con «Copiar ahora», «Restaurar» y nube.
4. Al instalar una versión nueva en Forgeinator: copia de las partidas antes de tocar nada (la hace GameFix si está; si no, Forgeinator no toca `saves`).
