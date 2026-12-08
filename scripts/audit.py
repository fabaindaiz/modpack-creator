"""Comprueba el repositorio contra las reglas que él mismo escribe sobre sí.

Cada regla de abajo está escrita en AGENTS.md (§Invariantes) o en docs/decisions.md. Si una
regla cambia allí, cambia aquí también; si un chequeo de aquí no tiene regla, no debería
fallar el gate.

Dos severidades: los FALLOS detienen el gate; los AVISOS se imprimen siempre y no detienen
nada. Cada chequeo es una función sobre texto, para que tests/test_audit.py la vea fallar.
"""
from __future__ import annotations

import ast
import re
import subprocess
import sys
import tomllib
from collections.abc import Collection
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent

# Routers que hoy inyectan una base de datos o un cliente en vez de un servicio. La lista solo
# se achica: una violación nueva falla, y una entrada que ya no viola también falla, para que
# el arreglo la saque de aquí en el mismo cambio (docs/roadmap.md, capas).
LAYERING_BASELINE: set[tuple[str, str, str]] = set()
# POSTs que solo leen: Modrinth los define como consultas por hash (openapi.yaml v2.7.0), así
# que reintentarlos no repite ningún efecto. Cualquier otro POST/PATCH/PUT/DELETE con backoff
# falla (d-7985ee-05d032). Una entrada que ya no reintenta también falla.
IDEMPOTENT_POSTS = {
    ("src/library/api/client/modrinth.py", "files_hash_post_many"),
    ("src/library/api/client/modrinth.py", "files_update_hash_post"),
    ("src/library/api/client/modrinth.py", "files_update_individual"),
    ("src/library/api/client/curseforge.py", "files_get_many"),
}
# Lo que un router puede inyectar además de un servicio: el cliente OAuth del login.
ROUTER_ALLOWED_PROVIDERS = {"authlib_oauth"}

# Documents que existen sin registrarse en init_beanie. Solo se achica.
UNREGISTERED_BASELINE: set[str] = set()

# Variables opcionales de .env.default que no llevan la marca «Optional», y las que no llevan el
# default del código. Son líneas que escribió el dueño (i-7985ee-a900ec): el audit no las corrige,
# las exige al dueño. Solo se achican (i-7985ee-200672).
ENV_UNMARKED_BASELINE: set[str] = set()
# Empty since the template was restored (2026-12-01, d-7985ee-fd8f66): each optional variable is marked and
# carries the code's default. Only shrinks.
ENV_DEFAULT_BASELINE: set[str] = set()

