#!/usr/bin/env python3
"""PreToolUse hook for Bash: allow one plain read-only `gh api` call, ask for a write.

A read inside a larger command gets no decision, so the normal permission flow decides.
"""
import json
import re
import shlex
import sys

OPERATOR_CHARS = set("();<>|&")
SINGLE_QUOTED = re.compile(r"'[^']*'")
SAFE_CHARS = re.compile(r"[A-Za-z0-9 ._/:=,@%+\-();<>|&\"]*")
SAFE_HEADERS = {"accept", "x-github-api-version"}
LONG_FLAGS_WITH_VALUE = {
    "--method", "--field", "--raw-field", "--header", "--jq",
    "--template", "--preview", "--cache",
}
LONG_FLAGS_BOOL = {"--include", "--paginate", "--silent", "--slurp", "--verbose"}
SHORT_FLAGS_WITH_VALUE = "XfFHqtp"
SHORT_FLAGS_BOOL = "i"


def api_args(tokens: list[str]) -> list[str] | None:
    for i, tok in enumerate(tokens):
        if tok == "gh" and "api" in tokens[i + 1 :]:
            return tokens[tokens.index("api", i + 1) + 1 :]
    return None


def is_read(args: list[str]) -> bool:
    """Parse the flags as gh does. An unknown flag, or a value that looks like a flag, is not a read."""
    method, fields, positionals = "", False, []
    it = iter(args)
    for tok in it:
        if tok.startswith("--"):
            flag, eq, value = tok.partition("=")
            if flag in LONG_FLAGS_BOOL and not eq:
                continue
            if flag not in LONG_FLAGS_WITH_VALUE:
                return False
            if not eq:
                value = next(it, "-")
        elif tok.startswith("-") and len(tok) > 1:
            flag = ""
            for j, ch in enumerate(tok[1:], 1):
                if ch in SHORT_FLAGS_WITH_VALUE:
                    flag, value = ch, tok[j + 1 :] or next(it, "-")
                    break
                if ch not in SHORT_FLAGS_BOOL:
                    return False
            if not flag:
                continue
        else:
            positionals.append(tok)
            continue
        if value.startswith("-"):
            return False
        # a header can override the method; a jq filter can read the environment
        if flag in ("--header", "H") and value.partition(":")[0].strip().lower() not in SAFE_HEADERS:
            return False
        if flag in ("--jq", "q") and re.search(r"\benv\b", value):
            return False
        if flag in ("--method", "X"):
            method = value
        elif flag in ("--field", "--raw-field", "f", "F"):
            fields = True
    # one endpoint, and no URL that names another host
    if len(positionals) != 1 or "://" in positionals[0] or positionals[0].startswith("//"):
        return False
    method = method.upper()
    if positionals[0] == "graphql":
        # GraphQL is always a POST; "=@" loads the query from a file this hook cannot see
        return method in ("", "POST") and not any("mutation" in a.lower() or "=@" in a for a in args)
    return method == "GET" or (not method and not fields)


def decide(command: str) -> str | None:
    if not re.search(r"\bgh\b.*\bapi\b", command, re.S):
        return None
    # "#": shlex drops the text after it, also inside a word, where bash keeps it
    # ponytail: any "$" asks, so a GraphQL query with variables asks too; parse the query if that gets noisy
    if any(s in command for s in ("$", "`", "<(", "\n", "#", "\\")):
        return "ask"
    # with both quote kinds, the pattern below cannot tell which quote is inside the other
    if "'" in command and '"' in command:
        return "ask"
    # bash expands braces, globs and "~" outside single quotes; this parser does not
    if not SAFE_CHARS.fullmatch(SINGLE_QUOTED.sub("", command)):
        return "ask"
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        return "ask"
    # a quoted command string, as in `bash -c "gh api ..."`
    if any(re.search(r"\bgh\s+(.*\s)?api\b", tok) for tok in tokens):
        return "ask"
    segments: list[list[str]] = [[]]
    for tok in tokens:
        if tok and set(tok) <= OPERATOR_CHARS:
            segments.append([])
        else:
            segments[-1].append(tok)
    calls = [args for args in map(api_args, segments) if args is not None]
    if not calls:
        return None
    if not all(map(is_read, calls)):
        return "ask"
    plain = len(segments) == 1 and tokens[:2] == ["gh", "api"]
    return "allow" if plain else None


if __name__ == "__main__":
    decision = decide(json.load(sys.stdin).get("tool_input", {}).get("command", ""))
    if decision:
        reason = "read-only gh api call" if decision == "allow" else "gh api call that can write"
        json.dump(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": decision,
                    "permissionDecisionReason": reason,
                }
            },
            sys.stdout,
        )
