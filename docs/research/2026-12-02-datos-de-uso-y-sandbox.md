# Los datos de uso del bundle bajo el sandbox (2026-12-02)

**Pregunta:** por qué `bundle.py usage` no guarda nada en este repositorio, y qué ajuste lo hace funcionar
sin esquivar el sandbox.

## Qué pasa

- `usage_state_dir` (`.agents/tools/bundle.py`, 0.0.40) guarda los datos fuera de todo repositorio, a
  propósito.
  - En macOS los guarda en `~/Library/Application Support/agent-guides/<carrier>`, aquí `r-7985ee`.
  - La única forma de moverlos es la variable `XDG_STATE_HOME`.
- El sandbox de Bash de este repositorio solo deja escribir en el árbol y en `$TMPDIR`, así que cada
  escritura de uso falla y el registro se pierde.
  - Cuatro entradas del registro de sesiones lo anotan.
- La carpeta existe y tiene datos de otros repositorios, escritos por sesiones sin sandbox. La de este
  repositorio nunca se creó.

## Qué dice la documentación de Claude Code

Leída el 2026-12-02 en las páginas `sandboxing`, `settings` y `permissions` de code.claude.com.

- **`sandbox.filesystem.allowWrite`** agrega rutas donde los comandos del sandbox pueden escribir.
  - `~/` se lee relativo al home.
  - Las listas de distintos niveles de configuración se suman, no se reemplazan.
  - Un cambio aplica a la sesión en curso, sin reiniciar.
- **Una regla `Edit(...)` de permiso** también da escritura al sandbox. Sin embargo, una redirección
  de Bash a una ruta con `~` sigue pidiendo aprobación.
- **Lo que no dice:**
  - si una ruta con espacio (`Application Support`) necesita algo especial;
  - cómo trata macOS una ruta que todavía no existe. En Linux, una ruta que no existe no tiene efecto,
    así que conviene crear la carpeta antes.

## Opciones

1. **Una entrada en la configuración de usuario** (`~/.claude/settings.json`), recomendada:
   `"sandbox": {"filesystem": {"allowWrite": ["~/Library/Application Support/agent-guides"]}}`.
   - Cubre todos los repositorios de esta máquina, porque los datos son por usuario y no por
     repositorio.
   - La carpeta solo contiene datos de uso, sin secretos.
   - Precio: un agente con sandbox puede escribir los datos de uso de otro repositorio. Hoy ya los
     escribe cualquier sesión sin sandbox.
2. **La misma entrada en `.claude/settings.json` de este repositorio.** Viaja con el repositorio a
   otras máquinas, pero hay que repetirla en cada uno de los otros repositorios.
3. **Mover los datos con `XDG_STATE_HOME`.** Se descarta: esa variable también mueve el estado de
   otros programas, como `gh`.
4. **Guardarlos dentro del repositorio.** Se descarta: rompe la regla del bundle de que los datos de
   uso nunca viven en un repositorio.

## Qué carpeta conviene de verdad

Revisado en el código el 2026-12-02. El dueño eligió la opción 2, solo este repositorio. Pidió además
pensar bien qué carpeta conviene.

- **Dentro del repositorio no se puede, ni siquiera en `.git/`.** `_usage_write` rechaza toda ruta que
  tenga un `.git` entre sus carpetas padre (`RefusedError`: «usage data is kept outside every
  repository»). `bundle.py now` sí escribe en `.git/agent-guides/now`, pero los datos de uso no
  tienen esa excepción.
- **La carpeta de este repositorio basta.** `usage_state_dir(repo)` da
  `…/agent-guides/r-7985ee`, y ahí van todos los `*.jsonl` y `measures.jsonl` de este repositorio.
  - La herramienta también escribe un `.gitignore` en la raíz `agent-guides/`, pero solo cuando falta, y
    ya existe.
  - Basta entonces con permitir `~/Library/Application Support/agent-guides/r-7985ee`, no toda la
    carpeta `agent-guides`.
  - Así un agente de este repositorio no puede escribir los datos de los otros 17.
- **El consentimiento debe quedar fuera.** `~/.config/agent-guides/consent.toml` lo escribe
  `usage set`, y queda fuera a propósito: un agente no debe poder darse permiso a sí mismo para
  recoger datos.
- **La carpeta es la adecuada para macOS.** `Application Support` es donde una herramienta guarda lo
  que genera para funcionar, que no son documentos del usuario. `Caches` no sirve, porque el sistema
  puede vaciarla. ASUNCIÓN, por la guía de Apple sobre el sistema de archivos, citada de memoria.
- **No verificado:** que una ruta con espacio funcione en `allowWrite`. Se prueba escribiendo un archivo
  ahí desde el sandbox una vez puesta la entrada.

**Recomendación:** `allowWrite` con `~/Library/Application Support/agent-guides/r-7985ee` en el
`.claude/settings.json` de este repositorio, con la carpeta creada antes.

## Qué le falta a la herramienta

Es una propuesta a la casa del bundle: el borrador 07 de la cosecha, en
`.superpowers/sdd/2026-12-01-rediseno-f2-lenguaje/harvest-drafts/`, que se copia con
`bundle.py propose`.

- Cuando una escritura de uso falla, decirlo e imprimir la entrada de configuración que la admitiría,
  en vez de perder el dato en silencio.
- Que `usage show` diga si la carpeta se puede escribir desde la sesión actual.
- Que el texto de instalación nombre esa entrada junto al paso del consentimiento.
