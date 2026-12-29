"""What must hold for any two versions of a file under review, on random papers.

The seeds are fixed, so a failure repeats; it prints the texts that broke the rule.
"""

import random
import re
import unittest

import _support  # noqa: F401
from _random_prose import WORDS, sentence

from trazo import edit_diff
from trazo.edit_merge import merge

SEEDS = range(400)


def squeezed(text: str) -> list[str]:
    return [" ".join(p.split()) for p in re.split(r"\n\s*\n", text.replace("\r\n", "\n")) if p.strip()]


class Prose:
    """Paragraphs, and the ways an agent or the author changes them."""

    def __init__(self, seed: int) -> None:
        self.rng, self.made = random.Random(seed), 0
        self.paragraphs = [self.paragraph() for _ in range(self.rng.randint(1, 5))]

    def paragraph(self) -> str:
        self.made += 1
        return sentence(self.rng, f"tag{self.made}")

    def text(self, paragraphs: list[str]) -> str:
        return "\n\n".join(paragraphs) + "\n"

    def changed(self, paragraphs: list[str]) -> list[str]:
        out = list(paragraphs)
        for _ in range(self.rng.randint(1, 3)):
            at = self.rng.randrange(len(out))
            words = out[at].split(" ")
            spot = self.rng.randrange(len(words))
            kind = self.rng.choice(("replace", "insert", "delete", "add"))
            self.made += 1
            if kind == "add":
                out.insert(at + self.rng.randint(0, 1), self.paragraph())
                continue
            if kind == "delete" and len(words) > 1:
                del words[spot]
            else:
                words[spot:spot + (kind == "replace")] = [f"new{self.made}", f"more{self.made}"]
            out[at] = " ".join(words)
        return out


def _render_parts(parts: list[tuple[str, str]]) -> str:
    """Join `(sep_before, text)` parts, dropping empty parts while keeping the widest separator."""
    out: list[str] = []
    pending_sep = ""
    for sep, text in parts:
        if not text:
            if sep.count("\n") > pending_sep.count("\n"):
                pending_sep = sep
            continue
        if out:
            chosen = sep if sep.count("\n") >= pending_sep.count("\n") else pending_sep
            out.append(chosen)
        out.append(text)
        pending_sep = ""
    return "".join(out) + ("\n" if out else "")