MUTABLE_DEFAULT = (ast.Dict, ast.List, ast.Set, ast.DictComp, ast.ListComp, ast.SetComp)
NON_IDEMPOTENT = {"POST", "PATCH", "PUT", "DELETE"}


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def mutable_defaults(source: str, name: str) -> list[str]:
    """Ningún argumento por defecto mutable: se comparte entre llamadas (d-7985ee-147399)."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            defaults = [*node.args.defaults, *(d for d in node.args.kw_defaults if d is not None)]
            for default in defaults:
                if isinstance(default, MUTABLE_DEFAULT) or (
                        isinstance(default, ast.Call) and isinstance(default.func, ast.Name)
                        and default.func.id in {"dict", "list", "set"}):
                    label = getattr(node, "name", "lambda")
                    found.append(f"{name}:{default.lineno} {label}: argumento por defecto mutable")
    return found


def router_injections(source: str, name: str) -> set[tuple[str, str, str]]:
    """(archivo, función, provider) por cada Provide[Dependences.x] que no es un servicio."""
    found = set()
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for sub in ast.walk(node):
            if (isinstance(sub, ast.Subscript) and isinstance(sub.value, ast.Name) and sub.value.id == "Provide"
                    and isinstance(sub.slice, ast.Attribute)):
                provider = sub.slice.attr
                if not provider.endswith("Service") and provider not in ROUTER_ALLOWED_PROVIDERS:
                    found.add((name, node.name, provider))
    return found


def layering(found: set[tuple[str, str, str]], baseline: set[tuple[str, str, str]]) -> list[str]:
    """Los routers pasan por un servicio (d-7985ee-16ed28). La baseline solo se achica."""
    problems = [f"{f}: {fn} inyecta {p}; un router solo inyecta servicios" for f, fn, p in sorted(found - baseline)]
    problems += [f"{f}: {fn} ya no inyecta {p}; sácalo de LAYERING_BASELINE en scripts/audit.py"
                 for f, fn, p in sorted(baseline - found)]
    return problems


def documents_defined(source: str) -> set[str]:
    return {node.name for node in ast.walk(ast.parse(source)) if isinstance(node, ast.ClassDef)
            and any(isinstance(b, ast.Name) and b.id == "Document" for b in node.bases)}


def documents_registered(source: str) -> set[str]:
    registered: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "init_beanie":
            for kw in node.keywords:
                if kw.arg == "document_models" and isinstance(kw.value, ast.List):
                    registered |= {e.id for e in kw.value.elts if isinstance(e, ast.Name)}
    return registered


def registration(defined: set[str], registered: set[str], baseline: set[str]) -> list[str]:
    """Todo Document está en init_beanie (d-7985ee-8eb944): si no, usarlo lanza CollectionWasNotInitialized."""
    problems = [f"{d}: Document sin registrar en src/model/__init__.py (init_beanie)"
                for d in sorted(defined - registered - baseline)]
    problems += [f"{d}: ya está registrado; sácalo de UNREGISTERED_BASELINE en scripts/audit.py"
                 for d in sorted(baseline & registered)]
    return problems


def required_env(source: str) -> set[str]:
    """Variables leídas con getenv sin default: sin ellas la app no importa."""
    names = set()
    for node in ast.walk(ast.parse(source)):
        if (isinstance(node, ast.Call) and getattr(node.func, "id", None) == "getenv"
                and len(node.args) == 1 and not node.keywords and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)):
            names.add(node.args[0].value)
    return names


def env_template(required: set[str], template: str) -> list[str]:
    """Toda variable obligatoria aparece en .env.default (d-7985ee-2e4d10)."""
    keys = set(re.findall(r"^([A-Z][A-Z0-9_]*):", template, re.MULTILINE))
    return [f"{name}: obligatoria (getenv sin default) y ausente de .env.default" for name in sorted(required - keys)]


def _env_name_and_default(node: ast.Call) -> tuple[str, Optional[str]] | None:
    """(nombre, default literal o None) de una lectura de variable de entorno con default; None si no lo es."""
    callee = ast.unparse(node.func)
    if callee not in {"getenv", "getenv_opt", "os.getenv", "os.environ.get"}:
        return None
    if not node.args or not isinstance(node.args[0], ast.Constant) or not isinstance(node.args[0].value, str):
        return None
    default_node = node.args[1] if len(node.args) > 1 else next(
        (kw.value for kw in node.keywords if kw.arg == "default"), None)
    if callee == "getenv" and default_node is None:
        return None  # sin default: obligatoria (required_env)
    if isinstance(default_node, ast.Constant) and isinstance(default_node.value, str):
        return node.args[0].value, default_node.value
    return node.args[0].value, None


def optional_env(source: str) -> dict[str, set[Optional[str]]]:
    """Variables leídas con default (getenv con default, getenv_opt, os.getenv, os.environ.get): cada
    nombre con sus defaults literales; None si no hay default o no es un literal (se exige solo el nombre)."""
    found: dict[str, set[Optional[str]]] = {}
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and (read := _env_name_and_default(node)):
            found.setdefault(read[0], set()).add(read[1])
    return found


_TEMPLATE_KEY = re.compile(r"^#?\s?([A-Z][A-Z0-9_]*):\s*(.*)$")


def _template_entries(template: str) -> dict[str, tuple[Optional[str], bool]]:
    """Cada variable de la plantilla, activa o comentada: (valor entre comillas o None, marcada «Optional»).
    La marca es la del bloque de comentarios justo encima (saltando las variables que lo comparten)."""
    lines = template.splitlines()
    entries: dict[str, tuple[Optional[str], bool]] = {}
    for index, line in enumerate(lines):
        match = _TEMPLATE_KEY.match(line)
        if not match:
            continue
        quoted = re.fullmatch(r'"(.*)"\s*', match.group(2))
        above = index - 1
        while above >= 0 and _TEMPLATE_KEY.match(lines[above]):
            above -= 1
        comments = []
        while above >= 0 and lines[above].startswith("#") and not lines[above].startswith("# ──") \
                and not _TEMPLATE_KEY.match(lines[above]):
            comments.append(lines[above])
            above -= 1
        marked = any(re.match(r"#\s*Optional\b", c) for c in comments)
        entries.setdefault(match.group(1), (quoted.group(1) if quoted else None, marked))
    return entries


def env_template_required_marked(required: set[str], template: str) -> list[str]:
    """Lo contrario de la marca: una variable obligatoria (getenv sin default) no va marcada «Optional», o la
    plantilla invita a dejarla fuera y la API no arranca (revisión de d-7985ee-fd8f66)."""
    entries = _template_entries(template)
    return [f"{name}: obligatoria (getenv sin default) y marcada «Optional» en .env.default"
            for name in sorted(required) if name in entries and entries[name][1]]


def env_template_optional(optional: dict[str, set[Optional[str]]], template: str,
                          unmarked_baseline: Collection[str] = (), default_baseline: Collection[str] = ()) -> list[str]:
    """Toda variable opcional aparece en .env.default (activa o comentada), marcada «Optional», y con el
    default del código cuando es un literal único (i-7985ee-200672, d-7985ee-fd8f66). Las baselines solo
    se achican: una entrada que ya cumple también falla."""
    entries = _template_entries(template)
    problems = []
    for name in sorted(optional):
        if name not in entries:
            problems.append(f"{name}: opcional (getenv con default) y ausente de .env.default")
            continue
        value, marked = entries[name]
        if not marked and name not in unmarked_baseline:
            problems.append(f"{name}: opcional, pero .env.default no la marca «Optional»")
        elif marked and name in unmarked_baseline:
            problems.append(f"{name}: ya está marcada «Optional»; sácala de ENV_UNMARKED_BASELINE en scripts/audit.py")
        defaults = optional[name]
        if len(defaults) == 1 and None not in defaults:
            default = next(iter(defaults))
            if value != default and name not in default_baseline:
                problems.append(f"{name}: .env.default dice {value!r} y el default del código es {default!r}")
            elif value == default and name in default_baseline:
                problems.append(f"{name}: ya lleva su default; sácala de ENV_DEFAULT_BASELINE en scripts/audit.py")
    return problems


def python_versions(dockerfile: str, mypy_ini: str, pyproject: str, cli_pyproject: str) -> list[str]:
    """Una sola versión de Python: la imagen, mypy, hatch y el piso del paquete del CLI, `clients/modpack`
    (d-7985ee-7bc399)."""
    cli_floor = str(tomllib.loads(cli_pyproject).get("project", {}).get("requires-python", ""))
    found = {
        "docker/Dockerfile": re.search(r"python:(\d+\.\d+)", dockerfile),
        ".mypy.ini": re.search(r"^python_version\s*=\s*(\d+\.\d+)", mypy_ini, re.MULTILINE),
        "clients/modpack/pyproject.toml": re.fullmatch(r">=\s*(\d+\.\d+)", cli_floor.strip()),
    }
    versions = {k: m.group(1) if m else None for k, m in found.items()}
    versions["pyproject.toml"] = tomllib.loads(pyproject)["tool"]["hatch"]["envs"]["default"].get("python")
    if None in versions.values() or len(set(versions.values())) != 1:
        return [f"versiones de Python distintas o ilegibles: {versions}"]
    return []


def pinned_requirements(text: str) -> list[str]:
    """Cada dependencia lleva versión exacta y aparece una vez (d-7985ee-cd8f73): sin eso, CI y la
    imagen instalan lo más nuevo cada vez y una release externa rompe el gate sin cambiar el repo."""
    problems, seen = [], set()
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        name = re.split(r"[=<>!~\[; ]", line, maxsplit=1)[0].lower().replace("_", "-")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*(\[[A-Za-z0-9,._-]+\])?==[A-Za-z0-9.+!_-]+", line):
            problems.append(f"requirements.txt:{number} {line}: sin versión exacta (==)")
        if name in seen:
            problems.append(f"requirements.txt:{number} {name}: repetida")
        seen.add(name)
    return problems


def _retried_writes(source: str) -> list[tuple[int, str, set[str]]]:
    found = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.AsyncFunctionDef):
            continue
        retries = any("backoff" in ast.unparse(d) for d in node.decorator_list)
        methods = {m.group(1) for m in re.finditer(r"METHOD\.([A-Z]+)", ast.unparse(node))}
        if retries and methods & NON_IDEMPOTENT:
            found.append((node.lineno, node.name, methods))
    return found


def retried_writes(source: str, name: str, idempotent: set[tuple[str, str]]) -> list[str]:
    """Un reintento sobre un POST/PATCH/PUT/DELETE puede repetir un efecto en el servidor (d-7985ee-05d032)."""
    return [f"{name}:{line} {function}: reintenta un {'/'.join(sorted(methods))}"
            for line, function, methods in _retried_writes(source) if (name, function) not in idempotent]


def stale_idempotent_posts(idempotent: set[tuple[str, str]], sources: dict[str, str]) -> list[str]:
    """Una entrada de IDEMPOTENT_POSTS que ya no reintenta sale de la lista en el mismo cambio."""
    live = {(name, function) for name, text in sources.items() for _, function, _ in _retried_writes(text)}
    return [f"{name} {function}: ya no reintenta un POST; sácalo de IDEMPOTENT_POSTS en scripts/audit.py"
            for name, function in sorted(idempotent - live)]


def ungated_writes(source: str, name: str) -> list[str]:
    """Toda escritura a Pterodactyl pasa por `_write`, donde el interruptor de solo lectura la
    detiene (tarjeta one-write-gate-makes-read-only-real)."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.AsyncFunctionDef) or node.name == "_write":
            continue
        for call in ast.walk(node):
            if (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and call.func.attr == "_request"
                    and {m.group(1) for m in re.finditer(r"METHOD\.([A-Z]+)", ast.unparse(call))} & NON_IDEMPOTENT):
                found.append(f"{name}:{node.lineno} {node.name}: escribe en Pterodactyl sin pasar por _write")
                break
    return found


