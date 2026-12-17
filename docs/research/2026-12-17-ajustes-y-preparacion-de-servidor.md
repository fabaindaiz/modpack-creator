# Ajustes y preparación de un servidor con mods: guía para revisar (2026-12-17)

**Para qué.** El dueño pidió investigar qué se ajusta y qué se hace al crear un servidor de Minecraft con mods, para
revisarlo antes de diseñar el asistente de configuración (i-7985ee-364ff1). Esta guía es la materia prima de esa base de
conocimiento y de la checklist de cada servidor. **No está aprobada:** espera la revisión del dueño.

**Cómo se hizo.** Dos investigaciones delegadas en paralelo, con fuentes primarias (wiki de Minecraft, páginas de
Modrinth de cada mod, la documentación de cada mod y de Modrinth). Tienen dos límites:
- GitHub y varias páginas oficiales de Pterodactyl, Distant Horizons y spark no se pudieron abrir desde el entorno.
- Todo se leyó a través de un resumen de la página, no del texto completo.

Por eso cada dato lleva su marca:
- **✔** la fuente lo dice;
- **≈** lo dice una fuente no oficial o de la comunidad;
- **?** no verificado: viene de memoria o de una inferencia, y hay que comprobarlo antes de usarlo.

Lo que se sabe de Pterodactyl por el código de este repositorio sale de `src/library/api/client/pterodactyl.py` y de
`docs/references.md`.

**Alcance.** Fabric o NeoForge, Minecraft 1.20.x a 1.21.x, servidor pequeño y privado, instalado en Pterodactyl.

---

## 1. Qué hacer al crear un servidor, en orden

Esta es la propuesta de checklist. Cada paso dice si el panel podría hacerlo hoy, en lectura o escritura, o si es manual.

1. **Elegir la versión de Java** según la de Minecraft (§3). En Pterodactyl es la imagen Docker del egg. *Hoy: manual.* La
   API de cliente no cambia la imagen; la de aplicación sí (?).
2. **Fijar la memoria** del contenedor y el heap, `-Xms` igual a `-Xmx`, dejando entre 1 y 1,5 GB para el sistema
   (§3). *Hoy: manual.*
3. **Pedir los puertos extra** en Pterodactyl, por ejemplo el UDP del chat de voz (§5, §6). Un puerto concreto se pide
   como asignación desde la administración del panel; la API de cliente pide uno, pero el panel elige cuál (≈). *Hoy:
   manual.*
4. **Escribir `server.properties`** con los valores de §2, antes del primer arranque si importa la semilla o el nombre
   del mundo. *Hoy: manual.* El cliente de este repositorio sube archivos, pero no lee ni escribe el contenido de uno.
5. **Instalar el build** desde el panel: mods a `/mods`, datapacks a `world/datapacks`. *Hoy: sí, el panel.*
6. **Configurar los mods que lo necesitan** (§6): el puerto del chat de voz y su archivo, Distant Horizons, los
   reclamos de terreno. *Hoy: manual.*
7. **Primer arranque**, revisar `logs/latest.log` (?) y detener el servidor.
8. **Lista blanca y operadores:** `whitelist on`, `whitelist add <jugador>`, `op <jugador>` (? contra la página de
   comandos de la wiki). *Hoy: manual.* El cliente de este repositorio manda comandos a la consola.
9. **Pregenerar el mundo** (§4): borde del mundo, después Chunky o el pregen de Distant Horizons, no los dos a la vez.
   *Hoy: manual*, con comandos de consola.
10. **DNS:** un registro SRV si el puerto no es el 25565 (§5). *Fuera del panel.* <!-- privacy-allow: agent: puertos públicos de Minecraft y de un mod, no un dato de nadie -->
11. **Respaldo y reinicios programados** en Pterodactyl (§7). *Hoy: manual.*
12. **Ajustes del cliente:** los valores por defecto del pack para los jugadores (§8). Va en el `.mrpack`, no en el
    servidor.

---

## 2. `server.properties`

Fuente: https://minecraft.wiki/w/Server.properties ✔. **Cuidado:** esa página describe la versión más nueva. Dos datos
cambiaron después de 1.21.x:
- el valor por defecto de `white-list`;
- `enable-command-block`, que se quitó en 25w35a.

