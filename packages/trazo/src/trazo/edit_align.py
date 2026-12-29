"""Sequence alignment for word-level and line-level 3-way merges."""

from __future__ import annotations

import re
from collections import Counter
from difflib import SequenceMatcher

WORD_RE = re.compile(r"\\[^\s]|\w+|[*~`$]+|[^\w\s]")
LINE_RE = re.compile(r"[^\r\n]*\S[^\r\n]*")

_DP3_LIMIT = 20_000
_LINE_DP3_LIMIT = 4_096
_LINE_DP2_LIMIT = 2_500
_REGION_WORDS = 3_000
_ANCHOR_RUN = 3
_TRIPLE_UNIT = 1 << 20
_MATCH_UNIT = 1 << 40
_LINE_EXACT = 1 << 30
_LINE_TRIPLE_EXACT = 1 << 22
_LINE_TRIPLE_FUZZY = 1 << 10

Pairs = list[tuple[int, int]]
Bag = tuple[int, Counter[str]]
Group = tuple[int, int, int, int]


def is_word(token: str) -> bool:
    return token[0].isalnum() or token[0] in "_\\"


def split_tokens(text: str, pattern: re.Pattern[str]) -> tuple[list[str], list[str]]:
    items: list[str] = []
    seps: list[str] = []
    at = 0
    for match in pattern.finditer(text):
        seps.append(text[at : match.start()])
        items.append(match.group(0))
        at = match.end()
    seps.append(text[at:])
    return items, seps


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


def _word_scores(base: list[str], sb: list[str], other: list[str], so: list[str]) -> list[list[int]]:
    return [
        [
            ((3 if is_word(w) else 1) * _MATCH_UNIT + _context(base, sb, i, other, so, j))
            if w == ow
            else 0
            for j, ow in enumerate(other)
        ]
        for i, w in enumerate(base)
    ]


def align_words_fast(a: list[str], b: list[str]) -> Pairs:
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


def _align_3d_words(
    wb: list[str],
    sb: list[str],
    wo: list[str],
    so: list[str],
    wt: list[str],
    st: list[str],
) -> tuple[Pairs, Pairs]:
    nb, no, nt = len(wb), len(wo), len(wt)
    pre, suf = trim_three(wb, wo, wt)
    mb, msb = wb[pre : nb - suf], sb[pre : nb - suf + 1]
    mo, mso = wo[pre : no - suf], so[pre : no - suf + 1]
    mt, mst = wt[pre : nt - suf], st[pre : nt - suf + 1]
    tb_row = [_TRIPLE_UNIT if is_word(w) else 2 for w in mb]
    mid_bo, mid_bt = dp_3d(_word_scores(mb, msb, mo, mso), _word_scores(mb, msb, mt, mst), tb_row)
    return _wrap(nb, no, nt, pre, suf, mid_bo, mid_bt)


def align_three_words(
    wb: list[str],
    sb: list[str],
    wo: list[str],
    so: list[str],
    wt: list[str],
    st: list[str],
) -> tuple[Pairs, Pairs]:
    """Align word tokens of `before` against `ours` and `theirs`."""
    nb, no, nt = len(wb), len(wo), len(wt)
    pre, suf = trim_three(wb, wo, wt)
    if (nb - pre - suf + 1) * (no - pre - suf + 1) * (nt - pre - suf + 1) <= _DP3_LIMIT:
        return _align_3d_words(wb, sb, wo, so, wt, st)
    bo_map = dict(align_words_fast(wb, wo))
    bt_map = dict(align_words_fast(wb, wt))
    triples = [(i, bo_map[i], bt_map[i]) for i in range(nb) if i in bo_map and i in bt_map]
    anchors: list[tuple[int, int, int, int]] = []
    idx = 0
    while idx < len(triples):
        start = idx
        while idx + 1 < len(triples) and all(triples[idx + 1][d] == triples[idx][d] + 1 for d in range(3)):
            idx += 1
        if idx - start + 1 >= _ANCHOR_RUN:
            anchors.append((*triples[start], idx - start + 1))
        idx += 1
    f_bo: Pairs = []
    f_bt: Pairs = []
    bi = oi = ti = 0
    for ai, aj, ak, length in [*anchors, (nb, no, nt, 0)]:
        if (ai - bi + 1) * (aj - oi + 1) * (ak - ti + 1) <= _DP3_LIMIT:
            w_bo, w_bt = _align_3d_words(
                wb[bi:ai],
                sb[bi : ai + 1],
                wo[oi:aj],
                so[oi : aj + 1],
                wt[ti:ak],
                st[ti : ak + 1],
            )
            f_bo.extend((bi + x, oi + y) for x, y in w_bo)
            f_bt.extend((bi + x, ti + z) for x, z in w_bt)
        else:
            f_bo.extend((i, j) for i in range(bi, ai) if i in bo_map and oi <= (j := bo_map[i]) < aj)
            f_bt.extend((i, k) for i in range(bi, ai) if i in bt_map and ti <= (k := bt_map[i]) < ak)
        f_bo.extend((ai + off, aj + off) for off in range(length))
        f_bt.extend((ai + off, ak + off) for off in range(length))
        bi, oi, ti = ai + length, aj + length, ak + length
    return f_bo, f_bt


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
    if dice < 0.5 and not (low >= 2 and common == low):
        return 0
    return int(dice * 1000) << 12


