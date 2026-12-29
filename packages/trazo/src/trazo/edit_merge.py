"""An author's save, merged into the reviewed text."""

import re

from .edit_diff import BLANK_LINE, TOKEN, changes

# before[start:end] became `text`; the last value says whether the author's save did it.
Hunk = tuple[int, int, str, bool]


class _Gap(str):
    """What separated words a merge leaves out from the text around them."""


def _kept(before: str, start: int, end: int, removed: list[Hunk]) -> list[str]:
    """before[start:end] with a _Gap for each part `removed` deletes."""
    out, at = [], start
    for b0, b1, _, _ in sorted(removed):
        if b1 <= at or b0 >= end:
            continue
        gone = before[max(at, b0):min(b1, end)]
        out += [before[at:max(at, b0)], _Gap("\n\n" if BLANK_LINE.search(gone) else "".join(re.findall(r"\s", gone)[:1]))]
        at = max(at, b1)
    return [*out, before[at:end]] if at < end else out


def _width(spacing: str) -> tuple[int, int]:
    return spacing.count("\n"), len(spacing)


def _joined(parts: list[str]) -> str:
    """The parts in order. Where a _Gap meets spacing that stays, the wider of the two is kept."""
    text, gap = "", ""
    for part in parts:
        if isinstance(part, _Gap):
            gap = max(gap, part, key=_width)
        elif part:
            words, spacing = text.rstrip(), part[:len(part) - len(part.lstrip())]
            widest = max(text[len(words):], gap, spacing, key=_width)
            text = (words and words + widest) + part[len(spacing):] if gap else text + part
            gap = ""
    return text


def _words(text: str) -> list[str]:
    return [token for token in TOKEN.findall(text) if not token.isspace()]


def _holds(text: str, part: str) -> bool:
    """Whether every word of `part` is in `text`, in order."""
    words = iter(_words(text))
    return all(word in words for word in _words(part))


def _beyond_pending(before: str, mine: list[Hunk], other: list[Hunk]) -> list[Hunk]:
    """`other` without the deletions that only took pending text. Which of two equal
    words a diff says was deleted is arbitrary, so this asks whether what the save left
    still holds the reviewed text, over each run of deletions in a paragraph."""
    runs: list[list[Hunk]] = [[]]
    for hunk in sorted(mine + other, key=lambda h: (h[0], h[1])):
        if hunk[2] or (runs[-1] and BLANK_LINE.search(before, runs[-1][-1][1], hunk[0])):
            runs.append([])
        if not hunk[2]:
            runs[-1].append(hunk)
    pending: list[Hunk] = []
    for run in runs:
        if all(h[3] for h in run):  # nothing pending there
            continue
        start, end = run[0][0], max(h[1] for h in run)
        reviewed, saved = ("".join(_kept(before, start, end, [h for h in run if h[3] is author])) for author in (False, True))
        if _holds(saved, reviewed):
            pending += run
    return [h for h in other if h not in pending]


def merge(before: str, ours: str, theirs: str) -> str:
    """`ours` with the changes from `before` to `theirs`. Where both changed
    the same words, `theirs` wins; where `ours` only lacks text (a pending
    insertion) and `theirs` changed part of it, only that part is taken."""
    # Exact: wider changes would overlap, and `theirs` would take what it did not touch.
    mine = [(b0, b1, ours[c0:c1], False) for b0, b1, c0, c1 in changes(before, ours, exact=True)]
    other = [(b0, b1, theirs[c0:c1], True) for b0, b1, c0, c1 in changes(before, theirs, exact=True)]
    other = _beyond_pending(before, mine, other)
    if not other:
        return ours
    pieces: list[str] = []
    at = 0
    hunks = sorted(mine + other, key=lambda h: (h[0], h[1]))
    i = 0
    while i < len(hunks):
        start, end, group = hunks[i][0], hunks[i][1], [hunks[i]]
        i += 1
        # Overlapping changes, or two insertions at one place, go together;
        # changes that only touch stay apart.
        while i < len(hunks) and (hunks[i][0] < end or hunks[i][0] == hunks[i][1] == group[-1][0] == group[-1][1]):
            end = max(end, hunks[i][1])
            group.append(hunks[i])
            i += 1
        theirs_part = [h for h in group if h[3]]
        removed = [h for h in group if not h[3]]
        side = theirs_part or removed
        dropped = removed if theirs_part and not any(h[2] for h in removed) else []
        pieces.append(before[at:start])
        cursor = start
        for b0, b1, text, _ in sorted(side, key=lambda h: (h[0], h[1])):
            pieces += [*_kept(before, cursor, b0, dropped), text]
            cursor = b1
        pieces += _kept(before, cursor, end, dropped)
        at = end
    return _joined([*pieces, before[at:]])
