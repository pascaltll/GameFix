# Changelog

## Sin publicar (dev)
- Max Payne (1), todo para mando (en este orden): `mp1-mando-moderno` corregida (B = analgésicos, clic de RS = zoom, B cancela y View confirma la carga rápida), `mp1-mando-asi` nueva (plugin propio `asi/mp1-mando/`: la cámara sigue al mando que se use, no solo al primero, y su velocidad se puede cambiar), `mp1-textos-mando` nueva (27 avisos en español con botones; al morir, «Pulsa Y…») y `mp1-menu-mando` rehecha: sus dos ajustes ya actúan sobre la cámara. `mp1-invertir-y` usa «Invert Mouse», el que el Widescreen Fix aplica al stick. Aplicar, actualizar, reaplicar y deshacer probados sobre copias y el plugin en un Wine aparte; sin confirmar en el juego.
- Max Payne 2, todo para mando (conjunto sin choques, en este orden): `mp2-mando-moderno` (reparto actual), `mp2-mando-asi` (al morir, A carga; plugin propio `asi/mp2-mando/`), `mp2-textos-mando` (avisos y rótulos con botones), `mp2-menu-169` (menú a pantalla completa) y `mp2-menu-mando` rehecha: los ajustes son ahora los que de verdad mueven la cámara, las páginas de teclas pasan a listas de botones y «How to Play» enseña el mando. Módulos nuevos `ras.py` y `menu169.py`; herramienta `tools/textos_mp2.py`. Aplicar, reaplicar y deshacer probados sobre una copia; sin confirmar en el juego.
- Motor: un parche `derive` puesto por una versión anterior de la receta (`marcas_previas`) se actualiza al volver a aplicarla y se puede deshacer. Corregido: reaplicar una receta de `.ini` sin cambios perdía la vuelta atrás. El estado de los archivos parcheados mira los bytes propios, así que dos recetas sobre el mismo archivo ya no salen como «modificado».
- Nueva clave `steaminput` en las recetas (módulos `steaminput.py` y `vdf.py`): distribución de Steam Input propia para juegos sin mando. Parte de la plantilla «Teclado (WASD) y ratón» de Steam para Xbox One y Xbox 360, cambia los botones y la escribe en `Steam Controller Configs/<usuario>/config/<appid>/` con «autosave» en el configset de cada tipo; guarda lo anterior y deshacer lo devuelve (si cambiaste el archivo, lo respeta). Steam la recoge al abrir el juego, sin reiniciar; si hay una copia distinta en la nube pide elegir (`Local Layout`). Recetas: Hitman: Blood Money (`bm-mando`, comprobada), RTCW (`rtcw-mando`) y DOOM 3 (`doom3-mando`, teclas leídas de sus archivos de configuración; sin comprobar en partida), con tarjetas de controles. Probado con mando virtual.
- Hitman: Blood Money: recetas `bm-res-1080p/900p/720p` (clave Resolution de `HitmanBloodMoney.ini`, excluyentes). Comprobado en la Ally a 720p y 1080p; a 1080p el menú es pequeño (interfaz de 1024×768), se recomienda 720p. El juego no trae mando propio: con la plantilla de teclado de Steam Input responde (comprobado con un mando virtual: sticks mueven y miran); falta una distribución propia.
- Motor: los parches binarios admiten `derive`: el texto nuevo se calcula en el equipo con los bytes del archivo del juego (el repositorio no lleva texto del juego), con comprobación por huella y marca de «ya puesto»; deshacer lo recalcula desde la copia de seguridad. Max Payne 2: receta `mp2-menu-mando` (apartado «Mando» en Opciones › Controles con velocidad del stick, invertir eje Y y dibujo del mando, fondo `MP2_Mando.ras` generado en el equipo a partir del DDS del juego con un decodificador DXT1 propio). Herramienta `tools/dibujo_mando.py` para dibujar la capa de cada juego. Comprobado en pantalla en la Ally; sin confirmar con el mando físico.
- Motor: nueva clave `generate` en las recetas (módulo `generadores.py`): archivos que GameFix fabrica en el equipo al aplicar, porque llevan arte del juego y no se publican. Se tratan como los copiados (copia de seguridad, propiedad, deshacer). Max Payne (1): `mp1-menu-mando` genera `MP1_Mando.ras`, un fondo para el apartado «Mando» con el dibujo del mando y lo que hace cada botón (la capa del dibujo es propia, `gamefix/datos/`; el fondo se lee de tu `x_english.ras` y se comprueba su huella). Probado en la Ally con capturas; aplicar, deshacer y reaplicar dejan `x_data.ras` idéntico. Generador de la capa: `tools/dibujo_mando_mp1.py`.
- Motor: los parches binarios admiten comprobación por huella (`expect_sha256` + `length`), sin guardar bytes del original en la receta; al deshacer, los bytes se leen de la copia de seguridad. Max Payne (1): receta `mp1-menu-mando`, que añade al menú Opciones › Controles del propio juego un apartado «Mando» (deslizador de velocidad del stick e interruptor de invertir eje Y), cambiando 1167 bytes de `x_data.ras` por un menú de igual longitud. Probado en la Ally: el menú sale y el interruptor marca/desmarca; deshacer devuelve el archivo idéntico (mismo SHA-256). La primera versión usaba macros dentro del bloque y el juego no arrancaba; se corrigió con textos literales. Sin confirmar: que el valor se guarde al salir y el efecto con el mando.
- Max Payne (1): receta `mp1-invertir-y` («Invert Joystick» del settings.ini). Probado aplicar y deshacer en la Ally; sin confirmar el efecto con el mando ni si invierte solo el eje vertical.
- Motor: soporte de paquetes `.7z` (con 7z, 7zz, 7za o bsdtar del sistema; abre solo los archivos de `source.only` y rechaza enlaces o rutas fuera de la carpeta), renombrado al copiar (`as`) y mensaje de ayuda de descarga en fuentes locales (`source.help`). Max Payne (1): recetas `mp1-espanol` (textos y voces) y `mp1-espanol-textos`, excluyentes, con la localización oficial de Nexus (descarga a mano, necesita cuenta). Probado en la Ally: aplicar, conflicto, deshacer y reaplicar; el menú sale en español. Sin confirmar: voces y textos jugando. Los `.7z` no se abren para calcular «ya puesto».
- Max Payne (1), mando: reparto al estilo Max Payne 3 (cruceta = tipo de arma, bumpers = arma anterior/siguiente, View = guardado rápido), cámara más rápida (Joystick Sensitivity 5000 → 8500, ajuste en el settings.ini del juego) y ficha de controles nueva. Sin confirmar con el mando: todo el reparto.
- Max Payne (1): receta `mp1-mando-moderno`. El juego solo tiene asignados teclado y ratón (ningún botón de mando en su settings.ini), así que el esquema del pack no llegaba a nada en partida; ahora el mando manda teclado y ratón (RT dispara, LT tiempo bala, A salta…). El stick derecho como ratón (MouseAxis) hacía girar la cámara sin fin en la Ally: va como eje de mando, con zona muerta. Sin confirmar con el mando: apuntado, disparo y páginas de cómic.
- Motor: parches binarios (`patch`: archivo, desplazamiento, bytes esperados y nuevos). Solo escribe si en ese sitio están justo los bytes esperados; guarda el original entero y al deshacer devuelve solo esos bytes (no pisa el archivo si Steam lo actualizó). Se ven en la CLI y en el panel. Receta `mp1-jpeg-ryzen` (Max Payne 1: arregla «Corrupt JPEG data» en Ryzen, 3 bytes de rlmfc.dll). Probado en seco sobre el juego real y con 9 pruebas nuevas; sin probar el ciclo real aplicar/deshacer en el juego (estaba abierto).
- Max Payne (1): receta `mp1-widescreenfix` (pantalla ancha + mando Xidi + audio OpenAL, del mismo pack de ThirteenAG), recetas de resolución (1080p, 900p, 720p) y ficha de controles. Probado en la Ally: arranca con los módulos cargados y, con 1080p aplicado, entra directo al menú a 1920×1080. El juego no admite «-nodialog»: sin la resolución en su settings.ini enseña su diálogo de arranque (640×480). Sin confirmar: mando y partida.
- Motor: las entradas `ini` admiten rutas «@wine/…», dentro del prefijo de Wine del juego (`compatdata/<appid>/pfx/drive_c/users/steamuser/`). Max Payne 2: recetas de resolución (1080p, 900p, 720p) y texturas (media, baja), excluyentes entre sí; la del Widescreen Fix activa `WriteSettingsToFile`. Probado en la Ally: 720p aplicado → captura de 1280×720; deshacer devuelve 1920×1080. Sin confirmar: el efecto visual de las texturas.
- Controles: tres disposiciones (Estándar, Sigilo, Zurdo) con textos propios en `controles/6850.json`; `tools/mando.py --mod <carpeta>` genera las imágenes para el mod (solo mando, tema claro, por disposición e idioma). Paleta de la ficha acorde con la página F10 del mod. Ficha de Max Payne 2 (`controles/12150.json`). La ficha usa el estilo del esquema que trae el pack de Max Payne 2: fondo gris, mando de contorno blanco, letras A/B/X/Y de colores, etiquetas en mayúsculas. Pruebas: 119. Sin confirmar: el funcionamiento de las disposiciones jugando.

