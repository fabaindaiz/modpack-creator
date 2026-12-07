# Un CLI para que una IA use la aplicación, y que sirva a una persona (2026-12-07)

El dueño pidió, el 2026-12-07, un CLI «pensado sobre todo para que una IA interactúe con la aplicación de forma más
fácil, pero también utilizable por humanos», y que se investigara en línea «una forma estándar de CLI para interactuar
con la IA». Antes había descartado un servidor MCP (d-7985ee-2730aa).

**Cómo se hizo:** un agente leyó fuentes en línea con WebFetch y WebSearch, que entregan un resumen de la página, no el
texto completo. Cada cita lleva el sesgo de ese resumen. El sandbox le impidió bajar ninguna fuente entera. Lo que viene
de memoria o de un fragmento de búsqueda va marcado ASUNCIÓN. Nada se probó en la máquina.

## Resumen

- **No existe un estándar formal de «CLI para agentes».** Hay convenciones consolidadas (clig.dev, stdout y stderr,
  códigos de salida) y guías de blogs y de skills comunitarias. Ninguna tiene detrás un organismo.
- **Los proveedores de agentes no prescriben un formato de CLI.** Anthropic dice que un agente aprende un CLI nuevo con
  `--help`, y que `gh` le funciona sin explicación. Su guía de herramientas pide respuestas de tamaño controlable,
  paginación, filtros y errores que digan cómo corregir.
- **El consenso práctico:** salida JSON, datos en stdout y mensajes en stderr, ningún prompt obligatorio, códigos de
  salida con significado, `--dry-run` y errores accionables.
- **Hay tres modelos de prior art:** comandos generados al arrancar desde la OpenAPI (Restish, MIT); comandos escritos a
  mano con `--json` y `--jq` (`gh`); un envoltorio con plantilla de entrada (`aws --generate-cli-skeleton`).
- **Recomendación del agente: un híbrido.** Un CLI genérico que arma sus comandos desde `/openapi.json`, más unos pocos
  atajos escritos a mano para los trabajos asíncronos y las acciones destructivas.
- **Se puede hacer solo con la biblioteca estándar de Python** (argparse y urllib). Typer es MIT, pero hoy arrastra
  rich y pydantic.

## 1. Qué dicen los proveedores de agentes