| Clave | Por defecto | Qué hace | Recomendado | Por qué |
|---|---|---|---|---|
| `view-distance` | 10 | Chunks enviados a cada jugador (3–32) ✔ | 8–10 para 2 a 6 jugadores; menos si el pack es pesado | es el costo principal de CPU y de red |
| `simulation-distance` | 10 | Radio donde las entidades se actualizan (3–32) ✔ | 6–8 (?) | lo más barato para sostener los TPS |
| `max-players` | 20 | Tope de jugadores ✔ | el tamaño real del grupo | — |
| `white-list` | `false` en 1.20–1.21 ✔ | Solo entran los de la lista; los operadores están en ella ✔ | `true` | servidor privado |
| `enforce-whitelist` | `false` ✔ | Expulsa al que no está cuando se recarga la lista ✔ | `true` | junto a `white-list` |
| `online-mode` | `true` ✔ | Solo cuentas verificadas por Mojang ✔ | `true` | `false` es inseguro en internet |
| `difficulty` | `easy` ✔ | — | la que elija el grupo | — |
| `spawn-protection` | 16 ✔ | Cuadrado protegido alrededor del spawn; 0 lo apaga; no actúa si no hay operadores ✔ | 0 (?) | en un servidor chico estorba construir cerca del spawn |
| `allow-flight` | `false` ✔ | Expulsa a quien pasa 5 s en el aire ✔ | `true` si algún mod da vuelo | un mod de vuelo o de mochilas propulsoras hace expulsar a los jugadores |
| `network-compression-threshold` | 256 ✔ | Tamaño desde el que comprime; -1 apaga ✔ | 256 | sin fuente de que otro valor ayude |
| `sync-chunk-writes` | `true` ✔ | Escrituras más seguras ante un corte, pero más lentas ✔ | `true` | `false` arriesga corromper el mundo |
| `max-tick-time` | 60000 ✔ | El watchdog mata el servidor si un tick tarda más; -1 lo apaga ✔ | -1 durante el pregen o con un pack pesado (?) | evita cierres falsos en el primer arranque |
| `level-name` | `world` ✔ | Carpeta del mundo ✔ | `world` | **este repositorio supone `world`** para los datapacks (i-7985ee-e09b36) |
| `level-seed` | vacío ✔ | Solo actúa al crear el mundo ✔ | la del grupo | — |
| `motd` | `A Minecraft Server` ✔ | Texto de la lista de servidores; más de 59 caracteres puede romperla ✔ | corto | — |
| `enable-rcon` | `false` ✔ | RCON va sin cifrar ✔ | `false` | Pterodactyl ya da consola |

Solo al crear el mundo: `level-seed` y el generador ✔. Que todas las demás claves pidan reiniciar es plausible, pero no
se verificó clave por clave (?).

---

## 3. Java y memoria

- **Java por versión de Minecraft:**
  - Minecraft 1.21.x y las revisiones de 1.20 de la quinta en adelante: Java 21 ✔;
  - Minecraft 1.18 o más nuevo: Java 17 ✔, así que las cuatro primeras revisiones de 1.20 usan Java 17 (?, la página no lo dice en esas palabras);
  - Java 25 desde 26.1 ✔.

  Fuente: https://minecraft.wiki/w/Tutorial:Setting_up_a_Java_Edition_server
