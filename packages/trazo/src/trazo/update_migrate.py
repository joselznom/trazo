"""Migrate papers made before the `.trazo/` layout (scripts/trazo, figures/external,
notes/review) during `trazo update` without breaking the author's paths.

New papers get the layout from the template. Older papers move trazo's own
folders into `.trazo/` and keep the paths the author's files use (Markdown image
links, build steps, build_values.py), pinned in `trazo.toml` [paths].
"""

from __future__ import annotations

import re
import shutil
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .project import CONFIG_NAME
from .review_storage import write_atomic

# Renamed project-owned starter files and their names before `.trazo/`: when the
# paper has the old one, the update does not add the new one beside it.
LEGACY_EQUIVALENTS: dict[str, str] = {
    "manuscript/main/00-abstract.md": "manuscript/main/00_abstract.md",
    "manuscript/main/05-abbreviations.md": "manuscript/main/00c_abbreviations.md",
    "manuscript/main/10-introduction.md": "manuscript/main/01_introduction.md",
    "manuscript/main/20-methods.md": "manuscript/main/02_methods.md",
    "manuscript/main/30-results.md": "manuscript/main/03_results.md",
    "manuscript/main/40-discussion.md": "manuscript/main/04_discussion.md",
    "manuscript/main/50-conclusion.md": "manuscript/main/05_conclusion.md",
    "manuscript/supplementary/S1-supplementary-materials.md": "manuscript/supplementary/S1_supplementary_materials.md",
    "manuscript/cover-letter/cover-letter.md": "manuscript/cover-letter/cover_letter.md",
    "analysis/build_values.py": "scripts/build_values.py",
    "data/raw/example.csv": "data/example.csv",
    "figures/output/plots/.gitkeep": "figures/output/png/.gitkeep",
    "figures/output/diagrams/.gitkeep": "figures/external/.gitkeep",
    "figures/output/diagrams/fig2_workflow.png": "figures/external/fig2_workflow.png",
    "figures/output/diagrams/fig2_workflow.svg": "figures/external/fig2_workflow.svg",
    "figures/output/diagrams/fig2_workflow.pdf": "figures/external/fig2_workflow.pdf",
    "notes/reviews/.gitkeep": "notes/reviewer_responses/.gitkeep",
}
# Folders the old layout left behind once their template files are gone.
LEFTOVER_DIRS = ("figures/output/pdf", "figures/style", "figures/fonts", "scripts",
                 "agent-workflows/skills", "agent-workflows")

_PATHS_HEADER = re.compile(r"^\[paths\][ \t]*(?:#.*)?$", re.M)


def is_legacy_layout(old: dict[str, Any]) -> bool:
    """True for a manifest written before `.trazo/`: its launcher was scripts/trazo."""
    return "scripts/trazo" in old["files"]


def skip_legacy_starter(path: str, known: set[str]) -> bool:
    """True when `path` is a renamed starter file whose legacy counterpart exists."""
    legacy = LEGACY_EQUIVALENTS.get(path)
    return legacy is not None and legacy in known


