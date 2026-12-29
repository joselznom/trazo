"""An author's save, merged into the reviewed text."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from .edit_align import (
    LINE_RE,
    WORD_RE,
    Group,
    Pairs,
    Range,
    align_lines,
    align_three_words,
    chunks,
    closed,
    group_lines,
    is_word,
    line_bag,
    line_words,
    split_tokens,
)

Tokens = tuple[list[str], list[str]]

_CLOSING = frozenset(")]},.;:!?%")
_PAIRED = frozenset("*~`$\"'")


@dataclass(frozen=True)
class _Span:
    """Text of the result and the items it stands for in each of the three texts."""
    text: str
    b: Range
    o: Range | None
    t: Range | None

    @property
    def kept(self) -> bool:
        return self.b[0] < self.b[1]


def _norm(sep: str) -> str:
    return sep.replace("\r\n", "\n")


def _rank(sep: str) -> tuple[int, int]:
    return sep.count("\n"), len(sep)


def _gaps(groups: list[Group], nb: int, nx: int) -> list[Group]:
    out: list[Group] = []
    pb = px = 0
    for b0, b1, x0, x1 in [*groups, (nb, nb, nx, nx)]:
        if pb < b0 or px < x0:
            out.append((pb, b0, px, x0))
        pb, px = b1, x1
    return out


def _one_by_one(gaps: list[Group]) -> list[Group]:
    """A replacement by as many lines is one replacement for each line."""
    out: list[Group] = []
    for b0, b1, x0, x1 in gaps:
        if b1 - b0 == x1 - x0:
            out.extend((b0 + k, b0 + k + 1, x0 + k, x0 + k + 1) for k in range(b1 - b0))
        else:
            out.append((b0, b1, x0, x1))
    return out


def _unmatched(nb: int, ours: list[str], theirs: list[str], o_groups: list[Group], t_groups: list[Group], inline: bool) -> list[_Span]:
    t_gaps = _gaps(t_groups, nb, len(theirs))
    added = {b0: (t0, t1) for b0, b1, t0, t1 in t_gaps if b0 == b1}
    spans: list[_Span] = []
    for b0, b1, o0, o1 in _gaps(o_groups, nb, len(ours)) if inline else _one_by_one(_gaps(o_groups, nb, len(ours))):
        if b0 == b1:
            t0, t1 = added.get(b0, (0, 0))
            if ours[o0:o1] == theirs[t0:t1]:
                del added[b0]
                spans.extend(_Span(ours[o0 + k], (b0, b1), (o0 + k, o0 + k + 1), (t0 + k, t0 + k + 1)) for k in range(o1 - o0))
                continue
        elif any(g0 <= b0 and b1 <= g1 for g0, g1, _, _ in t_gaps):
            continue
        elif inline and o0 < o1 and any(g0 < g1 and t0 < t1 and g0 < b1 and b0 < g1 for g0, g1, t0, t1 in t_gaps):
            spans.extend(_Span(theirs[t0], (g0, g1), None, (t0, t1)) for g0, g1, t0, t1 in t_groups if b0 <= g0 < b1)
            continue
        spans.extend(_Span(ours[j], (b0, b1), (j, j + 1), None) for j in range(o0, o1))
    for b0, b1, t0, t1 in t_gaps:
        if b0 < b1 or b0 in added:
            spans.extend(_Span(theirs[k], (b0, b1), None, (k, k + 1)) for k in range(t0, t1))
    return spans


def _edge(at_o: bool, at_t: bool, changed: bool, so: str, st: str) -> str:
    return st if changed or (at_t and not at_o) else so


def _join_spans(spans: list[_Span], sb: list[str], so: list[str], st: list[str], inline: bool) -> str:
    if not spans:
        if len(so) == 1 and _norm(sb[0]) == _norm(st[0]) and _norm(sb[-1]) == _norm(st[-1]):
            return so[0]
        return st[0] if len(st) == 1 else ""
    spans = sorted(spans, key=lambda span: span.b)
    seps: list[str] = []
    closes: list[bool] = []
    shut = False

    def pick(between: list[str], cur: _Span) -> str:
        return _pick_word_sep(between, shut, cur.text) if inline else _pick_line_sep(between)

    def between(seps: list[str], left: Range, right: Range, cur: _Span) -> str:
        return pick(seps[left[1] : right[0] + 1], cur)

    def across(prev: _Span, cur: _Span) -> str:
        left = so[prev.o[1]] if prev.o else st[prev.t[1]] if prev.t else ""
        right = so[cur.o[0]] if cur.o else st[cur.t[0]] if cur.t else ""
        if inline and not prev.kept and prev.b == cur.b and not ("\n" in left and "\n" in right):
            return pick([s if "\n" not in s else " " for s in (left, right)], cur)
        ends = prev.o[1] == len(so) - 1 if prev.o else prev.t is not None and prev.t[1] == len(st) - 1
        starts = cur.o[0] == 0 if cur.o else cur.t is not None and cur.t[0] == 0
        left = left or (right if ends else "")
        right = right or (left if starts else "")
        return pick([left, right], cur)

    for prev, cur in zip(spans, spans[1:]):
        shut = _closes(prev.text, shut, bool(seps) and seps[-1] == "")
        closes.append(shut)
        in_ours = between(so, prev.o, cur.o, cur) if prev.o and cur.o else None
        in_theirs = between(st, prev.t, cur.t, cur) if prev.t and cur.t else None
        if in_ours is None and in_theirs is None:
            seps.append(across(prev, cur))
        elif in_theirs is None or (
            in_ours is not None and prev.kept and cur.kept and _norm(between(sb, prev.b, cur.b, cur)) == _norm(in_theirs)
        ):
            seps.append(in_ours or "")
        else:
            seps.append(in_theirs)

    saved = [i for i, span in enumerate(spans) if span.t]
    for p, q in zip(saved, saved[1:]):
        left, right = spans[p], spans[q]
        if q - p > 1 and left.kept and right.kept and left.t and right.t:
            shut = closes[p]
            was = between(sb, left.b, right.b, right)
            now = between(st, left.t, right.t, right)
            breaks = now.count("\n")
            if breaks > was.count("\n") and all(sep.count("\n") < breaks for sep in seps[p:q]):
                seps[q - 1] = now
            elif breaks < was.count("\n"):
                seps[p:q] = [now if sep.count("\n") > breaks else sep for sep in seps[p:q]]

    nb, no, nt = len(sb) - 1, len(so) - 1, len(st) - 1
    first, last = spans[0], spans[-1]
    lead, tail = (
        _edge(at_o, at_t, bool(nb and nt) and _norm(sb[at]) != _norm(st[at]), so[at], st[at])
        for at, at_o, at_t in (
            (0, bool(first.o and first.o[0] == 0), bool(first.t and first.t[0] == 0)),
            (-1, bool(last.o and last.o[1] == no), bool(last.t and last.t[1] == nt)),
        )
    )
    return "".join([lead, first.text, *(sep + cur.text for sep, cur in zip(seps, spans[1:])), tail])


def _closes(mark: str, after_closed: bool, attached: bool) -> bool:
    """Whether a space may follow a word or mark: not after an opening one."""
    return is_word(mark) or mark in _CLOSING or (mark[0] in _PAIRED and after_closed and attached)


def _pick_word_sep(seps: list[str], shut: bool, right: str) -> str:
    if len(seps) == 1:
        return seps[0]
    newlines = [s for s in seps if "\n" in s]
    if newlines:
        return max(newlines, key=_rank)
    if (not shut and seps[0] == "") or (not is_word(right) and right not in "([{" and seps[-1] == ""):
        return ""
    return next((s for s in seps if s), "")


def _pick_line_sep(seps: list[str]) -> str:
    return max(seps, key=_rank) or "\n"


def _without_marks_of_new_words(bt: Pairs, reviewed: set[int], before: Tokens, theirs: Tokens) -> Pairs:
    """`bt` without the marks and letters of a pending word that the author's word replaced and still has."""
    wb, (wt, st) = before[0], theirs
    added = {
        i for a, b in chunks(*before) if not any(k in reviewed and is_word(wb[k]) for k in range(a, b)) for i in range(a, b)
    } - reviewed
    from_before = {k: i for i, k in bt}
    out: Pairs = []
    for start, end in _math_and_code_whole(wt, chunks(wt, st)):
        kept = [(from_before[k], k) for k in range(start, end) if k in from_before]
        words = [k for k in range(start, end) if is_word(wt[k])]
        authored = any(k not in from_before for k in words) and not any(from_before.get(k) in reviewed for k in words)
        if authored and closed(wt[start:end]):
            kept = [(i, k) for i, k in kept if i not in added]
        out += kept
    return out


