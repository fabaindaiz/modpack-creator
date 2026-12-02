"""load_env nunca escribe un valor en el log: `.env.yaml` guarda secretos, y el log sale del
proceso (docker logs, un agregador). Solo las claves."""
import logging
import os
from pathlib import Path

import pytest

SECRET = "s3cr3t-value-never-logged"


@pytest.mark.parametrize("verbose", [False, True])
def test_load_env_logs_keys_never_values(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                         caplog: pytest.LogCaptureFixture, verbose: bool) -> None:
    from src.library import utils

    monkeypatch.setattr(utils, "SKIPPED_NON_STRING", set())
    monkeypatch.setenv("LOAD_ENV_PRESENT", "already")
    monkeypatch.delenv("LOAD_ENV_NEW", raising=False)
    path = tmp_path / ".env.yaml"
    path.write_text(f'LOAD_ENV_PRESENT: "{SECRET}-a"\nLOAD_ENV_NEW: "{SECRET}-b"\nLOAD_ENV_NUMBER: 8080\n')
    with caplog.at_level(logging.DEBUG):
        utils.load_env(str(path), verbose=verbose)
    monkeypatch.delenv("LOAD_ENV_NEW")

    logged = caplog.text
    assert SECRET not in logged and "8080" not in logged
    assert "LOAD_ENV_PRESENT" in logged
    if verbose:
        assert "LOAD_ENV_NEW" in logged


def test_a_test_run_never_loads_the_owners_env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """main.py loads `.env.yaml` from the working directory when it is imported. The sandbox hides
    the owner's file, but `scripts/test-mongo.sh` runs outside it: there his real configuration
    (`SESSION_HTTPS_ONLY: "false"` for a local run, his tokens) leaked into every test. The test
    run's configuration is conftest's, and nothing else."""
    import main

    (tmp_path / ".env.yaml").write_text('LOAD_ENV_OWNER: "from-the-owners-file"\n')
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("LOAD_ENV_OWNER", raising=False)
    main.load_env(".env.yaml")
    assert "LOAD_ENV_OWNER" not in os.environ