def _build_tagged_case(seed: int) -> tuple[str, str, str, str]:
    """Build (before, ours, theirs, expected) from one list of tagged words and paragraphs."""
    rng = random.Random(seed)
    repeated = ("risk", "and", "ratio", "rate")
    counter = 0

    def fresh(prefix: str) -> str:
        nonlocal counter
        counter += 1
        return f"{prefix}{counter}"

    def make_inline_paragraph() -> tuple[str, str, str, str]:
        b_toks, o_toks, t_toks, e_toks = [], [], [], []
        slots = rng.randint(2, 4)
        for idx in range(slots):
            anchor = fresh("keep")
            for lst in (b_toks, o_toks, t_toks, e_toks):
                lst.append(anchor)
            kind = rng.choice((
                "bold_repeat",
                "math_pending",
                "author_del",
                "author_ins",
                "author_rep",
                "pending_ins_keep",
                "pending_ins_del",
                "pending_ins_rewrite",
                "pending_del",
                "pending_rep_keep",
                "pending_rep_rewrite",
            ))
            if kind == "bold_repeat":
                rev = [rng.choice(repeated) for _ in range(rng.randint(1, 2))]
                extra = [rng.choice(repeated) for _ in range(rng.randint(2, 3))]
                at = rng.randrange(len(extra))
                kept_extra = extra[:at] + extra[rng.randint(at + 1, len(extra)):]
                o_toks.append("**" + " ".join(rev) + "**")
                b_toks.append("**" + " ".join(rev + extra) + "**")
                t_toks.append("**" + " ".join(rev + kept_extra) + "**")
                e_toks.append("**" + " ".join(rev) + "**")
            elif kind == "math_pending":
                base_sym, p1, p2, a_sym = fresh("x"), fresh("y"), fresh("z"), fresh("w")
                o_toks.append(f"${base_sym}$")
                b_toks.append(f"${base_sym} {p1} {p2}$")
                t_toks.append(f"${base_sym} {a_sym} {p2}$")
                e_toks.append(f"${base_sym} {a_sym}$")
            elif kind == "author_del":
                w = rng.choice(repeated) if rng.random() < 0.5 else fresh("gone")
                b_toks.append(w)
                o_toks.append(w)
            elif kind == "author_ins":
                w = fresh("ins")
                t_toks.append(w)
                e_toks.append(w)
            elif kind == "author_rep":
                old_w, new_w = fresh("old"), fresh("auth")
                b_toks.append(old_w)
                o_toks.append(old_w)
                t_toks.append(new_w)
                e_toks.append(new_w)
            elif kind == "pending_ins_keep":
                w = rng.choice(repeated)
                b_toks.append(w)
                t_toks.append(w)
            elif kind == "pending_ins_del":
                b_toks.append(rng.choice(repeated))
            elif kind == "pending_ins_rewrite":
                p1, p2, a = fresh("pa"), fresh("pb"), fresh("fix")
                b_toks.extend((p1, p2))
                t_toks.extend((a, p2))
                e_toks.append(a)
            elif kind == "pending_del":
                w = fresh("hid")
                o_toks.append(w)
                e_toks.append(w)
            elif kind == "pending_rep_keep":
                old_w, pend_w = fresh("rev"), fresh("pend")
                o_toks.append(old_w)
                e_toks.append(old_w)
                b_toks.append(pend_w)
                t_toks.append(pend_w)
            elif kind == "pending_rep_rewrite":
                old_w, pend_w, auth_w = fresh("rev"), fresh("pend"), fresh("win")
                o_toks.append(old_w)
                b_toks.append(pend_w)
                t_toks.append(auth_w)
                e_toks.append(auth_w)
            if idx == slots - 1:
                tail = fresh("end") + "."
                for lst in (b_toks, o_toks, t_toks, e_toks):
                    lst.append(tail)
        return " ".join(b_toks), " ".join(o_toks), " ".join(t_toks), " ".join(e_toks)

    b_parts: list[tuple[str, str]] = []
    o_parts: list[tuple[str, str]] = []
    t_parts: list[tuple[str, str]] = []
    e_parts: list[tuple[str, str]] = []
    prev_kind = ""
    for p_idx in range(rng.randint(2, 4)):
        if p_idx == 0:
            p_kind = "inline"
        elif prev_kind in ("pending_del", "pending_add", "author_add"):
            p_kind = rng.choice(("inline", "author_del"))
        else:
            p_kind = rng.choice(("inline", "inline", "pending_add", "pending_del", "author_add", "author_del"))
        if p_kind == "inline":
            bp, op, tp, ep = make_inline_paragraph()
            if prev_kind == "inline":
                sep_kind = rng.choice(("keep", "join_nl", "join_sp", "split"))
                if sep_kind == "join_nl":
                    seps = ("\n\n", "\n\n", "\n", "\n")
                elif sep_kind == "join_sp":
                    seps = ("\n\n", "\n\n", " ", " ")
                elif sep_kind == "split":
                    seps = (" ", " ", "\n\n", "\n\n")
                else:
                    seps = ("\n\n", "\n\n", "\n\n", "\n\n")
            else:
                seps = ("\n\n", "\n\n", "\n\n", "\n\n")
        elif p_kind == "pending_add":
            p1, p2, p3 = fresh("padd"), fresh("pword"), fresh("ptail") + "."
            if rng.random() < 0.6:
                fix = fresh("pfix")
                bp, op, tp, ep = f"{p1} {p2} {p3}", "", f"{p1} {fix} {p3}", fix
            else:
                bp, op, tp, ep = f"{p1} {p2} {p3}", "", f"{p1} {p2} {p3}", ""
            seps = ("\n\n", "\n\n", "\n\n", "\n\n")
        elif p_kind == "pending_del":
            w = f"{fresh('pdel')} {fresh('mid')}."
            bp, op, tp, ep = "", w, "", w
            seps = ("\n\n", "\n\n", "\n\n", "\n\n")
        elif p_kind == "author_add":
            w = f"{fresh('aadd')} {fresh('new')}."
            bp, op, tp, ep = "", "", w, w
            seps = ("\n\n", "\n\n", "\n\n", "\n\n")
        else:
            w = f"{fresh('adel')} {fresh('old')}."
            bp, op, tp, ep = w, w, "", ""
            seps = ("\n\n", "\n\n", "\n\n", "\n\n")
        prev_kind = p_kind
        b_parts.append((seps[0], bp))
        o_parts.append((seps[1], op))
        t_parts.append((seps[2], tp))
        e_parts.append((seps[3], ep))

    texts = tuple(_render_parts(parts) for parts in (b_parts, o_parts, t_parts, e_parts))
    if seed % 7 == 0:
        texts = tuple(text.replace("\n", "\r\n") for text in texts)
    return texts[0], texts[1], texts[2], texts[3]


