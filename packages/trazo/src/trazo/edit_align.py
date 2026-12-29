"""Sequence alignment for word-level and line-level 3-way merges."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from difflib import SequenceMatcher
from itertools import pairwise
from math import prod

from .edit_tokens import PUNCTUATION, WORD_RE, closed, is_word, partners, pieces, shape, without_punctuation

_DP3_LIMIT = 20_000
_LINE_DP3_LIMIT = 4_096
_LINE_DP2_LIMIT = 2_500
_LINE_BAND = 8
_REGION_WORDS = 3_000
_ANCHOR_RUN = 3
_TRIPLE_UNIT = 1 << 20
_MATCH_UNIT = 1 << 40
_SAME_PIECE = 32
_PIECE = 64
_LINE_EXACT = 1 << 30
_LINE_TRIPLE_EXACT = 1 << 22
_LINE_TRIPLE_FUZZY = 1 << 10

Pairs = list[tuple[int, int]]
Bag = tuple[int, Counter[str]]
Group = tuple[int, int, int, int]


def _cells(*sizes: int) -> int:
    return prod(size + 1 for size in sizes)


def trim_three(a: list[str], b: list[str], c: list[str]) -> tuple[int, int]:
    na, nb, nc = len(a), len(b), len(c)
    pre = suf = 0
    while pre < na and pre < nb and pre < nc and a[pre] == b[pre] == c[pre]:
        pre += 1
    while (
        pre + suf < na
        and pre + suf < nb
        and pre + suf < nc
        and a[na - 1 - suf] == b[nb - 1 - suf] == c[nc - 1 - suf]
    ):
        suf += 1
    return max(0, pre - 1), max(0, suf - 1)


def _wrap(
    nb: int,
    no: int,
    nt: int,
    pre: int,
    suf: int,
    mid_bo: Pairs,
    mid_bt: Pairs,
) -> tuple[Pairs, Pairs]:
    bo = (
        [(x, x) for x in range(pre)]
        + [(pre + x, pre + y) for x, y in mid_bo]
        + [(nb - suf + x, no - suf + x) for x in range(suf)]
    )
    bt = (
        [(x, x) for x in range(pre)]
        + [(pre + x, pre + z) for x, z in mid_bt]
        + [(nb - suf + x, nt - suf + x) for x in range(suf)]
    )
    return bo, bt


def dp_2d(scores: list[list[int]]) -> Pairs:
    n = len(scores)
    m = len(scores[0]) if scores else 0
    width = m + 1
    dp = [0] * ((n + 1) * width)
    for i in range(n - 1, -1, -1):
        row = i * width
        nxt = (i + 1) * width
        si = scores[i]
        for j in range(m - 1, -1, -1):
            best = max(dp[nxt + j], dp[row + j + 1])
            sc = si[j]
            if sc and (cand := dp[nxt + j + 1] + sc) > best:
                best = cand
            dp[row + j] = best
    out: Pairs = []
    i = j = 0
    while i < n and j < m:
        cur = dp[i * width + j]
        sc = scores[i][j]
        if sc and cur == dp[(i + 1) * width + j + 1] + sc:
            out.append((i, j))
            i += 1
            j += 1
        elif cur == dp[(i + 1) * width + j]:
            i += 1
        else:
            j += 1
    return out


def dp_3d(
    sc_o: list[list[int]],
    sc_t: list[list[int]],
    tb_row: list[int],
    exact: int = 0,
    exact_tb: int = 0,
) -> tuple[Pairs, Pairs]:
    lnb = len(sc_o)
    lno = len(sc_o[0]) if sc_o else 0
    lnt = len(sc_t[0]) if sc_t else 0
    sj = lnt + 1
    si = (lno + 1) * sj
    dp = [0] * ((lnb + 1) * si)
    for i in range(lnb - 1, -1, -1):
        bi, ni = i * si, (i + 1) * si
        so_i, st_i, tb_i = sc_o[i], sc_t[i], tb_row[i]
        for j in range(lno, -1, -1):
            so = so_i[j] if j < lno else 0
            r, rni = bi + j * sj, ni + j * sj
            rnj, rninj = r + sj, rni + sj
            for k in range(lnt, -1, -1):
                best = dp[rni + k]
                if j < lno and dp[rnj + k] > best:
                    best = dp[rnj + k]
                if k < lnt and dp[r + k + 1] > best:
                    best = dp[r + k + 1]
                if so and (cand := dp[rninj + k] + so) > best:
                    best = cand
                if k < lnt and (st := st_i[k]):
                    if (cand := dp[rni + k + 1] + st) > best:
                        best = cand
                    if so:
                        tb = exact_tb if exact and so == exact and st == exact else tb_i
                        if (cand := dp[rninj + k + 1] + so + st + tb) > best:
                            best = cand
                dp[r + k] = best
    bo: Pairs = []
    bt: Pairs = []
    i = j = k = 0
    while i < lnb or j < lno or k < lnt:
        idx = i * si + j * sj + k
        cur = dp[idx]
        if i < lnb:
            so = sc_o[i][j] if j < lno else 0
            st = sc_t[i][k] if k < lnt else 0
            tb = exact_tb if exact and so == exact and st == exact else tb_row[i]
            if so and st and cur == dp[idx + si + sj + 1] + so + st + tb:
                bo.append((i, j))
                bt.append((i, k))
                i += 1
                j += 1
                k += 1
                continue
            if so and cur == dp[idx + si + sj] + so:
                bo.append((i, j))
                i += 1
                j += 1
                continue
            if st and cur == dp[idx + si + 1] + st:
                bt.append((i, k))
                i += 1
                k += 1
                continue
            if cur == dp[idx + si]:
                i += 1
                continue
        if j < lno and cur == dp[idx + sj]:
            j += 1
        else:
            k += 1
    return bo, bt


def _context(wa: list[str], sa: list[str], i: int, wb: list[str], sb: list[str], j: int) -> int:
    score = (
        ((sa[i] == "") == (sb[j] == ""))
        + ((sa[i + 1] == "") == (sb[j + 1] == ""))
        + (sa[i] == sb[j])
        + (sa[i + 1] == sb[j + 1])
    )
    if i > 0 and j > 0 and wa[i - 1] == wb[j - 1]:
        score += 8 if sa[i] == "" and sb[j] == "" else 1
    if i + 1 < len(wa) and j + 1 < len(wb) and wa[i + 1] == wb[j + 1]:
        score += 8 if sa[i + 1] == "" and sb[j + 1] == "" else 1
    return score


def _worth(piece: list[str], other: list[str], alike: bool) -> int:
    """What a match between two pieces is worth: all of them no more than one word if few words are the same,
    and nothing between two different things, like a citation and a link."""
    words, other_words = (Counter(filter(is_word, tokens)) for tokens in (piece, other))
    if words == other_words or (words & other_words).total() * 4 > words.total() + other_words.total():
        return _PIECE
    return max(1, _PIECE // max(len(piece), len(other))) if alike else 0


def _word_scores(base: list[str], sb: list[str], other: list[str], so: list[str]) -> list[list[int]]:
    scores = [[0] * len(other) for _ in base]
    pairs, other_pairs = partners(base, sb), partners(other, so)
    whole = [(span, shape(base, pairs, span) if closed(pairs, span) else []) for span in pieces(base, sb, pairs)]
    other_whole = [(span, shape(other, other_pairs, span) if closed(other_pairs, span) else []) for span in pieces(other, so, other_pairs)]
    texts, other_texts = ([without_punctuation(words[x:y]) for (x, y), _ in spans] for words, spans in ((base, whole), (other, other_whole)))
    counts, other_counts = Counter(texts), Counter(other_texts)
    unchanged = {text for text, count in counts.items() if other_counts[text] == count}
    for ((a0, a1), marks), text in zip(whole, texts):
        for ((b0, b1), other_marks), other_text in zip(other_whole, other_texts):
            if set(base[a0:a1]).isdisjoint(other[b0:b1]):
                continue
            same_words = Counter(filter(is_word, text)) == Counter(filter(is_word, other_text))
            apart = bool(marks and other_marks) and not same_words and (text in unchanged or other_text in unchanged)
            if not (worth := _worth(base[a0:a1], other[b0:b1], not marks or not other_marks or marks == other_marks)):
                continue
            shared = any(is_word(word) for word in {*base[a0:a1]} & {*other[b0:b1]})
            same = _SAME_PIECE * (base[a0:a1] == other[b0:b1])
            for i in range(a0, a1):
                value = 3 * worth if is_word(base[i]) else worth
                for j in range(b0, b1):
                    alike = shared or ((i - a0 == j - b0 or a1 - i == b1 - j) and (i in pairs) == (j in other_pairs))
                    if base[i] == other[j] and alike and not (apart and base[i] not in PUNCTUATION):
                        scores[i][j] = value * _MATCH_UNIT + _context(base, sb, i, other, so, j) + same
    return scores


def align_fast(a: list[str], b: list[str]) -> Pairs:
    n, m = len(a), len(b)
    pre = suf = 0
    while pre < n and pre < m and a[pre] == b[pre]:
        pre += 1
    while pre + suf < n and pre + suf < m and a[n - 1 - suf] == b[m - 1 - suf]:
        suf += 1
    out = [(i, i) for i in range(pre)]
    matcher = SequenceMatcher(None, a[pre : n - suf], b[pre : m - suf], autojunk=False)
    for a0, b0, size in matcher.get_matching_blocks():
        out.extend((pre + a0 + k, pre + b0 + k) for k in range(size))
    out.extend((n - suf + k, m - suf + k) for k in range(suf))
    return out


def _same_ends(wb: list[str], sb: list[str], wo: list[str], wt: list[str]) -> tuple[int, int]:
    """How many items at the start and the end are the same in the three texts, in whole pieces."""
    pre, suf = trim_three(wb, wo, wt)
    starts = [*(start for start, _ in pieces(wb, sb, partners(wb, sb))), len(wb)]
    return max(start for start in starts if start <= pre or start == 0), len(wb) - min(start for start in starts if start >= len(wb) - suf)


def _align_3d_words(
    wb: list[str],
    sb: list[str],
    wo: list[str],
    so: list[str],
    wt: list[str],
    st: list[str],
) -> tuple[Pairs, Pairs]:
    nb, no, nt = len(wb), len(wo), len(wt)
    pre, suf = _same_ends(wb, sb, wo, wt)
    mb, msb = wb[pre : nb - suf], sb[pre : nb - suf + 1]
    mo, mso = wo[pre : no - suf], so[pre : no - suf + 1]
    mt, mst = wt[pre : nt - suf], st[pre : nt - suf + 1]
    tb_row = [_TRIPLE_UNIT if is_word(w) else 2 for w in mb]
    mid_bo, mid_bt = dp_3d(_word_scores(mb, msb, mo, mso), _word_scores(mb, msb, mt, mst), tb_row)
    return _wrap(nb, no, nt, pre, suf, mid_bo, mid_bt)


def _regions(b: list[str], o: list[str], t: list[str]) -> Iterator[tuple[slice, slice, slice]]:
    """Cut the three texts at the items they share: found once in each, or in a run."""
    once = [{item for item, count in Counter(items).items() if count == 1} for items in (b, o, t)]
    unique = once[0] & once[1] & once[2]
    runs: list[list[tuple[int, int, int]]] = []
    in_theirs = dict(align_fast(b, t))
    for i, j in align_fast(b, o):
        if (k := in_theirs.get(i)) is None:
            continue
        if runs and runs[-1][-1] == (i - 1, j - 1, k - 1):
            runs[-1].append((i, j, k))
        else:
            runs.append([(i, j, k)])
    bi = oi = ti = 0
    for i, j, k in (at for run in runs for at in run if len(run) >= _ANCHOR_RUN or b[at[0]] in unique):
        yield slice(bi, i), slice(oi, j), slice(ti, k)
        yield slice(i, i + 1), slice(j, j + 1), slice(k, k + 1)
        bi, oi, ti = i + 1, j + 1, k + 1
    yield slice(bi, len(b)), slice(oi, len(o)), slice(ti, len(t))


def _shifted(pairs: Pairs, i: int, j: int) -> Pairs:
    return [(i + x, j + y) for x, y in pairs]


def align_three_words(
    wb: list[str],
    sb: list[str],
    wo: list[str],
    so: list[str],
    wt: list[str],
    st: list[str],
) -> tuple[Pairs, Pairs]:
    """Align word tokens of `before` against `ours` and `theirs`."""
    texts = ((wb, sb), (wo, so), (wt, st))
    same = sum(_same_ends(wb, sb, wo, wt))
    if _cells(len(wb) - same, len(wo) - same, len(wt) - same) <= _DP3_LIMIT:
        return _align_3d_words(wb, sb, wo, so, wt, st)
    cuts = [[a for a, _ in pieces(*text, partners(*text))] + [len(text[0])] for text in texts]
    b, o, t = (["".join(words[x:y]) for x, y in pairwise(cut)] for (words, _), cut in zip(texts, cuts))
    bo: Pairs = []
    bt: Pairs = []
    for region in _regions(b, o, t):
        (b0, b1), (o0, o1), (t0, t1) = ((cut[part.start], cut[part.stop]) for cut, part in zip(cuts, region))
        mb, mo, mt = wb[b0:b1], wo[o0:o1], wt[t0:t1]
        if _cells(len(mb), len(mo), len(mt)) <= _DP3_LIMIT:
            mid_bo, mid_bt = _align_3d_words(mb, sb[b0 : b1 + 1], mo, so[o0 : o1 + 1], mt, st[t0 : t1 + 1])
        else:
            mid_bo, mid_bt = align_fast(mb, mo), align_fast(mb, mt)
        bo += _shifted(mid_bo, b0, o0)
        bt += _shifted(mid_bt, b0, t0)
    return bo, bt


def line_words(line: str) -> list[str]:
    return [w for w in WORD_RE.findall(line) if is_word(w)]


def line_bag(words: list[str]) -> Bag:
    return len(words), Counter(words)


def line_score(la: str, ba: Bag, lb: str, bb: Bag) -> int:
    if la == lb:
        return _LINE_EXACT
    na, ca = ba
    nb, cb = bb
    common = sum((ca & cb).values())
    low = min(na, nb)
    if not common:
        return 0
    dice = (2 * common) / (na + nb)
    if dice < 0.4 and not (low >= 2 and common == low):
        return 0
    return int(dice * 1000) << 12


def _with_a_rare_word(a: list[Bag], b: list[Bag]) -> set[tuple[int, int]]:
    found: tuple[dict[str, list[int]], dict[str, list[int]]] = ({}, {})
    for lines, bags in zip(found, (a, b)):
        for at, (_, words) in enumerate(bags):
            for word in words:
                lines.setdefault(word, []).append(at)
    return {
        (x, y)
        for word in found[0].keys() & found[1].keys()
        if len(found[0][word]) == len(found[1][word]) == 1
        for x, y in zip(found[0][word], found[1][word])
    }


def _align_lines_fast(la: list[str], ba: list[Bag], lb: list[str], bb: list[Bag]) -> Pairs:
    out: Pairs = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, la, lb, autojunk=False).get_opcodes():
        if tag == "equal":
            out.extend((i1 + k, j1 + k) for k in range(i2 - i1))
            continue
        na, nb = i2 - i1, j2 - j1
        if not na or not nb:
            continue
        near = max(_LINE_BAND, _LINE_DP2_LIMIT // max(na, nb))
        scores = [[0] * nb for _ in range(na)]
        beside = {(x, y) for x in range(na) for y in range(max(0, x * nb // na - near), min(nb, x * nb // na + near + 1))}
        for x, y in beside | _with_a_rare_word(ba[i1:i2], bb[j1:j2]):
            scores[x][y] = line_score(la[i1 + x], ba[i1 + x], lb[j1 + y], bb[j1 + y])
        out.extend((i1 + x, j1 + y) for x, y in dp_2d(scores))
    return out


def align_lines(
    lb: list[str],
    bb: list[Bag],
    lo: list[str],
    bo_b: list[Bag],
    lt: list[str],
    bt_b: list[Bag],
) -> tuple[Pairs, Pairs]:
    """Align content lines of `before` against `ours` and `theirs`."""
    bo: Pairs = []
    bt: Pairs = []
    for b, o, t in _regions(lb, lo, lt):
        before, ours, theirs = list(zip(lb[b], bb[b])), list(zip(lo[o], bo_b[o])), list(zip(lt[t], bt_b[t]))
        if _cells(len(before), len(ours), len(theirs)) <= _LINE_DP3_LIMIT:
            sc_o, sc_t = ([[line_score(*line, *other) for other in others] for line in before] for others in (ours, theirs))
            mid_bo, mid_bt = dp_3d(sc_o, sc_t, [_LINE_TRIPLE_FUZZY] * len(before), _LINE_EXACT, _LINE_TRIPLE_EXACT)
        else:
            mid_bo, mid_bt = _align_lines_fast(lb[b], bb[b], lo[o], bo_b[o]), _align_lines_fast(lb[b], bb[b], lt[t], bt_b[t])
        bo += _shifted(mid_bo, b.start, o.start)
        bt += _shifted(mid_bt, b.start, t.start)
    return bo, bt


def _group_region(
    wa_list: list[list[str]],
    wb_list: list[list[str]],
    a0: int,
    a1: int,
    b0: int,
    b1: int,
    pair_set: set[tuple[int, int]],
    pending_words: dict[int, set[str]] | None,
) -> list[Group]:
    a_words = [(word, i) for i in range(a0, a1) for word in wa_list[i]]
    b_words = [(word, k) for k in range(b0, b1) for word in wb_list[k]]
    if max(len(a_words), len(b_words)) > _REGION_WORDS:
        return [(i, i + 1, k, k + 1) for i, k in sorted(pair_set) if a0 <= i < a1 and b0 <= k < b1]

    hits: Counter[tuple[int, int]] = Counter()
    a_hit: Counter[int] = Counter()
    b_hit: Counter[int] = Counter()
    pending_edges: set[tuple[int, int]] = set()
    for p, q in align_fast([word for word, _ in a_words], [word for word, _ in b_words]):
        (word, i), (_, k) = a_words[p], b_words[q]
        hits[(i, k)] += 1
        a_hit[i] += 1
        b_hit[k] += 1
        if pending_words and word in pending_words.get(i, ()):
            pending_edges.add((i, k))

    edges = {
        (i, k)
        for (i, k), count in hits.items()
        if a_hit[i] * 2 >= len(wa_list[i])
        and b_hit[k] * 2 >= len(wb_list[k])
        and (count >= 2 or count * 2 >= min(len(wa_list[i]), len(wb_list[k])))
    }
    edges.update((i, k) for i, k in pair_set if a0 <= i < a1 and b0 <= k < b1)
    paired = {k: i for i, k in pair_set}
    edges.update((i, k) for i, k in pending_edges if a_hit[i] >= 2 or paired.get(k, i) == i)
    merged: list[Group] = []
    for i, k in sorted(edges):
        group = (i, i + 1, k, k + 1)
        while merged and (group[0] < merged[-1][1] or group[2] < merged[-1][3]):
            a, a_end, b, b_end = merged.pop()
            group = (min(a, group[0]), max(a_end, group[1]), min(b, group[2]), max(b_end, group[3]))
        merged.append(group)
    out: list[Group] = []
    pa, pb = a0, b0
    for group in [*merged, (a1, a1, b1, b1)]:
        if group[0] - pa == group[2] - pb:
            out += [
                (i, i + 1, k, k + 1)
                for i, k in zip(range(pa, group[0]), range(pb, group[2]))
                if hits[(i, k)] * 3 >= max(1, min(len(wa_list[i]), len(wb_list[k])))
            ]
        out.append(group)
        pa, pb = group[1], group[3]
    return out[:-1]


def group_lines(
    la: list[str],
    wa_list: list[list[str]],
    lb: list[str],
    wb_list: list[list[str]],
    pairs: Pairs,
    pending_words: dict[int, set[str]] | None = None,
) -> list[Group]:
    """Group corresponding lines across splits, joins and reflows between clear anchors."""
    na, nb = len(la), len(lb)
    barriers = [(a, b) for a, b in pairs if la[a] == lb[b]]
    pair_set = set(pairs)
    groups: list[Group] = []
    pa = pb = 0
    for a, b in [*barriers, (na, nb)]:
        if pa < a and pb < b:
            groups.extend(_group_region(wa_list, wb_list, pa, a, pb, b, pair_set, pending_words))
        if a < na:
            groups.append((a, a + 1, b, b + 1))
        pa, pb = a + 1, b + 1
    return groups