## 0.13.0
- **Ficha «Controles»**: el mando de Xbox con la acción de cada botón (LT, RT, LB, RB, A, B, X, Y, sticks, cruceta, View, Menú y los dos traseros). Botón «Controles» en la sección de GameFix de la página del juego; se abre a pantalla completa y se cierra con B. Los datos de cada juego son un JSON en `controles/<appid>.json` (textos en es/en); el primero es Hitman 2 (6850).
- El dibujo lo genera `gamefix/mando.py` (solo biblioteca estándar) sobre el SVG «Xbox One» de thehoodieguy02 (CC0, `gamefix/MANDO-LICENCIA.txt`), con paleta sobria. `tools/mando.py` produce también PNG y el TGA con alfa que lee el mod dentro del juego.
- Callable `controles(appid, lang)`.
- Pruebas: 118 (datos válidos, SVG bien formado, textos escapados, todo dentro de pantalla). Sin confirmar a ojo en la Ally: la ficha dentro de Steam (hace falta `tools/instalar.sh`).

## 0.12.0
- **Tarjeta de descarga**: mientras GameFix baja un mod o arreglo (GitHub o URL con hash), aparece un aviso discreto abajo a la derecha con el nombre, el porcentaje, la velocidad y el tiempo restante, y queda unos segundos al terminar («Descarga completa» o «Falló: …»). Es un componente global de Decky (`routerHook.addGlobalComponent`), idea tomada del servicio local de catálogo. Sin descargas no dibuja nada y consulta cada 2,5 s; con descargas, cada 1 s.
- Nuevo `gamefix/progress.py` (registro en memoria, sin datos personales) y callable `descargas`.
- Receta nueva `hitman2-enhanced` (Hitman 2: Silent Assassin): Hitman 2 Enhanced 0.9.0 de GitHub (proxy `d3d8.dll`), 1920×1080 a pantalla completa, menús ampliados y límite de fps al refresco. El editor de `.ini` ahora entiende claves con espacio (`Resolution 800x600`).
- El validador rechaza un `to` con el nombre del archivo (creaba una carpeta con ese nombre y el mod no cargaba).
- Receta nueva `mp2-widescreenfix` (Max Payne 2): pantalla ancha + mando (Xidi) + audio OpenAL, con `-nodialog`.
- Pruebas: 113. Sin confirmar en la Ally: el dibujo de la tarjeta (hace falta instalar con `tools/instalar.sh`).

