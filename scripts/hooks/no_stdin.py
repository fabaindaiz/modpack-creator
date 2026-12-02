"""PreToolUse hook for Bash: refuse a command that feeds a script through stdin, a heredoc (`<<`, also inside a
command substitution), `python -`, or a python fed by a pipe with no script (`cat x | python3`).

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
    """The command with what is not shell code blanked: the inside of every quoted string, so `grep '<<'` is not a
    heredoc, and every arithmetic expansion, so `$((a<<b))` is not one either. A command substitution (`$(…)` or
    backticks) is code again, also inside double quotes: `"$(cat <<EOF … EOF)"` holds a heredoc.

    A stack of contexts: `code` (with its open parentheses), `'`, `"`, `` ` `` and `arith` (with its own)."""
    out: list[str] = []
    stack: list[list] = [["code", 0]]
    index, length = 0, len(command)
    while index < length:
        char, frame = command[index], stack[-1]
        kind = frame[0]
        ahead = command[index:index + 3]
        if kind == "'":
            if char == "'":
                stack.pop()
            out.append(char if char == "'" else " ")
            index += 1
            continue
        if kind == "arith":
            if char == "(":
                frame[1] += 1
            elif char == ")" and frame[1]:
                frame[1] -= 1
            elif ahead.startswith("))"):
                stack.pop()
                out.append("))")
                index += 2
                continue
            out.append(" ")
            index += 1
            continue
        if char == "\\":
            # An escaped character is never a quote nor an opening; inside double quotes it is text.
            pair = command[index:index + 2]
            out.append(pair if kind != '"' else " " * len(pair))
            index += 2
            continue
        if ahead == "$((" or (kind != '"' and ahead.startswith("((")):
            stack.append(["arith", 0])
            width = 3 if char == "$" else 2
            out.append(command[index:index + width])
            index += width
            continue
        if ahead.startswith("$("):
            stack.append(["code", 0])
            out.append("$(")
            index += 2
            continue
        if char == "`":
            if kind == "`":
                stack.pop()
            else:
                stack.append(["`", 0])
            out.append(char)
            index += 1
            continue
        if kind == '"':
            if char == '"':
                stack.pop()
            out.append(char if char == '"' else " ")
            index += 1
            continue
        # Code: a substitution's own code or the top level.
        if char in "'\"":
            stack.append([char, 0])
        elif char == "(" and kind == "code":
            frame[1] += 1
        elif char == ")" and kind == "code":
            if frame[1]:
                frame[1] -= 1
            elif len(stack) > 1:
                stack.pop()
        out.append(char)
        index += 1
    return "".join(out)


def _tokens(command: str) -> list[str]:
    lexer = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    try:
        return list(lexer)
    except ValueError:
        return command.split()


def _python_reads_stdin(tokens: list[str]) -> bool:
    """A python that reads its script from stdin: told so with `-`, or fed by a pipe with no script, `-c` nor `-m`
    (`cat x | python3 -I` runs what the pipe sends)."""
    for index, token in enumerate(tokens):
        if not PYTHON.search(token):
            continue
        has_script = False
        for arg in tokens[index + 1:]:
            if arg in SEPARATORS or arg.startswith(("<", ">", "|")):
                break
            if arg == "-":
                return True
            if arg in ("-c", "-m") or not arg.startswith("-"):
                has_script = True
                break
        if not has_script and _piped(tokens, index):
            return True
    return False


def _piped(tokens: list[str], index: int) -> bool:
    """Whether the command holding `tokens[index]` is fed by a pipe: the separator that starts it is `|` or `|&`."""
    for token in reversed(tokens[:index]):
        if token in ("|", "|&"):
            return True
        if token in SEPARATORS:
            return False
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
