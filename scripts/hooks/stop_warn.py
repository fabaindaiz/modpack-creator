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


def main() -> int:
    repo = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    done = subprocess.run([sys.executable, "-I", str(repo / ".agents/tools/bundle.py"), "hook", "stop", "--repo",
                           str(repo)], input=sys.stdin.read(), capture_output=True, text=True, timeout=55)
    out = as_warning(done.stdout)
    if out:
        print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
