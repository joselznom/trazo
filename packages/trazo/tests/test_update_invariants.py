"""What `trazo update` must never do to a paper of the old layout that its author reshaped.

The seeds are fixed, so a failure repeats.
"""

import random
import tomllib
import unittest

from _legacy_paper import LegacyPaperTest

from trazo import update

SEEDS = range(60)
REVIEW = ("notes/review", ".trazo/review")
PLACES = (*REVIEW, *REVIEW, "figures/fonts", ".trazo/fonts", "agent-workflows/skills/mine", ".trazo/skills/mine",
          "figures/style", "figures/external", "templates", "scripts", "analysis", "inputs", "notes")
NAMES = ("comments.json", "history.json", "tokens.json", "Ours.ttf", "SKILL.md", "notes.md")
POINTED = {"figure_tokens": "figures/style/tokens.json", "reference_doc": "templates/reference_universal.docx",
           "values_script": "scripts/build_values.py"}
SPELLINGS = ("{path}", "./{path}", "../paper/{path}")
CONFIGS = ("paths.{line}\n{text}", "{text}\n[paths]\n{line}\n", "{text}\n[paths] # ours\n{line}\n",
           "paths = {{{line}}}\n{text}", 'note = """\n[paths]\n"""\npaths.{line}\n{text}',
           'note = """\n[paths]\n"""\n{text}', "paths = [\n{text}")


class UpdateInvariants(LegacyPaperTest):
    def files(self) -> dict[str, bytes]:
        return {path.relative_to(self.paper).as_posix(): path.read_bytes()
                for path in self.paper.rglob("*") if path.is_file()}

    def add_files(self, rng: random.Random) -> set[bytes]:
        added = set()
        for n in range(rng.randint(0, 5)):
            path = f"{rng.choice(PLACES)}/{rng.choice(NAMES)}"
            self.write(path, f"{n} by the author\n")
            added.add((self.paper / path).read_bytes())
        for folder in REVIEW:
            if rng.random() < 0.4:
                self.write(f"{folder}/.lock", "")
        return added & set(self.files().values())

    def configure(self, rng: random.Random) -> dict[str, bytes]:
        """Point trazo.toml at one of the paper's files, in a folder that may be a link."""
        key, path = rng.choice(list(POINTED.items()))
        content = (self.paper / path).read_bytes()
        folder = (self.paper / path).parent
        if rng.random() < 0.4:
            real = folder.with_name(f"our-{folder.name}")
            folder.rename(real)
            folder.symlink_to(real.name)
        line = f'{key} = "{rng.choice(SPELLINGS).format(path=path)}"'
        self.write("trazo.toml", rng.choice(CONFIGS).format(line=line, text=self.read("trazo.toml")))
        return {key: content}

    def check(self, seed: int) -> None:
        rng = random.Random(seed)
        added = self.add_files(rng)
        pointed = self.configure(rng) if rng.random() < 0.7 else {}
        before, config = self.files(), self.read("trazo.toml")
        try:
            update.update(self.paper)
        except ValueError:
            self.assertEqual(self.files(), before, "an update that stopped changed the paper")
            return
        after = self.files()
        self.assertLessEqual(added, set(after.values()), "a file of the author is gone")
        self.check_config(tomllib.loads(config), pointed)
        self.check_review(before, after)
        update.update(self.paper)
        self.assertEqual(self.files(), after, "a second update changed the paper again")

    def check_config(self, old: dict, pointed: dict[str, bytes]) -> None:
        now = tomllib.loads(self.read("trazo.toml"))
        paths = now.pop("paths")
        self.assertLessEqual(old.pop("paths", {}).items(), paths.items(), "a path the author set changed")
        self.assertEqual(now, old, "the rest of trazo.toml changed")
        for key, content in pointed.items():
            self.assertEqual((self.paper / paths[key]).read_bytes(), content, key)

    def check_review(self, before: dict[str, bytes], after: dict[str, bytes]) -> None:
        """Comments and history name each other, so they move together or stay together."""
        def state(files: dict[str, bytes], folder: str) -> dict[str, bytes]:
            return {path.removeprefix(f"{folder}/"): data for path, data in files.items()
                    if path.startswith(f"{folder}/") and not path.endswith(".lock")}

        old, new = (state(before, folder) for folder in REVIEW)
        expected = (old, new) if old.keys() & new.keys() else ({}, old | new)
        self.assertEqual(tuple(state(after, folder) for folder in REVIEW), expected)

    def test_an_update_keeps_what_the_author_wrote(self) -> None:
        for seed in SEEDS:
            with self.subTest(seed=seed):
                self.setUp()
                self.check(seed)


if __name__ == "__main__":
    unittest.main()