# Quien puede ser autor y committer de un commit de este repositorio: el dueño, el único autor
# (d-7985ee-8b8db2). El bundle 0.0.32 suma este segundo canal a las líneas de atribución.
AUTHORS = {"fabaindaiz <fabiandiaz@ug.uchile.cl>"}


def commit_identities(log: list[str], allowed: set[str]) -> list[str]:
    """Cada línea es `hash<TAB>autor<TAB>committer`; falla la que tenga otra identidad."""
    failures = []
    for line in log:
        short, author, committer = line.split("\t")
        for role, who in (("autor", author), ("committer", committer)):
            if who not in allowed:
                failures.append(f"commit {short}: {role} {who}, que no es el dueño del repositorio")
    return failures


def unpublished_log(root: Path = ROOT) -> list[str]:
    """Los commits que un push publicaría, con el mismo rango que `bundle.py trailers`: con upstream,
    `@{u}..HEAD`; sin él, los que ninguna rama remota tiene. En CI el workflow pone como upstream la
    base de la rama (`.github/workflows/check.yml`): el clon no tiene commits fuera del remoto."""
    upstream = subprocess.run(["git", "rev-parse", "--verify", "--quiet", "@{u}"], cwd=root, capture_output=True, text=True)
    commits = ["@{u}..HEAD"] if upstream.returncode == 0 else ["HEAD", "--not", "--remotes"]
    found = subprocess.run(["git", "log", "--format=%h%x09%an <%ae>%x09%cn <%ce>", *commits],
                           cwd=root, capture_output=True, text=True, check=True)
    return [line for line in found.stdout.splitlines() if line]