- **`-Xms` igual a `-Xmx`** en un servidor dedicado ✔ (misma página; también https://docs.papermc.io/paper/aikars-flags).
- **Cuánta memoria.** La guía de Aikar recomienda 6 a 10 GB y restar 1 a 1,5 GB del contenedor para el sistema. Por
  ejemplo, 6,5 GB de heap en 8 GB ✔. No hay fuente primaria para una tabla por número de mods (?).
- **Flags de Aikar** (G1GC con `G1HeapRegionSize=8M`, `G1NewSizePercent=30`, `MaxTenuringThreshold=1`,
  `AlwaysPreTouch`, etc.) ✔. Están escritos para Paper; que convengan en Fabric o NeoForge con un Java moderno no se
  verificó (?). La wiki menciona ZGC como alternativa ✔.
- **En Pterodactyl**, el egg y la imagen definen Java y los flags (?). La página oficial del egg de Minecraft dio 404.

---

## 4. Preparar el mundo

- **Chunky** (https://modrinth.com/mod/chunky ✔), solo en el servidor y con permisos de operador.
  - Comandos: `chunky center`, `chunky radius`, `chunky start`, `chunky pause`, `chunky continue` y
    `chunky worldborder`, que copia el borde.
  - Flujo de la página: `worldborder center 0 0`, `worldborder set 20000`, `chunky worldborder`, `chunky start`.
- **Distant Horizons** (https://modrinth.com/mod/distanthorizons ✔).
  - Con el mod en el servidor y en el cliente, el servidor manda LODs a los clientes que tienen activada la generación
    lejana ✔.
  - Tiene su propio pregen: `/dh pregen start <dimensión> <origen> <radio>` (≈, hilo de la comunidad).
  - Chunky y el pregen de Distant Horizons juntos dejan huecos en los LODs (≈).
  - El archivo `config/DistantHorizons.toml` y su modo de generación `INTERNAL_SERVER` no están verificados (?).
- **Durante el pregen**, `max-tick-time=-1` (?).

---

## 5. Red

- **Puerto del juego:** 25565, TCP y UDP según la wiki ✔. <!-- privacy-allow: agent: puertos públicos de Minecraft y de un mod, no un dato de nadie -->
- **Registro SRV:** `_minecraft._tcp.<dominio>`, con valor `<prioridad> <peso> <puerto> <destino>` (la wiki muestra peso, puerto y destino; la prioridad es del formato SRV ?), por ejemplo
  `0 5 25570 mc.ejemplo.cl`. El destino necesita su registro A. Funciona en toda versión actual ✔. Fuente: tutorial de servidor de <!-- privacy-allow: agent: puertos públicos de Minecraft y de un mod, no un dato de nadie -->
  la wiki.
- **Chat de voz:** un puerto UDP aparte, que en Pterodactyl es otra asignación (§6).

---

## 6. Mods que piden configuración en el servidor

| Mod | Lado | Qué hay que hacer | Archivo y claves | Reinicio |
|---|---|---|---|---|
| Simple Voice Chat | ambos ✔ | Abrir UDP 24454; sin él no hay voz ✔ | `config/voicechat/voicechat-server.properties` ✔: `port` (24454; -1 usa el del juego, desaconsejado), `bind_address`, `voice_host`, `max_voice_distance` (48), `whisper_distance` (24), `force_voice_chat` ✔ | sí (?) | <!-- privacy-allow: agent: puertos públicos de Minecraft y de un mod, no un dato de nadie -->
| Plasmo Voice | ambos ✔ | Puerto UDP; `0` usa el del juego en UDP ✔ | `config/plasmovoice/server/config.toml` ✔: `[host] ip`, `port`; `[host.public]` detrás de un NAT ✔ | sí ✔ |
| Distant Horizons | ambos ✔ | Decidir si el servidor manda LODs y pregenerar (§4) | `config/DistantHorizons.toml` (?) | ? |
| Chunky | servidor ✔ | Pregenerar (§4) | ? | no |
| spark | ambos ✔ | Nada; `/spark profiler`, `/tps` para medir lag ✔; el perfilador nativo, solo Linux x86_64 ✔ | — | no |
| LuckPerms | servidor ✔ | Permisos por comando o por su editor web ✔ | `config/luckperms/luckperms.conf` (?) | ? |
| Open Parties and Claims | servidor o ambos ✔ | Ajustar reclamos; editar con el servidor apagado ✔ | `<mundo>/serverconfig/openpartiesandclaims-server.toml` ✔ | sí ✔ |
| Xaero's Minimap | cliente; servidor opcional ✔ | En el servidor da un id de mundo y deja forzar el modo cueva y el radar ✔ | `config/xaero/minimap` (versiones viejas) ✔ | sí ✔ |
| JourneyMap | ambos ✔ | El servidor controla funciones; no mapea ✔ | ? | ? |
| Waystones | ambos ✔ | Requiere Balm ✔; opciones de waystones globales ✔ | ? | ? |
| C2ME | servidor o ambos ✔ | Nada obligatorio; respaldar el mundo antes ✔ | `c2me.toml` ✔ | — |
| ServerCore | servidor ✔ | Ajustes de rendimiento opcionales | `config/servercore/config.yml`, `optimizations.yml` ✔ | ? |
| Krypton, Lithium, FerriteCore | — | Nada (Krypton ✔; los otros ?) | — | — |
| MiniMOTD, First Join Message, FTB Backups 2, Textile Backup, FTB Chunks, Chunky Border | — | sin verificar (?) | — | — |

---

## 7. Operación

- Respaldo antes de cada actualización y reinicios programados: las programaciones y los respaldos de Pterodactyl
  existen en su API de cliente (≈, https://pteroapi.com/docs/api/client, un espejo no oficial). Restaurar un respaldo por
  API no está confirmado (?).
- Los registros están en `logs/latest.log` y los cierres en `crash-reports/` (?).
- Para medir el lag, spark (§6).

---

## 8. Ajustes del cliente que trae el pack

- **Carpetas del `.mrpack`** ✔ (https://support.modrinth.com/en/articles/8802351-modrinth-modpack-format-mrpack):
  - `overrides/` se copia a la raíz de la instancia;
  - `client-overrides/` y `server-overrides/` se aplican después y pisan lo que coincida, cada una en su lado.
- **El problema:** un `options.txt` que viene en `overrides/` reemplaza el del jugador en cada actualización (no hay
  fuente que lo diga con esas palabras ?). La solución conocida es un mod que copia los valores solo si faltan:
  - **YOSBR** ✔ (https://modrinth.com/mod/yosbr): solo cliente, Fabric y Quilt, sin versión NeoForge.
    `config/yosbr/<ruta>` se copia a `<ruta>` solo si no existe, por ejemplo `config/yosbr/options.txt` →
    `options.txt`.
  - **Default Options** ✔ (https://modrinth.com/mod/default-options): solo cliente, Fabric, Forge y NeoForge, requiere
    Balm. Los valores se guardan con `/defaultoptions saveAll` en `config/defaultoptions/`.
  - Recomendación de la investigación: Default Options en NeoForge, y cualquiera de los dos en Fabric.
- **Lo que se suele fijar** (todo ?):
  - en `options.txt`: `renderDistance`, `simulationDistance`, las teclas `key_key.*`, `resourcePacks`, `lang`, `fov`;
  - Iris: `config/iris.properties`, con `shaderPack` y `enableShaders`;
  - Sodium: `config/sodium-options.json`.

---

## 9. Lo que el panel puede hacer hoy y lo que le falta

Esto sale del código del repositorio.
- **Puede:**
  - listar, descargar, subir, renombrar, crear carpetas y borrar archivos;
  - mandar comandos a la consola;
  - encender y apagar.

  Cada escritura pasa por `PTERODACTYL_WRITES`.
- **Le falta:**
  - leer y escribir el contenido de un archivo (`files/contents`, `files/write`);
  - leer el arranque y sus variables (`GET /startup`, `PUT /startup/variable`);
  - leer las asignaciones de red (`GET /network/allocations`).

  Sin eso, el asistente puede mostrar y explicar los pasos, pero no comprobar ni aplicar `server.properties`, el puerto
  del chat de voz ni la versión de Java.

---

## 10. Pendiente de verificar antes de usar esta guía

- Las páginas oficiales de Pterodactyl: la API de cliente (`startup`, `network`, `backups`) y el egg de Minecraft.
- La documentación de Distant Horizons: el archivo de configuración, el pregen y el modo de generación.
- Las configuraciones de LuckPerms, JourneyMap, Waystones, MiniMOTD, First Join Message, FTB Backups 2 y Textile Backup.
- Que todas las claves de `server.properties` piden reinicio, y los comandos `whitelist` y `op` en
  https://minecraft.wiki/w/Commands.
- Las claves de `options.txt`, Iris (y Oculus en NeoForge) y Sodium.
- Si los flags de Aikar convienen en Fabric o NeoForge.

## Preguntas para la revisión del dueño

1. ¿El orden de §1 es el que sigues al crear un servidor? ¿Falta o sobra algún paso?
2. ¿Los valores recomendados de §2 son los que quieres por defecto para un servidor privado?
3. ¿Qué mods de §6 importan para tus packs? Con eso se prioriza qué verificar primero en §10.
