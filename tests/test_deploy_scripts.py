"""The deploy scripts (d-7985ee-fd8f66): what they run, read from their source (they need docker and a server)."""

from pathlib import Path

RUN = Path(__file__).resolve().parent.parent / "scripts" / "run.sh"


def test_run_recreates_the_api_after_bringing_the_stack_up() -> None:
    """On 2026-10-05, podman-compose left the API on its old image after a build: `run.sh` brings everything up and then
    recreates the API alone (`--no-deps`, so MongoDB is never restarted by a deploy)."""
    lines = [line.strip() for line in RUN.read_text().splitlines() if line.strip().startswith("docker compose")]
    assert lines == ["docker compose -f docker/docker-compose.yaml up -d",
                     "docker compose -f docker/docker-compose.yaml up -d --force-recreate --no-deps api"]


def test_the_recreated_service_is_the_api_of_the_compose_file() -> None:
    compose = (RUN.parent.parent / "docker" / "docker-compose.yaml").read_text()
    assert "\n  api:\n" in compose
