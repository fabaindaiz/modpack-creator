"""Cada chequeo de scripts/audit.py se ve fallar sobre un caso malo y pasar sobre uno bueno.

Un chequeo que nunca falla es un verde constante, no un chequeo.
"""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("audit", Path(__file__).parent.parent / "scripts" / "audit.py")
assert _spec and _spec.loader
audit = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(audit)


def test_mutable_defaults() -> None:
    assert audit.mutable_defaults("def f(headers: dict = {}): pass", "x.py")
    assert audit.mutable_defaults("async def f(*, ids=list()): pass", "x.py")
    assert not audit.mutable_defaults("def f(headers=None, loaders=()): pass", "x.py")


def test_layering() -> None:
    router = (
        "async def handler(db = Depends(Provide[Dependences.modpackDatabase]),\n"
        "                  svc = Depends(Provide[Dependences.modpackService]),\n"
        "                  oauth = Depends(Provide[Dependences.authlib_oauth])): pass\n")
    found = audit.router_injections(router, "r.py")
    assert found == {("r.py", "handler", "modpackDatabase")}
    assert audit.layering(found, set())
    assert audit.layering(set(), found)
    assert not audit.layering(found, found)


def test_registration() -> None:
    models = "class A(Document): pass\nclass B(Document): pass\nclass C(BaseModel): pass\n"
    init = "async def f():\n    await init_beanie(database=x, document_models=[A])\n"
    defined, registered = audit.documents_defined(models), audit.documents_registered(init)
    assert defined == {"A", "B"} and registered == {"A"}
    assert audit.registration(defined, registered, set())
    assert not audit.registration(defined, registered, {"B"})
    assert audit.registration(defined, registered | {"B"}, {"B"})


def test_env_template() -> None:
    required = audit.required_env('X = getenv("NEEDED")\nY = getenv("OPTIONAL", "d")\nZ = getenv_opt("MAYBE")')
    assert required == {"NEEDED"}
    assert audit.env_template(required, 'OTHER: "x"\n')
    assert not audit.env_template(required, 'NEEDED: "x"\n')


def test_optional_env_collects_every_read_with_a_default() -> None:
    source = ('import os\nA = getenv("NEEDED")\nB = getenv("WITH_DEFAULT", "d")\nC = getenv_opt("MAYBE")\n'
              'D = getenv_opt("OPT_DEFAULT", "x")\nE = getenv("COMPUTED", str(7))\nF = os.getenv("RAW", "r")\n'
              'G = os.environ.get("ENVGET")\nH = getenv(name, "skip")\nI = getenv("KW", default="k")\n')
    assert audit.optional_env(source) == {"WITH_DEFAULT": {"d"}, "MAYBE": {None}, "OPT_DEFAULT": {"x"},
                                          "COMPUTED": {None}, "RAW": {"r"}, "ENVGET": {None}, "KW": {"k"}}


TEMPLATE = (
    '# ── Section ───\n'
    '# Required thing.\n'
    'NEEDED: ""\n'
    '# Optional: a tunable, and its partner.\n'
    'TUNABLE: "5"\n'
    '# PARTNER: "/docs"\n'
    '\n'
    '# Not marked: reads as required.\n'
    'UNMARKED: "on"\n'
)


def test_env_template_optional() -> None:
    optional = {"TUNABLE": {"5"}, "PARTNER": {"/docs"}}
    assert not audit.env_template_optional(optional, TEMPLATE)
    # An optional variable missing from the template is red.
    assert audit.env_template_optional({**optional, "MISSING": {"x"}}, TEMPLATE)
    # Present but not marked «Optional» is red, unless it is in the baseline (which only shrinks).
    assert audit.env_template_optional({"UNMARKED": {"on"}}, TEMPLATE)
    assert not audit.env_template_optional({"UNMARKED": {"on"}}, TEMPLATE, unmarked_baseline={"UNMARKED"})
    assert audit.env_template_optional(optional, TEMPLATE, unmarked_baseline={"TUNABLE"})
    # A literal default must be the template's value; a computed one (None) needs the name only.
    assert audit.env_template_optional({"TUNABLE": {"6"}}, TEMPLATE)
    assert not audit.env_template_optional({"TUNABLE": {None}}, TEMPLATE)
    assert not audit.env_template_optional({"TUNABLE": {"6"}}, TEMPLATE, default_baseline={"TUNABLE"})
    assert audit.env_template_optional(optional, TEMPLATE, default_baseline={"PARTNER"})
    # Two different literal defaults in the code: only the name is required.
    assert not audit.env_template_optional({"TUNABLE": {"6", "7"}}, TEMPLATE)
    # The required check keeps working: a required variable missing is still red.
    assert audit.env_template({"NEEDED"}, TEMPLATE.replace('NEEDED: ""\n', ""))
    assert not audit.env_template({"NEEDED"}, TEMPLATE)
    # A required variable only commented out does not count as present.
    assert audit.env_template({"PARTNER"}, TEMPLATE)