def _align_lines_fast(la: list[str], ba: list[Bag], lb: list[str], bb: list[Bag]) -> Pairs:
    out: Pairs = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, la, lb, autojunk=False).get_opcodes():
        if tag == "equal":
            out.extend((i1 + k, j1 + k) for k in range(i2 - i1))
            continue
        na, nb = i2 - i1, j2 - j1
        if not na or not nb:
            continue
        if na == nb and na * nb > _LINE_DP2_LIMIT:
            out.extend(
                (i1 + k, j1 + k)
                for k in range(na)
                if line_score(la[i1 + k], ba[i1 + k], lb[j1 + k], bb[j1 + k])
            )
        elif na * nb <= _LINE_DP2_LIMIT:
            scores = [[line_score(la[i], ba[i], lb[j], bb[j]) for j in range(j1, j2)] for i in range(i1, i2)]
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
    nb, no, nt = len(lb), len(lo), len(lt)
    pre, suf = trim_three(lb, lo, lt)
    if (nb - pre - suf + 1) * (no - pre - suf + 1) * (nt - pre - suf + 1) <= _LINE_DP3_LIMIT:
        mb, mbb = lb[pre : nb - suf], bb[pre : nb - suf]
        mo, mbo = lo[pre : no - suf], bo_b[pre : no - suf]
        mt, mbt = lt[pre : nt - suf], bt_b[pre : nt - suf]
        sc_o = [[line_score(mb[i], mbb[i], mo[j], mbo[j]) for j in range(len(mo))] for i in range(len(mb))]
        sc_t = [[line_score(mb[i], mbb[i], mt[k], mbt[k]) for k in range(len(mt))] for i in range(len(mb))]
        mid_bo, mid_bt = dp_3d(sc_o, sc_t, [_LINE_TRIPLE_FUZZY] * len(mb), _LINE_EXACT, _LINE_TRIPLE_EXACT)
        return _wrap(nb, no, nt, pre, suf, mid_bo, mid_bt)
    return _align_lines_fast(lb, bb, lo, bo_b), _align_lines_fast(lb, bb, lt, bt_b)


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
    for p, q in align_words_fast([word for word, _ in a_words], [word for word, _ in b_words]):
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
    if a1 - a0 == 1 and b1 - b0 == 1 and hits.get((a0, b0), 0) >= 2:
        if hits[(a0, b0)] * 3 >= max(len(wa_list[a0]), len(wb_list[b0])):
            edges.add((a0, b0))
    edges.update((i, k) for i, k in pair_set if a0 <= i < a1 and b0 <= k < b1)
    edges.update(pending_edges)
    merged: list[Group] = []
    for i, k in sorted(edges):
        group = (i, i + 1, k, k + 1)
        while merged and (group[0] < merged[-1][1] or group[2] < merged[-1][3]):
            a, a_end, b, b_end = merged.pop()
            group = (min(a, group[0]), max(a_end, group[1]), min(b, group[2]), max(b_end, group[3]))
        merged.append(group)
    return merged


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
