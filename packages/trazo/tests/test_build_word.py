"""trazo build, run as a command: when it writes the Word files again."""

import json
import os
import re
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

import _support
from test_build_graph import png


@unittest.skipUnless(shutil.which("pandoc"), "needs Pandoc")
class FullBuild(unittest.TestCase):
    def copy(self, folder):
        root = Path(folder)
        shutil.copytree(_support.FIXTURE, root, dirs_exist_ok=True)
        shutil.rmtree(root / "figures/diagrams")  # exporting needs Chrome
        return root

    def run_in(self, root, *args, **env):
        result = _support.trazo(root, *args, **env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_an_image_pandoc_cannot_find_fails_the_word_build(self):
        # Pandoc only warns; a missing image must fail the build.
        with tempfile.TemporaryDirectory() as folder:
            root = self.copy(folder)
            (root / "trazo.toml").write_text('version = "v0.0.0"\n[crossref]\nengine = "trazo"\n')
            section = sorted((root / "manuscript/main").glob("*.md"))[0]
            with section.open("a", encoding="utf-8") as handle:
                handle.write("\n![A figure no step makes](figures/output/png/not built.png)\n")
            result = _support.trazo(root, "build")
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn("Pandoc could not find figures/output/png/not built.png", result.stderr)
            self.assertFalse((root / "output/manuscript.docx").exists())

    def test_a_changed_figure_rebuilds_the_word_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root = self.copy(folder)
            (root / "figures/scripts").mkdir(parents=True, exist_ok=True)
            (root / "figures/scripts/plot.py").write_text(
                "from pathlib import Path\nimport struct, zlib, sys\n"
                f"sys.path.insert(0, {str(Path(__file__).parent)!r})\n"
                "from test_build_graph import png\n"
                "Path('figures/output/png').mkdir(parents=True, exist_ok=True)\n"
                "Path('figures/output/png/plot.png').write_bytes(png(int(Path('figures/red.txt').read_text())))\n")
            (root / "figures/red.txt").write_text("10")
            (root / "trazo.toml").write_text(
                'version = "v0.0.0"\n[[build.steps]]\nname = "plot"\nrun = ["figures/scripts/plot.py"]\n'
                'inputs = ["figures/red.txt"]\noutputs = ["figures/output/png/plot.png"]\nbefore = "diagrams"\n')
            with (root / "manuscript/main/01_introduction.md").open("a") as handle:
                handle.write("\n![[Short title.]{.caption-title} A long caption.](figures/output/png/plot.png){#fig:plot}\n")
            build = ("build", "--doc", "manuscript")
            self.run_in(root, *build)
            self.assertIn("[build] up to date", self.run_in(root, *build))
            (root / "figures/red.txt").write_text("200")  # the step runs, then the Word file
            log = self.run_in(root, *build)
            self.assertEqual(re.findall(r"\[build\] (step \w+|docx: \w+)", log), ["step plot", "docx: manuscript"])
            # The image alone changes (not through its step): the Word file still follows.
            (root / "figures/output/png/plot.png").write_bytes(png(99))
            log = self.run_in(root, *build)
            self.assertEqual(re.findall(r"\[build\] (step \w+|docx: \w+)", log), ["docx: manuscript"])
            with zipfile.ZipFile(root / "output/manuscript.docx") as archive:
                media = [archive.read(n) for n in archive.namelist() if n.startswith("word/media/")]
            self.assertIn(png(99), media)

    def test_after_docx_steps_run_on_each_word_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root = self.copy(folder)
            (root / "scripts").mkdir()
            (root / "scripts/mark.py").write_text(
                "import os, sys, zipfile\n"
                "with zipfile.ZipFile(sys.argv[1], 'a') as archive:\n"
                "    assert b'trazo-indexes' not in archive.read('word/document.xml')\n"
                "    archive.writestr('customXml/mark.txt', os.environ['MODE'])\n")
            (root / "trazo.toml").write_text(
                'version = "v0.0.0"\n[build.env]\nMODE = "canonical"\n'
                '[[build.steps]]\nname = "mark"\nrun = ["scripts/mark.py", "{docx}"]\n'
                'after = "docx"\ndocuments = ["manuscript"]\n')
            for flags in ([], ["--lot"]):
                build = ("build", *flags)
                self.run_in(root, *build)
                with zipfile.ZipFile(root / "output/manuscript.docx") as archive:
                    self.assertEqual(archive.read("customXml/mark.txt"), b"canonical")
                    self.assertEqual(b"trazo-indexes" in archive.read("word/document.xml"), bool(flags))
                with zipfile.ZipFile(root / "output/supplementary.docx") as archive:
                    self.assertNotIn("customXml/mark.txt", archive.namelist())
                self.assertIn("[build] up to date", self.run_in(root, *build))
                self.run_in(root, *build, "--env", "MODE=draft")
                with zipfile.ZipFile(root / "output/manuscript.docx") as archive:
                    self.assertEqual(archive.read("customXml/mark.txt"), b"draft")

    @unittest.skipIf(os.name == "nt", "PATH folders with a linked pandoc")
    def test_the_word_hash_does_not_depend_on_where_pandoc_is_found(self):
        # A terminal finds Pandoc on PATH; an app from the Dock (PATH=/usr/bin:/bin)
        # runs the same Pandoc through the machine file.
        pandoc = Path(shutil.which("pandoc")).resolve()
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as tools:
            root = self.copy(folder)
            (root / "trazo.toml").write_text('version = "v0.0.0"\n[crossref]\nengine = "trazo"\n')
            (Path(tools) / "bin").mkdir()
            (Path(tools) / "bin/pandoc").symlink_to(pandoc)
            data = Path(tools) / "data"
            data.mkdir()
            (data / "machine.json").write_text(json.dumps({"tools": {"pandoc": {"path": str(pandoc)}}}))
            terminal = {"PATH": f"{tools}/bin{os.pathsep}/usr/bin{os.pathsep}/bin", "TRAZO_DATA_DIR": str(data)}
            gui = {"PATH": f"/usr/bin{os.pathsep}/bin", "TRAZO_DATA_DIR": str(data)}
            self.assertIn("[build] docx: manuscript", self.run_in(root, "build", **gui))
            self.assertIn("[build] up to date", self.run_in(root, "build", **terminal))
            self.assertIn("[build] up to date", self.run_in(root, "build", **gui))


if __name__ == "__main__":
    unittest.main()
