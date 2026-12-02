"""The PreToolUse hook that refuses a Bash command reading a script from stdin: a heredoc or `python -`. AGENTS.md has
the rule («un comando nunca espera stdin»); the roadmap counted it broken in eight sessions, by the main agent and by
delegates told not to, so it runs at the tool call instead (owner, 2026-12-02)."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / "scripts" / "hooks" / "no_stdin.py"
_SPEC = importlib.util.spec_from_file_location("no_stdin", HOOK)
assert _SPEC and _SPEC.loader
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)
reason = _MODULE.reason


@pytest.mark.parametrize("command", [
    "cat <<EOF\nhello\nEOF",
    "cat > out.txt <<'EOF'\nx\nEOF",
    "python3 - <<EOF\nprint(1)\nEOF",
    "python3 -",
    "python -",
    "echo 'print(1)' | python3 -",
    "python3 -I - < script.py",
    "cd repo && cat <<-END\n\tx\nEND",
    "hatch run python -",
    # A python fed by a pipe, with no script and no -c: it runs what the pipe sends (review, 2026-12-02).
    "cat x | python3",
    "cat x | python3 -I",
    "cat x | python3 -I -u",
    "cat x | hatch run python",
    "cat x|python3",
    "cat x |& python3",
    # A heredoc inside a command substitution, also when the substitution is double-quoted.
    "git commit -m \"$(cat <<EOF\nmessage\nEOF\n)\"",
    "git commit -m \"$(cat <<'EOF'\nmessage\nEOF\n)\"",
    "echo \"a $(cat <<-END\n\tx\nEND\n) b\"",
    "x=$(cat <<EOF\ny\nEOF\n)",
    "echo \"`cat <<EOF\ny\nEOF\n`\"",
])
def test_a_command_that_reads_a_script_from_stdin_is_refused(command: str) -> None:
    assert reason(command)


@pytest.mark.parametrize("command", [
    "python3 -I scripts/audit.py",
    "python3 -c 'print(1)'",
    "python3 -I -c \"import sys; print(sys.argv)\" a b",
    "grep -n '<<' docs/roadmap.md",
    "grep -n \"heredoc <<EOF\" .claude/logs/agent-changelog.md",
    "cat <<< 'a here-string reads no script'",
    "git log --oneline -3",
    "ls -la -- -",
    "echo a - b",
    # A python in a pipeline that runs a script or -c reads only data from the pipe.
    "cat x | python3 -I scripts/audit.py",
    "cat x | python3 -I -c 'import sys; print(sys.stdin.read())'",
    "cat x | python3 -m json.tool",
    "python3 -I scripts/audit.py | cat",
    # Quoted `<<` stays text, also next to a command substitution that holds no heredoc.
    "grep -c '<<' \"$(git rev-parse --show-toplevel)/docs/roadmap.md\"",
    "echo \"$(echo '<<EOF')\"",
    # Arithmetic shifts are not heredocs.
    "echo $((a<<b))",
    "echo $((1 << 3))",
    "echo \"$((a<<2))\"",
    "((x = a<<b)); echo $x",
    "echo $(( (1+2)<<3 ))",
    "",
])
def test_an_ordinary_command_passes(command: str) -> None:
    assert reason(command) is None


def run_hook(payload: dict) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(HOOK)], input=json.dumps(payload), capture_output=True, text=True,
                          timeout=10, check=False)


def test_the_hook_blocks_with_exit_2_and_says_what_to_do() -> None:
    result = run_hook({"tool_name": "Bash", "tool_input": {"command": "cat <<EOF\nx\nEOF"}})
    assert result.returncode == 2
    assert "file" in result.stderr and "AGENTS.md" in result.stderr


def test_the_hook_lets_an_ordinary_command_through() -> None:
    result = run_hook({"tool_name": "Bash", "tool_input": {"command": "git status --short"}})
    assert result.returncode == 0 and result.stderr == ""


def test_the_hook_never_blocks_on_input_it_cannot_read() -> None:
    """A malformed payload or another tool is not this hook's business: it must not stop the session."""
    assert run_hook({"tool_name": "Read", "tool_input": {"file_path": "x"}}).returncode == 0
    result = subprocess.run([sys.executable, "-I", str(HOOK)], input="not json", capture_output=True, text=True,
                            timeout=10, check=False)
    assert result.returncode == 0
