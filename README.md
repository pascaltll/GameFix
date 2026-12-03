# GameFix

Parches y arreglos de juegos de Steam con un toque, para el modo juego: **plugin de Decky** (sale en la columna de plugins
del QAM, también con [QAM Rail](https://github.com/pascaltll/qam-rail)) y orden de terminal `bin/gamefix`.
Cada arreglo es una **receta** (un JSON por juego, con su appid de Steam). El motor encuentra el juego, consigue el parche
(zip local o release de GitHub), guarda una copia de todo lo que sustituye y lo deja aplicado. **Deshacer** devuelve el juego
a como estaba.

Idea tomada de las bases de datos de arreglos por juego como [Protontweaks DB](https://github.com/ribbon-studios/protontweaks-db)
y [Heroic known-fixes](https://github.com/Heroic-Games-Launcher/known-fixes): motor y recetas separados.

## Instalar el plugin

```
tools/empaquetar.sh          # → out/GameFix-<versión>.zip
tools/instalar.sh            # copia a ~/homebrew/plugins/GameFix (sudo) y reinicia Decky una vez
```

En el panel: un bloque por juego instalado con receta, su estado y la acción que toca (Aplicar, Adoptar, Deshacer).
Antes de cambiar nada se enseña qué va a pasar y se pide confirmar.

## Uso (terminal)

```
bin/gamefix lista                       # recetas y estado de cada juego
bin/gamefix aplicar <id> --prueba       # qué haría, sin tocar nada
bin/gamefix aplicar <id>
bin/gamefix deshacer <id>
bin/gamefix aplicar-pendientes
bin/gamefix --qam-status                # una línea JSON para QAM Rail
```

Estados: `no_instalado`, `sin_aplicar`, `ya_puesto` (el parche ya estaba puesto a mano: «aplicar» lo adopta sin copiar
nada), `aplicado`, `modificado` (algún archivo cambió desde que se aplicó; p. ej. Steam actualizó el juego).

## Seguridad

- Nunca se borra un original: se copia a `~/.local/share/gamefix/backups/<receta>/` antes de sustituirlo (solo la primera vez).
- Deshacer solo quita lo que puso GameFix y sigue intacto; lo que cambiaste tú se queda.
- No parchea con el juego abierto. Rutas peligrosas en un zip (`../`) se rechazan.
- Descargas solo de GitHub; la primera fija su SHA-256 y una distinta después se rechaza.
- Los zips de parches de terceros **no** van en este repo: se buscan en las carpetas de `mods_dirs`
  (`~/.config/gamefix/config.json`; por defecto `~/Nextcloud/Emulation/ISO/Mods` y `~/.local/share/gamefix/mods`).

## Recetas

`recipes/<appid>-<nombre>.json` (incluidas) o `~/.config/gamefix/recipes/` (tuyas):

```json
{
  "schema": 1, "id": "dead-space-vsync-lag-fix", "name": "Vsync-Lag-Fix (DxWrapper)",
  "game": "Dead Space (2008)", "appid": 17470, "installdir": "Dead Space", "detect": ["Dead Space.exe"],
  "source": {"type": "local", "file": "Dead Space (2008) - Vsync-Lag-Fix.zip", "sha256": "…"},
  "install": [{"from": "d3d9.dll"}, {"from": "dxwrapper.dll"}, {"from": "dxwrapper.ini"}]
}
```

- `source`: `local` (`file`, `sha256` opcional) o `github-release` (`repo`, `asset` con `*`, `tag` opcional).
- `strip`: carpeta superior del zip que se salta (admite `*`).
- `install[].from`: archivo, `*.dll` (solo ese nivel) o `Carpeta/**` (con subcarpetas); `to`: destino dentro del juego,
  con variables de `vars` (p. ej. `{main}`: la carpeta que contiene `pak0.pk3`).
- `detect`: archivos que deben existir para dar el juego por instalado.

Registro: `~/.local/state/gamefix/gamefix.log`. Estado aplicado: `~/.local/state/gamefix/applied.json`.