## 0.11.2
- Lectores a prueba de datos mal formados: una ficha de Forgeinator corrupta (`paths`/`exclude` que no son listas, `saves` de otro tipo) ya no rompe la pantalla de partidas, y una respuesta rara de LibertyCity (resultados que no son objetos, `downloads` no numérico) ya no tumba la búsqueda de mods; solo da el error controlado.
- Comprobado contra Forgeinator 3.77: ven exactamente las mismas partidas en los 21 juegos de la tabla.
- Pruebas: 100.

## 0.11.1
- **Caza de errores** (mismas causas que Forgeinator 3.76):
  - Un juego cuya carpeta tenga **corchetes o comodines** en el nombre (`Juego [USA]`) no encontraba **ninguna** partida (valía para todos los juegos, no solo los de Forge): las carpetas ahora se «escapan» antes de buscar.
  - Rutas demasiado amplias de la ficha (`<dir>/*`, `~/`, `~/.config`, `~/.local/share`…) se rechazan.
  - Más secretos excluidos siempre (`credentials*`, `.env`, `cookies*`, `id_rsa*`…), sin tocar partidas de nombre parecido («Secret of Mana.srm»).
  - **LibertyCity**: «Vice City Stories» (PSP) se reconocía como Vice City y habría enseñado mods que no son suyos.