- **Anthropic, «Writing effective tools for agents»**
  ([enlace](https://www.anthropic.com/engineering/writing-tools-for-agents)), resumen de la página:
  - un parámetro `response_format` para elegir el nivel de detalle;
  - paginación, rangos, filtros y truncado, con valores por defecto sensatos;
  - errores que guíen hacia la corrección;
  - respuestas que ahorren tokens;
  - nombres con prefijo común;
  - herramientas que juntan flujos de varios pasos.
- **Claude Code, «Best practices»** ([enlace](https://code.claude.com/docs/en/best-practices)):
  - si un sistema tiene CLI, es «usually the easiest way in»;
  - con `gh` instalado, Claude abre un PR sin que se lo expliquen;
  - para un CLI nuevo basta con apuntarlo a `--help`;
  - MCP se menciona para los sistemas sin CLI.
- **Skills y CLAUDE.md** (misma página): sirven para los procedimientos de un equipo y no deben repetir lo que el agente
  puede descubrir solo. Aquí ese papel ya lo cumplen `/llms.txt` y las páginas markdown por operación.
- **Codex** ([enlace](https://learn.chatgpt.com/docs/codex/cli)): `codex exec` para correr sin interacción, AGENTS.md,
  y aprobaciones y sandbox. La página no habla del formato de salida de CLIs de terceros.
- **Gemini CLI** ([enlace](https://github.com/google-gemini/gemini-cli)): modo no interactivo, `--output-format json`,
  GEMINI.md, una herramienta de shell; licencia Apache 2.0.
- **GitHub Copilot agent y Cursor:** no se consultaron. ASUNCIÓN: no publican una guía de diseño de CLIs.

## 2. Estándares generales de CLI

De [clig.dev](https://clig.dev/), vía resumen:
- cero en éxito, distinto de cero en fallo;
- la salida principal a stdout; logs y errores a stderr;
- «Have machine-readable output where it does not impact usability», y `--json` para JSON;
- prompts solo si stdin es una terminal; `--no-input` apaga lo interactivo; «Never require a prompt»: siempre hay una
  vía por flags;
- `--dry-run` describe los cambios sin hacerlos; confirmar antes de lo peligroso;
- respetar `NO_COLOR` cuando no está vacío;
- seguir XDG para la configuración;
- **los secretos:** clig dice no leerlos de flags y desaconseja las variables de entorno. Un agente necesita la clave
  por entorno o por archivo: una salida es aceptar las dos, con el archivo en modo `0600`.

POSIX, GNU, `sysexits.h` y 12-factor: solo de memoria. ASUNCIÓN, por verificar en los textos originales.

## 3. Prior art

- **`gh`** ([doc](https://cli.github.com/manual/gh_help_formatting)):
  - `--json campos` devuelve JSON con esos campos; sin lista, muestra los disponibles;
  - `--jq` filtra sin necesitar `jq` instalado;
  - `--template` formatea con plantillas de Go;
  - `gh api` existe; no se verificó.
- **AWS CLI** ([doc](https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-skeleton.html)):
  - `--generate-cli-skeleton` da una plantilla JSON o YAML con todos los parámetros;
  - `--cli-input-json` la consume y se combina con flags;
  - `--output` elige el formato aparte;
  - el `--dry-run` de EC2 responde el error «DryRunOperation»;
  - `--query`: ASUNCIÓN.
- **Restish** ([repo](https://github.com/rest-sh/restish)): MIT; comandos desde la OpenAPI; filtros con su notación o
  jq; salida JSON, YAML, tabla, CSV y NDJSON. Que los arme al arrancar lo dice
  [este artículo](https://dev.to/danielgtaylor/mapping-openapi-to-the-cli-37pb), leído solo en un resultado de
  búsqueda: el comando es el `operationId`, los parámetros de ruta son argumentos y los de query son flags.
- **Otros generadores**, vistos solo en resultados de búsqueda, sin verificar licencia ni mantenimiento: Fern
  ([enlace](https://buildwithfern.com/post/cli-generator), `--help --format json`, acceso anticipado), Lathe
  (`commands --json` y una skill generada), Aperture (Rust), FuseCLI, specli (Typer) y openapi-cli4ai.
- **gcloud `--format`, `kubectl -o json` y `kubectl explain`:** no se verificaron. ASUNCIÓN.

## 4. ¿Hay un estándar emergente?

- **No** se encontró una RFC, una especificación ni un organismo detrás de un «estándar de CLI para agentes».
- **Sí** hay convenciones que se repiten:
  - [InfoQ, agosto de 2025](https://www.infoq.com/articles/ai-agent-cli): vías no interactivas, la salida estructurada
    tratada como una API con versión, operaciones idempotentes. Sostiene que MCP va encima de un buen CLI: no se
    excluyen;
  - [tumf, febrero de 2026](https://dev.to/tumf/agentic-cli-design-7-principles-for-designing-cli-as-a-protocol-for-ai-agents-2c10):
    siete principios: legible por máquina, no interactivo, idempotente, seguro por defecto, observable, eficiente en
    contexto e introspectable;
  - [better-cli](https://raw.githubusercontent.com/yogin16/better-cli/main/SKILL.md), Apache 2.0: se declara guía, no
    estándar.
- **Opinión, no hecho:** el debate CLI contra MCP gira en torno al costo de contexto. Hay cifras de blogs de proveedores
  (31 veces, Scalekit) con salvedades: la carga diferida de herramientas achica la diferencia. Vienen de
  [esta búsqueda](https://www.pubnub.com/blog/mcp-vs-cli-context-window-cost-blocks-ai) y no se verificaron.
- **La introspección no está estandarizada:** ni `--help` en JSON ni `commands --json`. Cada herramienta inventa el
  suyo.

## 5. Síntesis para este caso

**Propiedades**, con su fuente:
1. JSON por defecto cuando la salida no es una terminal, `--json` u `--output` explícito, y tabla para una persona
   (clig, gh).
2. Datos en stdout, diagnósticos en stderr (clig).
3. Ningún prompt. Lo destructivo exige `--yes`, y decide qué lo es la marca `x-safety: destructive` del esquema (clig,
   tumf).
4. `--dry-run` en lo destructivo (clig, AWS).
5. Códigos de salida documentados: 0 éxito, 2 uso, y uno por autenticación, no encontrado, conflicto, límite y trabajo
   fallido (InfoQ, tumf).
6. El error de la API pasa tal cual, `{detail, code, …}`, con `code` estable (Anthropic: errores accionables).
7. `--fields` y un filtro, paginación y límites, para ahorrar tokens (Anthropic, gh).
8. La clave por entorno o por archivo `0600`, nunca por flag (clig).
9. Los trabajos asíncronos: seguir `Location` con `--wait` y `--timeout`, o devolver el trabajo sin esperar (tumf).
10. `Retry-After` respetado, con reintentos acotados, y nunca un reintento de una escritura.
11. Introspección: `commands --json` y `describe <operación>`, leídos de `/openapi.json`, que ya trae `x-safety` (tumf).
12. `NO_COLOR` y detección de terminal (clig).

**Opciones:**
- **A, genérico al arrancar desde `/openapi.json`:** nunca se desfasa y cubre las 66 operaciones. Es pobre en los
  flujos de varios pasos y en los cuerpos complejos, y cada arranque cuesta un GET: hay que guardar el esquema en
  caché.
- **B, escrito a mano por flujo:** mejor ergonomía, mantenimiento alto, y se desfasa del esquema con facilidad.
- **C, híbrido (la recomendada por la investigación):** el núcleo de A (`list`, `describe`,
  `call <operationId> --param k=v --body @archivo`) más 5 a 10 atajos para los trabajos y lo destructivo, con un test
  que compare los atajos con el esquema. Aprovecha lo ya hecho (`operationId` cortos, `x-safety`, páginas `.md`).

**Biblioteca estándar o librerías:**
- argparse y urllib: sin dependencias y arranque rápido; subcomandos dinámicos factibles pero verbosos; `Retry-After`
  y `Location` a mano.
- Typer: MIT, pero requiere rich, pydantic y shellingham, y desde la 0.26.0 trae una copia de Click.
- Click y httpx: licencias no verificadas (ASUNCIÓN: BSD-3).
- Restish es MIT, pero está en Go: serviría como idea, no como código.

## Lo que no se pudo verificar

- POSIX, GNU, `sysexits.h` y 12-factor, de primera mano.
- gcloud, kubectl y `gh api`.
- La documentación de Copilot agent y de Cursor.
- Las licencias de Click, httpx y de los generadores desde OpenAPI.
- Ningún texto completo: el sandbox impidió bajar las fuentes.

## Fuentes

- https://clig.dev/
- https://www.anthropic.com/engineering/writing-tools-for-agents
- https://code.claude.com/docs/en/best-practices
- https://learn.chatgpt.com/docs/codex/cli
- https://github.com/google-gemini/gemini-cli
- https://cli.github.com/manual/gh_help_formatting
- https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-skeleton.html
- https://github.com/rest-sh/restish
- https://github.com/fastapi/typer
- https://www.infoq.com/articles/ai-agent-cli
- https://dev.to/tumf/agentic-cli-design-7-principles-for-designing-cli-as-a-protocol-for-ai-agents-2c10
- https://raw.githubusercontent.com/yogin16/better-cli/main/SKILL.md
- https://buildwithfern.com/post/cli-generator