def _toml_paths(folder: Path) -> dict[str, Any] | None:
    """The author's [paths] table, or None when trazo.toml does not parse."""
    try:
        data = tomllib.loads((folder / CONFIG_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    paths = data.get("paths")
    return paths if isinstance(paths, dict) else {}


def _pin_paths(toml_path: Path, pins: dict[str, str]) -> bool:
    """Add `[paths]` entries to trazo.toml without rewriting the rest; False when the
    result would not parse (a [paths] written as dotted keys, say)."""
    text = toml_path.read_text(encoding="utf-8")
    lines = "\n".join(f'{key} = "{value}"' for key, value in pins.items())
    match = _PATHS_HEADER.search(text)
    if match:
        updated = f"{text[:match.end()]}\n{lines}{text[match.end():]}"
    else:
        sep = "" if text.endswith("\n") else "\n"
        updated = f"{text}{sep}\n[paths]\n{lines}\n"
    try:
        tomllib.loads(updated)
    except tomllib.TOMLDecodeError:
        return False
    write_atomic(toml_path, updated.encode("utf-8"), durable=True)
    return True


def _ensure_gitignore_entry(folder: Path, entry: str, comment: str) -> bool:
    gitignore = folder / ".gitignore"
    if not gitignore.is_file():
        return False
    text = gitignore.read_text(encoding="utf-8")
    if any(line.strip() == entry for line in text.splitlines()):
        return False
    sep = "" if text.endswith("\n") else "\n"
    write_atomic(gitignore, f"{text}{sep}\n{comment}\n{entry}\n".encode(), durable=True)
    return True


def _move_folder(folder: Path, old: str, new: str, ignore: str, notes: list[str]) -> None:
    """Move an internal folder that git ignores, ignoring its new place first."""
    source, target = folder / old, folder / new
    if not source.is_dir() or target.exists():
        return
    if _ensure_gitignore_entry(folder, ignore, f"# trazo's working state ({new}/)."):
        notes.append(f"added {ignore} to .gitignore")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(source), str(target))
    notes.append(f"moved {old}/ to {new}/")


def _move_children(source: Path, target: Path, keep: Callable[[Path], bool]) -> list[str]:
    """Move the entries of `source` that `keep` accepts into `target`, never over one."""
    moved = []
    for entry in sorted(source.iterdir()) if source.is_dir() else []:
        if keep(entry) and not (target / entry.name).exists():
            target.mkdir(parents=True, exist_ok=True)
            shutil.move(str(entry), str(target / entry.name))
            moved.append(entry.name)
    return moved


def _remove_empty_gitkeep_dir(folder: Path, rel_dir: str) -> bool:
    """Remove a folder that holds only an empty .gitkeep; True when it did."""
    target = folder / rel_dir
    keep = target / ".gitkeep"
    if not (target.is_dir() and list(target.iterdir()) == [keep]
            and keep.is_file() and keep.stat().st_size == 0):
        return False
    keep.unlink()
    target.rmdir()
    return True


def _legacy_pins(folder: Path, configured: dict[str, Any]) -> dict[str, str]:
    """[paths] entries that keep the author's files working where the defaults moved."""
    candidates = {
        "diagram_output": ("figures/external", (folder / "figures/external").is_dir()
                           and not (folder / "figures/output/diagrams").exists()),
        "figure_embeds": ("figures/output/svg", True),
        "values_script": ("scripts/build_values.py", (folder / "scripts/build_values.py").is_file()
                          and not (folder / "analysis/build_values.py").exists()),
        "figure_tokens": ("figures/style/tokens.json", (folder / "figures/style/tokens.json").is_file()),
        "reference_doc": ("templates/reference_universal.docx",
                          (folder / "templates/reference_universal.docx").is_file()),
    }
    return {key: path for key, (path, needed) in candidates.items() if needed and key not in configured}


def migrate_legacy_project(folder: Path, notes: list[str], removed: list[str]) -> None:
    """Move trazo's folders into `.trazo/` and pin the author's old paths."""
    configured = _toml_paths(folder)
    if "scripts/trazo" in removed:
        notes.append("launcher moved from scripts/trazo to .trazo/trazo")
    _ensure_gitignore_entry(folder, ".trazo/locks/", "# trazo's build lock.")
    if configured is None:
        notes.append(f"{CONFIG_NAME} does not parse, so .build/, notes/review/ and agent-workflows/skills/ "
                     f"were left where they are: fix it, then run the update again")
        return
    if "build" not in configured:
        _move_folder(folder, ".build", ".trazo/build", ".trazo/build/", notes)
    if "review" not in configured:
        _move_folder(folder, "notes/review", ".trazo/review", ".trazo/review/", notes)
    if "skills" not in configured:
        skills = _move_children(folder / "agent-workflows/skills", folder / ".trazo/skills",
                                lambda entry: (entry / "SKILL.md").is_file())
        if skills:
            notes.append(f"moved project skills ({', '.join(skills)}) from agent-workflows/skills/ to .trazo/skills/")
    if "figure_fonts" not in configured:
        fonts = _move_children(folder / "figures/fonts", folder / ".trazo/fonts", Path.is_file)
        if fonts:
            notes.append(f"moved {', '.join(fonts)} from figures/fonts/ to .trazo/fonts/")
    if _remove_empty_gitkeep_dir(folder, "inputs"):
        removed.append("inputs/.gitkeep")
    for rel in LEFTOVER_DIRS:
        target = folder / rel
        if target.is_dir() and not any(target.iterdir()):
            target.rmdir()

    pins = _legacy_pins(folder, configured)
    if not pins:
        return
    pinned = ", ".join(f'{key} = "{path}"' for key, path in pins.items())
    if _pin_paths(folder / CONFIG_NAME, pins):
        notes.append(f"kept the paper's paths in {CONFIG_NAME} [paths]: {pinned}")
    else:
        notes.append(f"add these to {CONFIG_NAME} [paths] by hand to keep the paper's paths: {pinned}")