- Pruebas: 83.

## 0.11.0
- **Partidas: grupo «De Forgeinator»** en la lista izquierda (tus 30 juegos de Forge, entre los de Steam y el resto de accesos). Cada uno dice de dónde sale su ubicación: «Forgeinator declara N sitio(s) de partidas y las conserva al actualizar; GameFix las copia. Claves, cachés y registros nunca se copian». Si Forgeinator aún no la declara, lo dice y deja elegir una carpeta. Con tus datos: 25 de 30 conocidos.
- Copiar ahora, la copia al cerrar el juego, restaurar y la nube/espejo funcionan igual que en los demás juegos (la copia al cerrar ya cubría cualquier acceso). Probado el ciclo completo con un juego de Forge falso: copia (sin la clave ni la caché), pérdida de un archivo, restauración, y lo que no se copia tampoco se toca al restaurar. Antes de restaurar se guarda lo actual como otra copia.
- El estado de un juego lleva `forge` y `declared` (cuántas rutas declara Forgeinator).
- Pruebas: 59. Sin confirmar: verlo en la pantalla de la Ally con el plugin instalado, y la copia al cerrar un juego de Forge de verdad (hay que jugar uno con la ficha de Forgeinator 3.74).

## 0.10.0
- **Las partidas de los juegos de Forgeinator se leen de su ficha compartida** (`~/.local/share/forgeinator/juegos.json`, campo `saves`, Forgeinator 3.74): rutas con marcadores `<dir>` (carpeta del juego), `<prefix>` (prefijo de Proton, dentro o junto a la carpeta) y `~`, y una lista `exclude`. Si la ficha no trae el campo, se sigue leyendo el `.toml` del juego como antes.
- **Desconfianza con la ficha**: la escribe otro programa, así que solo valen rutas que empiecen por `<dir>/`, `<prefix>/` o `~/` y sin «..»; el prefijo solo como `<dir>/proton-prefix` o `<dir>/../proton-prefix`.
- **Secretos fuera siempre**: en los juegos de Forgeinator nunca se copian ni se suben claves o identidades en línea (`ryunet_online*`, `player-key.json`, `*.key`, `*.pem`, `*token*`), cachés, registros, `Partition*.img`, ISO ni ROM, aunque la ficha no lo diga (probado).
- La lista de Partidas marca esos juegos como conocidos (`known`) cuando la ficha los declara.
- Con tus datos reales (ficha de prueba de Forgeinator 3.74): 20 de los 25 juegos declarados enseñan sus partidas (de 3 KB a 8 MB, GoW 1 es lo mayor) y no se colaron secretos. Los demás aún no tienen partidas (sin jugar o carpeta vacía). **Todavía no se copia nada de ellos desde la interfaz** (siguiente paso: mostrarlos en «Partidas»). Sin confirmar con el plugin instalado en la Ally.
- Pruebas: `tests/test_ficha_partidas.py` (56 en total).

## 0.9.0
- **LibertyCity** (es.libertycity.net) como cuarta fuente de mods, solo para GTA III, Vice City, San Andreas y V: usa su búsqueda pública para programas (`/agent/search`, sin clave) y enseña los más descargados con título, valoración y descargas. **No descarga nada**: su `robots.txt` prohíbe las rutas de descarga y su instalador es solo de Windows; «Ver» abre la página del mod. Algunas descripciones vienen en ruso. En los demás juegos esta fuente no aparece.
- **Los juegos de Forgeinator quedan fuera de los arreglos y los mods** (el ensayo con Crash de PS4 con mods no salió bien): no salen en la lista de parches y la búsqueda de mods los rechaza. Se reconocen por su acceso (`Games/launcher/shortcuts/<id>.sh`). Los demás juegos de Steam y accesos que no son de Steam siguen igual.
- Partidas: la lista marca con `forge` los accesos que son juegos de Forgeinator (para el contrato en `docs/contrato-partidas.md`: Forgeinator declara dónde están, GameFix copia y sincroniza).
- Pruebas nuevas (`tests/test_libertycity_forge.py`, 49 en total). Consulta real a libertycity.net comprobada (GTA III, 8 mods). Sin confirmar: verlo en la pestaña Mods de la Ally con el plugin instalado.

