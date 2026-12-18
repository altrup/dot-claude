from gh_api_readonly import decide

CASES = {
    # not gh api: no decision
    "git status": None,
    "gh pr view 12": None,
    'echo "gh" && ls api': None,
    # one plain read: allow
    "gh api repos/o/r/pulls": "allow",
    "gh api -X GET search/issues -f q=bug": "allow",
    "gh api --method=get repos/o/r --jq .name": "allow",
    "gh api -H 'Accept: application/json' --paginate user/repos": "allow",
    "gh api graphql -f query='query { viewer { login } }'": "allow",
    # read inside a larger command: the normal permission flow decides
    "gh api repos/o/r | jq .name": None,
    "cd /tmp && gh api user > me.json": None,
    # writes: ask
    "gh api -X DELETE repos/o/r": "ask",
    "gh api -XPATCH repos/o/r": "ask",
    "gh api -iX POST repos/o/r/issues": "ask",
    "gh api --method PUT repos/o/r/topics": "ask",
    "gh api repos/o/r/issues -f title=x": "ask",
    "gh api repos/o/r/issues -ftitle=x": "ask",
    "gh api repos/o/r/issues --raw-field=title=x": "ask",
    "gh api repos/o/r/issues --input body.json": "ask",
    "gh api graphql -f query='mutation { addStar(input: {}) { clientMutationId } }'": "ask",
    "gh api graphql -F query=@q.graphql": "ask",
    "gh api graphql -X DELETE -f query='query { viewer { login } }'": "ask",
    "ls; gh api -X DELETE repos/o/r": "ask",
    "GH_HOST=x gh api -X DELETE repos/o/r": "ask",
    # a flag value that hides a flag from a simpler parser: ask
    "gh api --preview -H -X DELETE repos/o/r": "ask",
    "gh api -H -X DELETE repos/o/r": "ask",
    "gh api --jq -X DELETE repos/o/r": "ask",
    "gh api -- repos/o/r": "ask",
    "gh api --unknown-flag repos/o/r": "ask",
    "gh api -z repos/o/r": "ask",
    "gh api repos/o/r extra": "ask",
    "gh api --cache 1h -p corsair -t '{{.name}}' --silent repos/o/r": "allow",
    # cannot be parsed with confidence: ask
    'bash -c "gh api -X DELETE repos/o/r"': "ask",
    "echo $(gh api -X DELETE repos/o/r)": "ask",
    "gh api 'repos/o/r": "ask",
    # bash expands braces and globs outside quotes; shlex does not
    "gh api {repos/o/r,-XDELETE}": "ask",
    "gh api repos/o/r ?XDELETE": "ask",
    "gh api repos/o/r -[X]DELETE": "ask",
    "gh api ~/x": "ask",
    "gh api repos/o/r\\ -XDELETE": "ask",
    "ls; gh api {repos/o/r,-XDELETE}": "ask",
    "gh api 'search/issues?q=a{b}&per_page=5'": "allow",
    # bash reads a backslash or "$" inside double quotes; ask on both anywhere
    'gh api -H "\\"" {x,-XDELETE} -H "\\""': "ask",
    'gh api "repos/$OWNER/r"': "ask",
    'gh api -H "Accept: application/json" repos/o/r': "allow",
    # an apostrophe inside double quotes must not start a single-quoted span
    "gh api -H \"Accept: '\" {x,-XDELETE} -H \"Accept: '\"": "ask",
    # a header can override the method
    "gh api -H 'X-HTTP-Method-Override: DELETE' repos/o/r": "ask",
    "gh api -H 'x-github-api-version: 2022-11-28' repos/o/r": "allow",
    # another host
    "gh api --hostname evil.example repos/o/r": "ask",
    "gh api https://evil.example/x": "ask",
    "gh api //evil.example/x": "ask",
    # a jq filter can read the environment
    "gh api user --jq 'env.GH_TOKEN'": "ask",
    "gh api user -q env": "ask",
    # shlex drops text after a "#" inside a word; bash does not
    "gh api repos/o/r#x -X DELETE": "ask",
}

for command, want in CASES.items():
    got = decide(command)
    assert got == want, f"{command!r}: want {want}, got {got}"
print(f"{len(CASES)} cases pass")
