"""The schema cache (~/.cache/modpack/, per server, one hour), its operations and their marks.

Task 4 of docs/superpowers/plans/2026-12-07-cli.md fills it; until then it adds no command."""
import typer


def register(app: typer.Typer) -> None:
    """Add this module's commands to the app: none yet."""