## 0.8.0
- **Pestaña Mods.** Por cada juego instalado: lo que sabe la base de datos de GameFix (probado y con receta, por probar, mejor evitar y por qué) y los mods de la comunidad de **Nexus Mods** (API GraphQL v2 pública), **GameBanana** (API v11) y **ModDB** (1.ª página de /games/<juego>/mods, permitida por su robots.txt) juntos en una lista. El mismo mod en varias webs sale una vez con «+ otra web». Filtros por web y por clase. Caché de 6 h por juego; «Actualizar» la renueva. GTA III: 100 mods en ~4 s.
- **Sin distinguir «parche» de «mod»**: cada cosa tiene una clase (arreglo, gráficos, controles, interfaz, audio, idioma, contenido…), deducida de la categoría de la web o del nombre.
- La descarga no se automatiza: «Ver» abre la página del mod (Nexus solo permite descargar por programa a cuentas Premium o desde su web; ModDB prohíbe las descargas automáticas en su robots.txt). Lo que se prueba y funciona pasa a receta curada (descarga verificada por sha256) y se instala solo.
- **Base de datos aparte: gamefix-db** (repo local junto a este, aún sin publicar): una ficha por juego (`juegos/<appid>-<nombre>.json`) con los ids del juego en cada web, estado sin tocar, curados, por probar y a evitar. `tools/empaquetar.sh` la comprueba y la mete en `db/juegos.json`. Fichas: GTA III, Dead Space, RTCW.
- GInput marcado como «funciona» (stick derecho probado en la Ally con controles «Classic»).

## 0.7.2
- **OneDrive no abría** tras iniciar sesión («unable to get drive_id and drive_type»): rclone necesita la unidad, que su asistente pregunta y `config create` no. Ahora GameFix la pide a Microsoft Graph (`/me/drive`) con el token recién recibido y la guarda (formato comprobado). Probado con la cuenta del usuario: copias subidas a OneDrive.
- El inicio de sesión de 0.7.1 ya funciona (OneDrive dio el permiso a la primera). El registro decía «conectada … No conecta» cuando fallaba la prueba; ahora «guardada pero la prueba falló».

## 0.7.1
- **OneDrive/Drive/Dropbox: error -102 al volver del inicio de sesión.** Al abrir el navegador, Steam sale de la página de GameFix y el formulario, al desmontarse, cancelaba `rclone authorize` (en el registro: inicio y «código -15» en el mismo segundo); el navegador volvía a un puerto cerrado. Ahora el inicio de sesión vive fuera del formulario: espera hasta 10 min, avisa con una notificación al conectar y, al volver a Nubes, se ve «Esperando el inicio de sesión…» con «Cancelar». Cancelar a mano queda en el registro.
- **Google Drive con client_id propio** (el acceso compartido de rclone se retira en 2026): campos opcionales al añadir Drive y botón «Usar client_id propio» en una nube Drive existente (vuelve a iniciar sesión y la reescribe con el ID nuevo, sin perder las copias). Se comprueba el formato; el secreto queda solo en el rclone.conf de GameFix (permisos 600) y nunca en el registro.

