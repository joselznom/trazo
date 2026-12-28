# Contributing to trazo

You need [uv](https://docs.astral.sh/uv/), Make and Pandoc.

```bash
git clone https://github.com/joselznom/trazo.git
cd trazo
make hooks   # once per clone: checks each commit and each push
make check   # the checks your change needs
make help    # everything else
```

Branch from `develop` and open pull requests against it. `main` moves only at
a release, because both apps install the plugin from it.

## Try a change

In a real paper, point its launcher at your checkout:

```bash
export TRAZO_DEV=../trazo/packages/trazo
.trazo/trazo doctor
```

The plugin, from a local clone instead of GitHub:

```bash
claude plugin marketplace add /path/to/trazo && claude plugin install trazo@trazo
codex plugin marketplace add /path/to/trazo && codex plugin add trazo@trazo
```

## Release

Only the owner releases.

1. Bump the version (`make test-package` names each file that still has the
   old one) and run `make template-variants`.
2. In `CHANGELOG.md`, rename `## Unreleased` to `## vX.Y.Z (YYYY-MM-DD)`. Run
   `make test-linux` and commit on `develop` as
   `chore(release): trazo and template vX.Y.Z`. Do not push yet.
3. Do the manual checks in the desktop apps
   (`make acceptance ACCEPTANCE_ARGS=--list` names them).
4. Push `develop`, then tag `vX.Y.Z` and push the tag. The hook blocks either
   push when an acceptance scenario fails, and the tag when one is skipped.
5. Publish the notes; a published release cannot be changed:
   `python3 scripts/release-notes.py vX.Y.Z > .build/notes.md`, then
   `gh release create vX.Y.Z --title "trazo vX.Y.Z" --notes-file .build/notes.md`.
6. `git push origin "vX.Y.Z^{commit}:main"`. From here users get it.

For a fix that cannot wait for `develop`: branch from `main`, make the fix and
the release commit there, push that branch in step 4 instead of `develop`, and
merge `main` into `develop` at the end, so the next release can still move
`main` forward.