def test_python_versions() -> None:
    pyproject = '[tool.hatch.envs.default]\npython = "3.12"\n'
    cli = '[project]\nname = "modpack-cli"\nrequires-python = ">=3.12"\n'
    assert not audit.python_versions("ARG python=python:3.12-slim", "python_version = 3.12", pyproject, cli)
    assert audit.python_versions("ARG python=python:3.13-slim", "python_version = 3.12", pyproject, cli)
    # The CLI's package (clients/modpack) says the same version as its floor; another floor, or none, fails.
    assert audit.python_versions("ARG python=python:3.12-slim", "python_version = 3.12", pyproject,
                                 cli.replace("3.12", "3.11"))
    assert audit.python_versions("ARG python=python:3.12-slim", "python_version = 3.12", pyproject,
                                 '[project]\nname = "modpack-cli"\n')


def test_pinned_requirements() -> None:
    assert not audit.pinned_requirements("fastapi==0.142.2\nuvicorn[standard]==0.37.0  # server\n\n")
    assert audit.pinned_requirements("fastapi\n")
    assert audit.pinned_requirements("fastapi>=0.100\n")
    assert audit.pinned_requirements("fastapi==1.0\nFastAPI==1.0\n")


def test_retried_writes() -> None:
    client = ("@backoff.on_exception(backoff.expo, Exception, max_tries=2)\n"
              "async def power(self):\n    await self._request(method=METHOD.POST, path='p')\n"
              "@backoff.on_exception(backoff.expo, Exception, max_tries=2)\n"
              "async def read(self):\n    await self._request(method=METHOD.GET, path='p')\n")
    assert [w.split()[1] for w in audit.retried_writes(client, "c.py", set())] == ["power:"]
    # Un POST que solo lee se declara, y entonces se puede reintentar.
    assert not audit.retried_writes(client, "c.py", {("c.py", "power")})


def test_an_idempotent_post_that_no_longer_retries_leaves_the_list() -> None:
    client = "async def power(self):\n    await self._request(method=METHOD.POST, path='p')\n"
    assert audit.stale_idempotent_posts({("c.py", "power"), ("c.py", "gone")}, {"c.py": client}) == [
        "c.py gone: ya no reintenta un POST; sácalo de IDEMPOTENT_POSTS en scripts/audit.py",
        "c.py power: ya no reintenta un POST; sácalo de IDEMPOTENT_POSTS en scripts/audit.py"]


def test_an_unpublished_commit_by_another_identity_fails() -> None:
    """Bundle 0.0.32: the attribution has a second channel, the commit's author and committer. In a
    fresh environment git may be configured as the assistant, and no trailer says so."""
    owner = "Dueño <dueno@example.org>"
    log = [f"abc1234\t{owner}\t{owner}", f"def5678\tAsistente <bot@example.org>\t{owner}",
           f"0123abc\t{owner}\tAsistente <bot@example.org>"]
    assert audit.commit_identities(log, {owner}) == [
        "commit def5678: autor Asistente <bot@example.org>, que no es el dueño del repositorio",
        "commit 0123abc: committer Asistente <bot@example.org>, que no es el dueño del repositorio"]
    assert not audit.commit_identities(log[:1], {owner})
    assert not audit.commit_identities([], {owner})


def _git(repo: Path, *args: str) -> str:
    import subprocess
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=Dueño", "-c", "user.email=dueno@example.org",
                           "-c", "commit.gpgsign=false", *args], capture_output=True, text=True, check=True).stdout


def _commit(repo: Path, subject: str) -> None:
    _git(repo, "commit", "--allow-empty", "-q", "-m", subject)


def test_the_identity_check_reads_the_branch_against_its_upstream(tmp_path: Path) -> None:
    """In CI the clone has no commit off a remote (the checkout is the remote's branch): the workflow
    makes the branch's base its upstream, and the check reads `@{u}..HEAD`, as `bundle.py trailers`
    does. Without an upstream, the commits on no remote, as before."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _commit(repo, "on main")
    _git(repo, "branch", "ci-base")
    _git(repo, "switch", "-q", "-c", "work")
    _commit(repo, "on the branch")
    # No upstream and no remote: every commit is unpublished.
    assert [line.split("\t")[0] for line in audit.unpublished_log(repo)] == [
        _git(repo, "rev-parse", "--short", "HEAD").strip(), _git(repo, "rev-parse", "--short", "HEAD~1").strip()]
    _git(repo, "branch", "--set-upstream-to=ci-base")
    assert [line.split("\t")[0] for line in audit.unpublished_log(repo)] == [
        _git(repo, "rev-parse", "--short", "HEAD").strip()]


def test_a_required_variable_is_never_marked_optional() -> None:
    """The template's header says an unmarked variable is required. The converse holds too: a required variable
    (getenv without a default) marked «Optional» would invite leaving it out, and the API would not start (review of
    d-7985ee-fd8f66)."""
    template = "# Optional: something.\nNEEDED: \"\"\n# Required.\nALSO: \"\"\n"
    assert audit.env_template_required_marked({"NEEDED", "ALSO"}, template) == [
        "NEEDED: obligatoria (getenv sin default) y marcada «Optional» en .env.default"]
    assert not audit.env_template_required_marked({"ALSO"}, template)
