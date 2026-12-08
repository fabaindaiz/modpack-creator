"""The `modpack` CLI's package (task 1 of `docs/superpowers/plans/2026-12-07-cli.md`): installed in the gate's
environment from `clients/modpack/`, with its `modpack` command, its two dependencies pinned (d-7985ee-59220e), and a
README whose dependency table names every package the install brings, at the version installed, with its license
read at the source."""
import json
import re
import subprocess
import sys
import tomllib
from collections.abc import Callable
from importlib import metadata
from pathlib import Path
from typing import Any

import pytest
import typer
from packaging.requirements import Requirement
from typer.testing import CliRunner

from modpack_cli.errors import CliError, Exit

PACKAGE = Path(__file__).resolve().parent.parent / "clients" / "modpack"
PYPROJECT = tomllib.loads((PACKAGE / "pyproject.toml").read_text())


def test_the_package_is_installed_with_its_version() -> None:
    import modpack_cli

    assert metadata.version("modpack-cli") == modpack_cli.__version__
    # Installed editable from the tree, not a copy: a change to the source is what the tests run.
    assert Path(modpack_cli.__file__).resolve().is_relative_to(PACKAGE)


def test_the_modpack_command_points_at_the_app() -> None:
    [script] = [e for e in metadata.entry_points(group="console_scripts") if e.name == "modpack"]
    assert script.value == "modpack_cli.app:main"
    assert PYPROJECT["project"]["scripts"] == {"modpack": "modpack_cli.app:main"}


def test_only_typer_and_httpx_each_pinned_exactly() -> None:
    requirements = [Requirement(r) for r in PYPROJECT["project"]["dependencies"]]
    assert sorted(r.name for r in requirements) == ["httpx", "typer"]
    for requirement in requirements:
        [spec] = requirement.specifier
        assert spec.operator == "==", requirement


def test_python_312_like_the_rest() -> None:
    assert PYPROJECT["project"]["requires-python"] == ">=3.12"


def test_help_works_and_lists_every_exit_code() -> None:
    from modpack_cli.app import app

    result = CliRunner().invoke(app, ["--help"])
    assert result.exit_code == 0, result.output
    assert "Usage" in result.output
    for code in range(12):
        assert re.search(rf"^\s*{code}\s+\S", result.output, re.MULTILINE), (code, result.output)


def test_it_runs_with_its_own_dependencies_only() -> None:
    """Installed alone (`uv tool install`), the CLI has Typer, httpx and what they bring: not Click (Typer carries its
    own copy), not the server's code, not httpx2. Here those are installed, so the run hides them."""
    hide = "import sys\nfor name in ('click', 'src', 'httpx2', 'fastapi', 'starlette'): sys.modules[name] = None\n"
    run = "from modpack_cli.app import main\nsys.argv = ['modpack', '--help']\nmain()\n"
    result = subprocess.run([sys.executable, "-c", hide + run], capture_output=True, text=True,
                            stdin=subprocess.DEVNULL, cwd=PACKAGE, timeout=60)
    assert result.returncode == 0, result.stderr
    assert "Exit codes" in result.stdout


def _app_with(command: Callable[..., None]) -> typer.Typer:
    """The real group class and root callback, with one command of the test's: the real app adds none yet."""
    from modpack_cli.app import ModpackGroup, root

    test_app = typer.Typer(cls=ModpackGroup)
    test_app.callback()(root)
    test_app.command("probe")(command)
    return test_app


@pytest.mark.parametrize("exit", list(Exit))
def test_a_cli_error_ends_with_its_exit_code_and_its_message_on_stderr(exit: Exit) -> None:
    def probe() -> None:
        raise CliError(exit, f"probe failed with {int(exit)}")

    result = CliRunner().invoke(_app_with(probe), ["probe"])
    assert result.exit_code == int(exit)
    # Not a terminal: the error is JSON (tests/test_cli_output.py has the terminal's line).
    assert json.loads(result.stderr) == {"detail": f"probe failed with {int(exit)}", "code": exit.name.lower()}
    assert result.stdout == ""


def test_a_command_gets_the_connection_it_was_handed_or_a_new_one() -> None:
    from modpack_cli.config import Config
    from modpack_cli.transport import Connection

    seen: list[Any] = []

    def probe(ctx: typer.Context) -> None:
        seen.append(ctx.obj)

    handed = Connection(Config(url="https://x.example"))
    assert CliRunner().invoke(_app_with(probe), ["probe"], obj=handed).exit_code == 0
    assert CliRunner().invoke(_app_with(probe), ["probe"]).exit_code == 0
    assert seen[0] is handed and isinstance(seen[1], Connection) and seen[1] is not handed


def test_the_readme_names_every_command_and_every_exit_code() -> None:
    from modpack_cli.app import app

    readme = (PACKAGE / "README.md").read_text()
    commands = json.loads(CliRunner().invoke(app, ["help", "--json"]).stdout)["commands"]
    for command in commands:
        assert f"`modpack {command['name']}" in readme, command["name"]
    for code in range(12):
        assert re.search(rf"^\| {code} \|", readme, re.MULTILINE), code


def test_llms_txt_tells_an_agent_about_the_cli() -> None:
    llms = (PACKAGE.parent.parent / "src" / "web" / "llms.md").read_text()
    section = llms.split("## From a terminal", 1)[1].split("\n## ", 1)[0]
    assert "uv tool install ./clients/modpack" in section and "modpack guide" in section


def _installed_closure(name: str) -> dict[str, str]:
    """Every distribution `name` brings on this platform, with its installed version (extras left out)."""
    found: dict[str, str] = {}
    pending = [name]
    while pending:
        current = pending.pop()
        dist = metadata.distribution(current)
        key = dist.metadata["Name"].lower().replace("_", "-")
        if key in found:
            continue
        found[key] = dist.version
        for raw in dist.requires or []:
            requirement = Requirement(raw)
            if requirement.marker is None or requirement.marker.evaluate({"extra": ""}):
                pending.append(requirement.name)
    return found


def test_the_readme_names_every_dependency_with_its_version_and_license() -> None:
    readme = (PACKAGE / "README.md").read_text()
    section = readme.split("## Dependencies", 1)[1].split("\n## ", 1)[0]
    rows = {}
    for line in section.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 4 and cells[0] and not set(cells[0]) <= {"-"} and cells[0] != "Package":
            rows[cells[0].strip("`").lower()] = cells
    closure = _installed_closure("modpack-cli")
    del closure["modpack-cli"]
    assert set(closure) <= set(rows), sorted(set(closure) - set(rows))
    for name, version in closure.items():
        _, versions, license_, source = rows[name]
        assert version in versions, (name, version, versions)
        assert license_, name
        assert source.startswith("https://"), name