def _math_and_code_whole(tokens: list[str], runs: list[Range]) -> list[Range]:
    out: list[Range] = []
    inside = False
    for start, end in runs:
        if inside:
            start = out.pop()[0]
        out.append((start, end))
        inside = sum(token[0] in "$`" for token in tokens[start:end]) % 2 == 1
    return out


def _merge_inline(before: str, ours: str, theirs: str) -> str:
    """Word-level 3-way merge for a single line or a joined/split line group."""
    if before == theirs or ours == theirs:
        return ours
    if before == ours:
        return theirs
    wb, sb = split_tokens(before, WORD_RE)
    wo, so = split_tokens(ours, WORD_RE)
    wt, st = split_tokens(theirs, WORD_RE)
    bo, bt = align_three_words(wb, sb, wo, so, wt, st)
    bt = _without_marks_of_new_words(bt, {i for i, _ in bo}, (wb, sb), (wt, st))
    bt_map = dict(bt)
    spans = [
        _Span(wb[i], (i, i + 1), (j, j + 1), (bt_map[i], bt_map[i] + 1)) for i, j in bo if i in bt_map
    ]
    spans += _unmatched(len(wb), wo, wt, [(i, i + 1, j, j + 1) for i, j in bo], [(i, i + 1, k, k + 1) for i, k in bt], inline=True)
    return _join_spans(spans, sb, so, st, inline=True)