class EditInvariants(unittest.TestCase):
    def each_paper(self, check) -> None:
        for seed in SEEDS:
            prose = Prose(seed)
            base = prose.paragraphs
            current = prose.changed(base)
            with self.subTest(seed=seed, base=base, current=current):
                check(prose, base, current)

    def test_accepting_everything_gives_the_file_and_rejecting_everything_the_reviewed_text(self):
        def check(prose, base, current):
            old, new = prose.text(base), prose.text(current)
            found = edit_diff.edits(old, new)
            self.assertEqual(squeezed(edit_diff.accept(old, found)), squeezed(new))
            self.assertEqual(edit_diff.edits(edit_diff.accept(old, found), new), [])
            self.assertEqual(squeezed(edit_diff.reject(new, found)), squeezed(old))
        self.each_paper(check)

    def test_a_paragraph_nobody_changed_has_no_mark(self):
        def check(prose, base, current):
            old, new = prose.text(base), prose.text(current)
            marked = edit_diff.marked(new, edit_diff.edits(old, new))
            for paragraph in set(base) & set(current):
                self.assertIn(paragraph, marked.rstrip("\n").split("\n\n"))
        self.each_paper(check)

    def test_converting_line_endings_is_no_edit(self):
        def check(prose, base, _):
            text = prose.text(base)
            self.assertEqual(edit_diff.edits(text, text.replace("\n", "\r\n")), [])
            self.assertEqual(edit_diff.edits(text.replace("\n", "\r\n"), text), [])
        self.each_paper(check)

    def test_the_authors_own_change_is_reviewed_and_makes_no_words(self):
        def check(prose, base, current):
            after = prose.changed(current)
            reviewed, now, saved = map(prose.text, (base, current, after))
            merged = merge(now, reviewed, saved)
            self.assertLessEqual(set(merged.split()), set(reviewed.split()) | set(saved.split()))
            self.assertEqual(merge(reviewed, reviewed, saved), saved)
            self.assertEqual(merge(now, now, saved), saved)
        self.each_paper(check)

    def test_deleting_a_word_of_a_pending_insertion_accepts_no_other_word(self):
        def check(prose, base, current):
            reviewed, now = prose.text(base), prose.text(current)
            pending = edit_diff.edits(reviewed, now)
            words = set(re.findall(r"new\d+|more\d+", " ".join(e.new for e in pending)))
            for word in (w for e in pending if not e.old for w in re.findall(r"new\d+|more\d+", e.new)):
                saved = re.sub(rf"\b{word}\b ?", "", now)
                merged = merge(now, reviewed, saved)
                left = edit_diff.edits(merged, saved)
                self.assertEqual(squeezed(merged), squeezed(reviewed))
                self.assertLessEqual(words - {word}, set(re.findall(r"\w+", " ".join(e.new for e in left))), (word, saved))
        self.each_paper(check)


    def test_deleting_part_of_a_pending_insertion_keeps_the_reviewed_text_exact(self):
        words = ("risk", "**ratio**", "and", "of", "the", "fell", "[@a]", "3.5")  # few, so they repeat
        for seed in range(4000):
            rng = random.Random(seed)
            start, added, end = (rng.choices(words, k=rng.randint(2, 5)) for _ in range(3))
            at = rng.randrange(len(added))
            left = added[:at] + added[rng.randint(at + 1, len(added)):]
            reviewed, now, saved = (" ".join(start + inside + end) + ".\n" for inside in ([], added, left))
            with self.subTest(seed=seed):
                self.assertEqual(merge(now, reviewed, saved), reviewed)

    def test_tagged_edits_merge_to_exact_expected_text(self):
        for seed in range(500):
            now, reviewed, saved, expected = _build_tagged_case(seed)
            with self.subTest(seed=seed, now=now, reviewed=reviewed, saved=saved):
                self.assertEqual(merge(now, reviewed, saved), expected)

    def test_adjacent_whole_blocks_keep_every_line_separate(self):
        common = ("the", "of", "and", "risk", "in", "a", "was", "for", "with", "score", "group", "we")
        for seed in range(300):
            rng = random.Random(seed)
            idx = 0

            def word() -> str:
                nonlocal idx
                if rng.random() < 0.65:
                    return rng.choice(common)
                idx += 1
                return f"w{idx}"

            blocks: dict[str, list[tuple[str, str]]] = {k: [] for k in "bote"}
            gap_states: set[str] = set()
            free_order = False
            for kind in rng.choices(("p", "list", "quote", "table"), k=rng.randint(2, 5)):
                rows = rng.randint(2, 4) if kind in ("list", "table") else 1
                for row in range(rows):
                    sep = "\n" if row else "\n\n"
                    pre, suf = {"p": ("", "."), "list": ("- ", ""), "quote": ("> ", "."), "table": ("| ", " |")}[kind]
                    state = rng.choice(("bote", "bt", "oe", "te", "bo")) if kind != "table" else "bote"
                    if state == "bote":
                        gap_states.clear()
                    else:
                        gap_states.add(state)
                        if {"oe", "te"} <= gap_states:
                            free_order = True
                    line = pre + " ".join(word() for _ in range(rng.randint(3, 8))) + suf
                    for k in "bote":
                        blocks[k].append((sep, line if k in state else ""))
            now, reviewed, saved, expected = (_render_parts(blocks[k]) for k in "bote")
            if not all((now, reviewed, saved, expected)):
                continue
            with self.subTest(seed=seed, now=now, reviewed=reviewed, saved=saved):
                got = merge(now, reviewed, saved)
                got_lines = sorted(x for x in got.splitlines() if x.strip())
                exp_lines = sorted(x for x in expected.splitlines() if x.strip())
                self.assertEqual(got_lines, exp_lines)
                if not free_order:
                    self.assertEqual(got, expected)

    def test_multi_cut_splits_and_joins_never_accept_pending_edits(self):
        common = ("the", "of", "and", "risk", "in", "a", "was", "for", "with", "score", "group", "we")
        for seed in range(300):
            rng = random.Random(seed)
            n = rng.randint(18, 36)
            words = [rng.choice(common) if rng.random() < 0.6 else f"w{i}" for i in range(n)]
            words[-1] += "."
            join = rng.random() < 0.45
            join_sep = rng.choice((" ", "\n")) if join else " "
            cuts = set(rng.sample(range(2, n - 1), rng.choice((2, 3))))
            spots = [i for i in range(1, n - 1) if all(abs(i - c) > 1 for c in cuts)]
            edits: dict[int, tuple[str, str]] = {}
            used: list[int] = []
            for who in ("p", "p", "a"):
                cands = [i for i in spots if all(abs(i - u) > 2 for u in used)]
                if not cands:
                    break
                at = rng.choice(cands)
                used.append(at)
                edits[at] = (who, rng.choice(("insert", "delete", "replace")))

            def render(pending: bool, saved: bool) -> str:
                out: list[str] = []
                for i, w in enumerate(words):
                    if i == 0:
                        sep = ""
                    elif i in cuts:
                        sep = "\n\n" if saved != join else join_sep
                    else:
                        sep = " "
                    if i in edits:
                        who, kind = edits[i]
                        active = pending if who == "p" else saved
                        tag = f"pend{i}" if who == "p" else f"auth{i}"
                        shown = w if not active else {"insert": f"{w} {tag}", "delete": "", "replace": tag}[kind]
                    else:
                        shown = w
                    if shown:
                        out.append(sep + shown)
                return "First one.\n\n" + "".join(out) + "\n\nLast one.\n"

            now, reviewed, saved, expected = render(True, False), render(False, False), render(True, True), render(False, True)
            with self.subTest(seed=seed, join=join, cuts=sorted(cuts)):
                got = merge(now, reviewed, saved)
                self.assertNotIn("pend", got)
                self.assertEqual(got, expected)

    def test_a_save_in_a_paper_the_agent_changed_throughout_takes_only_the_authors_word(self):
        rng = random.Random(7)
        reviewed = [["First", *rng.choices(WORDS, k=60), "last"] for _ in range(80)]
        now = [["New", *words[1:-1], "end"] for words in reviewed]
        saved, expected = [list(words) for words in now], [list(words) for words in reviewed]
        saved[40][20] = expected[40][20] = "author"
        text = lambda paragraphs: "\n\n".join(" ".join(words) + "." for words in paragraphs) + "\n"
        self.assertEqual(merge(text(now), text(reviewed), text(saved)), text(expected))

    def test_rewriting_most_of_an_added_paragraph_leaves_the_agents_words_pending(self):
        text = lambda words: "First line here.\n\n" + (" ".join(words) + ".\n\n" if words else "") + "Last line here.\n"
        for seed in range(300):
            rng = random.Random(seed)
            added = [f"pend{i}" for i in range(rng.randint(5, 25))]
            saved = [word if rng.random() < 0.25 else f"auth{i}" for i, word in enumerate(added)]
            with self.subTest(seed=seed, saved=saved):
                merged = re.findall(r"(?:pend|auth)\d+", merge(text(added), text([]), text(saved)))
                self.assertEqual(merged, [word for word in saved if word.startswith("auth")])


if __name__ == "__main__":
    unittest.main()