## 0.7.0
- **Partidas solo donde hacen falta** (lo pidió el usuario): juegos de Steam **sin Steam Cloud** (Ludusavi marca `cloud: steam`; de 53 quedan 10) y **juegos que no son de Steam** (los 40 accesos de shortcuts.vdf). Los que tienen Steam Cloud no salen en la lista, la franja no muestra partidas y no se copian al cerrarlos (salvo carpeta elegida o copias anteriores).
- Juegos que no son de Steam: dónde guardan sale de (1) la **carpeta que elijas** con el selector de Decky («Elegir carpeta de partidas»; se guarda en `partidas_rutas`), (2) **Forgeinator** (`install_dir` + lo de `preserve` que parece partida: saves/, memcards/, savedata/…; sin copias de seguridad ni cachés), (3) **Ludusavi por nombre**. Probado: Tenkaichi 3, CTR, GOW3/SpartanPort.
- **Google Drive**: el permiso pedía acceso a todo el Drive (el `scope` solo se aplicaba al guardar); ahora va en `rclone authorize` (`drive.file`, comprobado en la dirección de Google). La respuesta de rclone 1.75 (base64) no se entendía → «error»; ahora se leen JSON y base64 (probado). Cada paso del inicio de sesión y todo error de partidas/nubes quedan en el registro (sin secretos).

## 0.6.0
- **Nubes para las copias de partidas (rclone)**: Google Drive, Dropbox y OneDrive (inicio de sesión en el navegador de Steam con `rclone authorize`; GameFix no ve la contraseña; Drive con permiso `drive.file`, solo los archivos que crea GameFix), WebDAV/Nextcloud, SFTP y carpeta de red SMB (formulario; contraseña ofuscada por rclone).
  - Archivo de rclone propio (`~/.config/gamefix/rclone.conf`, permisos 600), sin tocar el del usuario; las contraseñas nunca van al registro.
  - Cada copia nueva se sube sola (en segundo plano) a las nubes activadas, en `GameFix/partidas/<appid>/`.
  - «Subir todas», «Traer copias» (tras reinstalar o desde otro equipo; no sobrescribe nada local), «Probar», activar/desactivar y «Quitar» (lo subido se queda en la nube). Solo `rclone copy`: nunca se borra nada.
  - Pestaña Partidas: entrada «Nubes y copia externa» y, en cada juego, a dónde van sus copias.
- Espejo en Nextcloud configurado (`~/Nextcloud/Emulation/save-backups/gamefix`) y visible en la página.
- Probado con un servidor WebDAV real (rclone serve webdav) en las pruebas; Drive/Dropbox/OneDrive sin confirmar en el equipo.

## 0.5.0
- **Partidas guardadas.** Los juegos antiguos no suelen tener Steam Cloud y, con Proton, la partida vive en `compatdata/<appid>`, que Steam borra al desinstalar (así se perdieron las de GTA III). GameFix ahora:
  - sabe dónde guarda cada juego con la base de datos de **Ludusavi** (si está instalado; se convierte una vez en un índice por id de Steam: 64 456 juegos en <1 s) o con el campo `saves` de una receta;
  - hace **copia automática al cerrar un juego** (solo si cambió algo; se puede desactivar) y **antes de cada parche**;
  - copias en `~/.local/share/gamefix/partidas/<appid>/` (zip con las rutas como marcadores `<winDocuments>/…`); se guardan 15 automáticas por juego (las viejas se apartan, no se borran) y todas las manuales; espejo opcional (`partidas_espejo` en config.json, p. ej. Nextcloud);
  - **restaurar** con un toque: antes guarda lo que haya ahora como otra copia.
- Página completa: pestañas **Parches** / **Partidas** (juegos instalados con partidas conocidas y los que tienen copias aunque ya no estén instalados; lo de ahora en el juego, lista de copias con motivo y restaurar). En Parches, una línea con el estado de las partidas del juego.
- Franja de la página del juego: línea de partidas y botón; aparece también en juegos sin parches cuyas partidas se conocen.
- Panel del QAM: botón «Partidas guardadas». Sin confirmar en el equipo.