def main() -> int:
    sources = {rel(p): p.read_text() for p in [ROOT / "main.py", *sorted((ROOT / "src").rglob("*.py")),
                                               *sorted((ROOT / "scripts").glob("*.py")),
                                               *sorted((ROOT / "tests").glob("*.py"))]}
    failures: list[str] = []
    for name, text in sources.items():
        failures += mutable_defaults(text, name)
    injections: set[tuple[str, str, str]] = set()
    for name, text in sources.items():
        if name.startswith("src/routers/"):
            injections |= router_injections(text, name)
    failures += layering(injections, LAYERING_BASELINE)
    defined = set().union(*(documents_defined(t) for n, t in sources.items() if n.startswith("src/model/")))
    failures += registration(defined, documents_registered(sources["src/model/__init__.py"]), UNREGISTERED_BASELINE)
    required = set().union(*(required_env(t) for t in sources.values()))
    template = (ROOT / ".env.default").read_text()
    failures += env_template(required, template)
    failures += env_template_required_marked(required, template)
    optional: dict[str, set[Optional[str]]] = {}
    for name, text in sources.items():
        if name == "main.py" or name.startswith("src/"):  # la app, no los scripts ni los tests
            for var, defaults in optional_env(text).items():
                optional.setdefault(var, set()).update(defaults)
    failures += env_template_optional({k: v for k, v in optional.items() if k not in required}, template,
                                      ENV_UNMARKED_BASELINE, ENV_DEFAULT_BASELINE)
    failures += python_versions((ROOT / "docker/Dockerfile").read_text(), (ROOT / ".mypy.ini").read_text(),
                                (ROOT / "pyproject.toml").read_text(),
                                (ROOT / "clients/modpack/pyproject.toml").read_text())
    failures += pinned_requirements((ROOT / "requirements.txt").read_text())
    clients = {n: t for n, t in sources.items() if n.startswith("src/library/api/client/")}
    for name, text in clients.items():
        failures += retried_writes(text, name, IDEMPOTENT_POSTS)
    failures += stale_idempotent_posts(IDEMPOTENT_POSTS, clients)
    failures += ungated_writes(sources["src/library/api/client/pterodactyl.py"], "src/library/api/client/pterodactyl.py")
    failures += commit_identities(unpublished_log(), AUTHORS)
    advisories: list[str] = []

    for line in advisories:
        print(f"AVISO {line}")
    for line in failures:
        print(f"FALLO {line}")
    print(f"audit: {len(failures)} fallos, {len(advisories)} avisos; baseline de capas {len(LAYERING_BASELINE)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
