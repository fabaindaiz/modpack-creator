"""The close's checks at the stop, as a warning that never stops the session (the owner, 2026-12-08).

`bundle.py hook stop` answers `{"decision": "block", "reason": ...}` when a check of the close fails, which makes the
session keep going until the agent answers it. Here that answer becomes `{"systemMessage": ...}`: the same text,
shown as a warning, and the stop goes on. Any other output passes as it is; no output, none."""
import json
import subprocess
import sys
from pathlib import Path


def as_warning(output: str) -> str:
    text = output.strip()
    if not text:
        return ""
    try:
        answer = json.loads(text)
    except ValueError:
        return text
    if isinstance(answer, dict) and answer.get("decision") == "block":
        return json.dumps({"systemMessage": f"Aviso: {answer.get('reason', '')}"})
    return text


# The checks get this long; past it the stop goes on with a line saying so (the owner, 2026-12-09: a 55 s limit,
# passed while the gate ran beside it, failed the hook and stopped the session).
LIMIT_S = 15


def main() -> int:
    """Always 0: whatever happens to the checks (too slow, broken), the stop goes on."""
    repo = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    try:
        done = subprocess.run([sys.executable, "-I", str(repo / ".agents/tools/bundle.py"), "hook", "stop", "--repo",
                               str(repo)], input=sys.stdin.read(), capture_output=True, text=True, timeout=LIMIT_S)
    except subprocess.TimeoutExpired:
        print(json.dumps({"systemMessage": f"Aviso: los chequeos del cierre no terminaron en {LIMIT_S} s; "
                                           "córrelos con `bundle.py close` antes de cerrar."}))
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(json.dumps({"systemMessage": f"Aviso: los chequeos del cierre no corrieron ({error}); "
                                           "córrelos con `bundle.py close`."}))
        return 0
    out = as_warning(done.stdout)
    if out:
        try:
            print(out)
        except (OSError, ValueError):
            # A stdout that cannot take the answer (review of 02947f8): the warning is lost, the stop goes on.
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