def _sub(lines: list[str], seps: list[str], a: int, b: int) -> str:
    return "".join(lines[i] + (seps[i + 1] if i + 1 < b else "") for i in range(a, b))


def _combine_groups(o_groups: list[Group], t_groups: list[Group]) -> list[tuple[Range, Range | None, Range | None]]:
    """Combine `before<->ours` and `before<->theirs` line groups that overlap on `before`."""
    runs: list[tuple[Range, Range | None, Range | None]] = []
    for b0, b1, x0, x1, is_theirs in sorted([(*g, False) for g in o_groups] + [(*g, True) for g in t_groups]):
        b, o, t = runs.pop() if runs and b0 < runs[-1][0][1] else ((b0, b1), None, None)
        if is_theirs:
            t = (t[0] if t else x0, x1)
        else:
            o = (o[0] if o else x0, x1)
        runs.append(((b[0], max(b[1], b1)), o, t))
    return runs


def _merge_lines(before: str, ours: str, theirs: str) -> str:
    lb, gb = split_tokens(before, LINE_RE)
    lo, go = split_tokens(ours, LINE_RE)
    lt, gt = split_tokens(theirs, LINE_RE)
    if len(lb) == len(lo) == len(lt) == 1:
        return _merge_inline(before, ours, theirs)

    wb, wo, wt = ([line_words(x) for x in lines] for lines in (lb, lo, lt))
    bb, bo_b, bt_b = ([line_bag(w) for w in words] for words in (wb, wo, wt))
    bo, bt = align_lines(lb, bb, lo, bo_b, lt, bt_b)
    bo_groups = group_lines(lb, wb, lo, wo, bo)
    seen_before = Counter(word for words in wb for word in words)
    seen_after = Counter(word for words in wt for word in words)
    pending_words = {i: {word for word in words if seen_before[word] == seen_after[word] == 1} for i, words in enumerate(wb)}
    for ob0, ob1, oo0, oo1 in bo_groups:
        o_bag = Counter(word for words in wo[oo0:oo1] for word in words)
        for i in range(ob0, ob1):
            pending_words[i] = set(Counter(wb[i]) - o_bag)
    bt_groups = group_lines(lb, wb, lt, wt, bt, pending_words)

    runs = _combine_groups(bo_groups, bt_groups)
    spans: list[_Span] = []
    for b, o, t in runs:
        if t:
            merged = _merge_inline(_sub(lb, gb, *b), _sub(lo, go, *o) if o else "", _sub(lt, gt, *t))
            if merged:
                spans.append(_Span(merged, b, o, t))
    spans += _unmatched(len(lb), lo, lt, [(*b, *o) for b, o, _ in runs if o], [(*b, *t) for b, _, t in runs if t], inline=False)
    return _join_spans(spans, gb, go, gt, inline=False)


def merge(before: str, ours: str, theirs: str) -> str:
    """`ours` with the changes from `before` to `theirs`. Where both changed
    the same words, `theirs` wins; where `ours` only lacks text (a pending
    insertion) and `theirs` changed part of it, only that part is taken."""
    if before == theirs or ours == theirs:
        return ours
    if before == ours:
        return theirs
    return _merge_lines(before, ours, theirs)