## 0.4.0
- **Página completa de GameFix dentro de Steam** (`/gamefix`): juegos a la izquierda (con el acento por segmentos) y, a la derecha, la pila de parches del juego en orden de carga, con número y línea de pila. Cada parche muestra categoría, estado, qué cambia (archivos, ajustes .ini, opción de lanzamiento) y de dónde viene, de qué depende y quién lo usa, con qué no es compatible, archivos compartidos, la ficha de compatibilidad y tu propia opinión. Acciones: aplicar/adoptar/volver a aplicar, deshacer, «Me funciona» / «Da problemas», «Aplicar N pendientes» en orden e «Ir al juego». Sin confirmar en el equipo.
- «Ver arreglos» en la página del juego y el panel del QAM (ahora un resumen por juego) llevan a esa página.
- Motor: `conflicts` (no se aplica si choca con uno aplicado), no se deshace un parche que otro aplicado necesita, no se pisa un archivo de otro parche si es distinto (si es idéntico se comparte y no se borra al deshacer el otro), orden de carga por dependencias, opiniones del usuario (`opiniones.json`), categorías y ficha `compat` en las recetas.
- Fuente nueva `url` (https con SHA-256 obligatorio) para mods que no están en GitHub.
- **GTA III: GInput** (Silent/CookiePLMonster): mando XInput completo, stick derecho para la cámara, vibración, botones de Xbox. Compatible con la versión de Steam 1.1 (ClassicAxis se descarta: solo 1.0). Sin confirmar en el juego.
- Widescreen Fix y SilentPatch de GTA III marcados «Funciona» (probados por el usuario el 2026-12-04).

## 0.3.2
- Página del juego: el borde izquierdo genérico (barra de 4 px de un color) pasa a ser **un segmento por parche**, en el orden en que se aplican, cada uno con el color de su estado y un brillo suave. Si una actualización cambia un parche, solo su segmento se vuelve naranja. Elegido entre 8 variantes probadas sobre la página real.

## 0.3.1
- Página del juego: comprobada en la Ally (GTA III): la franja aparece sobre la barra de Jugar con el estado correcto. El diálogo se abría desplazado hacia abajo (el foco caía en «Cerrar» y SilentPatch quedaba fuera de la vista): se quita el botón (B cierra), los bloques no repiten el nombre del juego ni las notas, y la franja nombra los arreglos en el orden en que se aplican.
- Panel: una receta sin archivos (solo `ini`/`launch_options`) rompía la lista (`source` faltante); arreglado.

## 0.3.0
- **Sección GameFix en la página del juego de Steam** (bajo la cabecera con Jugar), solo en juegos con receta: estado de un vistazo (color y texto) y «Ver arreglos» abre un diálogo con los mismos bloques que el panel (aplicar, adoptar, deshacer). Se engancha a la ruta `/library/app/:appid`; todo protegido: si Steam cambia su árbol, la sección no aparece y se anota en el registro. Sin confirmar en el equipo.
- Descargas desde el panel: el Python de Decky no encontraba los certificados del sistema (`CERTIFICATE_VERIFY_FAILED` al bajar SilentPatch); ahora se le indica el archivo de certificados del sistema (se sigue verificando).
- El código de los bloques se comparte entre el panel y la página del juego (`src/fixui.tsx`).

## 0.2.0
- Recetas con **ajustes de .ini** (`ini`: archivo, sección, clave, valor; `create` para crearlo): se aplican tras copiar los archivos, conservando comentarios, orden, estilo y finales de línea. Si el .ini es del juego se guarda el original; al deshacer vuelve entero, o solo nuestras claves si lo tocaste después.
- **Opciones de lanzamiento de Steam** (`launch_options`, con `%command%`): el panel las lee de Steam, las combina con las que ya tenías (lo tuyo se conserva), las pone y las anota; al deshacer vuelven las anteriores, salvo que las cambiaras a mano.
- Recetas solo de ajustes (sin archivos) permitidas. RTCW pone sola la opción que cambia WolfSP.exe por ioWolfSP.x64.exe.
- Recetas que dependen de otra (`requires`): no se aplican hasta que la otra esté puesta; el panel lo avisa y las ordena.
- **GTA III (Steam, 12100)**: Widescreen Fix de ThirteenAG (cargador de mods d3d8.dll, 16:9, SMAA, sin cargas entre islas; ajuste HideAABug=0 y opción de lanzamiento `WINEDLLOVERRIDES="d3d8=n,b"`) y SilentPatch de CookiePLMonster (en scripts/, requiere el anterior). Sin confirmar en el juego.
- El diálogo de confirmación y la terminal enseñan cada ajuste (`valor anterior → nuevo`) y las opciones de lanzamiento.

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
