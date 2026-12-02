"""PreToolUse hook for Bash: refuse a command that feeds a script through stdin, a heredoc (`<<`) or `python -`.

AGENTS.md says «un comando nunca espera stdin»: a heredoc piped to `cat` hung a subagent twice, and the roadmap counts
the rule broken in eight sessions, by the main agent and by delegates told not to. Wired in `.claude/settings.json`
(the owner installs it; d-7985ee-cd52fa). Contract, from the Claude Code hooks reference: the payload arrives as JSON
on stdin with the command at `tool_input.command`; exit 2 blocks the call and its stderr reaches the agent; anything
else lets it through. A payload this hook can't read never blocks."""
import json
import re
import shlex
import sys
from typing import Optional

ADVICE = ("Refused by scripts/hooks/no_stdin.py (AGENTS.md: a command never waits on stdin). Write the script or text "
          "to a file with the Write tool and run that file, or pass a short script with `python3 -I -c '…'`.")
HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*(?:['\"]|[A-Za-z_])")
PYTHON = re.compile(r"(?:^|/)python(?:\d+(?:\.\d+)?)?$")
SEPARATORS = {"|", "||", "&", "&&", ";", "(", ")", "\n"}


def _without_quotes(command: str) -> str:
    """The command with the inside of every quoted string blanked, so `grep '<<'` is not a heredoc."""
    out, quote, escaped = [], None, False
    for char in command:
        if escaped:
            escaped = False
            out.append(" " if quote else char)
            continue
        if char == "\\" and quote != "'":
            escaped = True
            out.append(" " if quote else char)
            continue
        if quote:
            if char == quote:
                quote = None
                out.append(char)
            else:
                out.append(" ")
        elif char in "'\"":
            quote = char
            out.append(char)
        else:
            out.append(char)
    return "".join(out)


def _tokens(command: str) -> list[str]:
    lexer = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    try:
        return list(lexer)
    except ValueError:
        return command.split()


def _python_reads_stdin(tokens: list[str]) -> bool:
    for index, token in enumerate(tokens):
        if not PYTHON.search(token):
            continue
        for arg in tokens[index + 1:]:
            if arg in SEPARATORS or arg.startswith(("<", ">")):
                break
            if arg == "-":
                return True
            if arg in ("-c", "-m") or not arg.startswith("-"):
                break
    return False


def reason(command: str) -> Optional[str]:
    """Why the command is refused, or None when it reads no script from stdin."""
    if not command:
        return None
    if HEREDOC.search(_without_quotes(command)):
        return "a heredoc (<<) feeds the command through stdin"
    if _python_reads_stdin(_tokens(command)):
        return "`python -` reads its script from stdin"
    return None


def main() -> int:
    try:
        payload = json.loads(sys.stdin.read())
        command = payload["tool_input"]["command"] if payload.get("tool_name") == "Bash" else ""
    except (ValueError, KeyError, TypeError, AttributeError):
        return 0
    why = reason(command if isinstance(command, str) else "")
    if why:
        print(f"{why}. {ADVICE}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
