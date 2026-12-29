# AGENTS.md

trazo: the tools in `packages/trazo/` and the paper template in `template/`.

## Done means green

`make check` runs the checks a change needs, chosen by the files it touches. Report its output before claiming a change works. Fix what a check or a hook reports; never bypass one (`--no-verify`), loosen a lint rule or add to a baseline in `scripts/lint/`.

## Branches

Branch from `develop` and open pull requests against it. Only the owner pushes `main`, release commits and tags.

## Risk

`make risk` prints the lowest tier a change may have. Raise it for a public signature, a contract or a dependency change; never lower it.

## Logins

Never run `claude` or `codex` login, logout or `setup-token`, and never write the keychain. When a scenario skips for a missing login, tell the owner.
