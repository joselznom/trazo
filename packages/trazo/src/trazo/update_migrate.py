"""Migrate pre-reorganization papers (scripts/trazo, figures/external, notes/review)
onto the `.trazo/` internal layout during `trazo update` without breaking author paths.

New papers get the clean layout directly from the template. Existing papers keep
their author-referenced paths (Markdown image links, build steps, build_values.py)
pinned in `trazo.toml`, while trazo's internal plumbing moves into `.trazo/`.
"""

from __future__ import annotations

import re
import shutil
import tomllib
from pathlib import Path
from typing import Any

from .project import CONFIG_NAME
from .review_storage import write_atomic

# New project-owned starter files and their legacy equivalents. When an existing
# paper already had the legacy file in its manifest, `trazo update` skips creating
# the renamed starter file so no duplicate sections or scripts appear.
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

LEGACY_SKIP_DIRS = frozenset({
    "data/raw",
    "data/processed",
    "analysis",
    "figures/output/plots",
    "figures/output/diagrams",
    "notes/reviews",
})

_PATHS_HEADER = re.compile(r"^\[paths\][ \t]*(?:#.*)?$", re.M)


def is_legacy_layout(old: dict[str, Any], new_files: dict[str, bytes]) -> bool:
    """True when updating a pre-`.trazo/` paper to the `.trazo/` template layout."""
    if ".trazo/trazo" not in new_files:
        return False
    old_files = old.get("files", {})
    old_project = set(old.get("project", ()))
    return ("scripts/trazo" in old_files
            or "figures/external/.gitkeep" in old_project
            or "manuscript/main/00_abstract.md" in old_project)


def skip_legacy_starter(path: str, known: set[str]) -> bool:
    """True when `path` is a renamed starter file whose legacy counterpart exists."""
    legacy = LEGACY_EQUIVALENTS.get(path)
    return legacy is not None and legacy in known


def skip_legacy_dir(rel_dir: str, legacy: bool) -> bool:
    """True when an empty directory belongs only to the new layout."""
    return legacy and rel_dir in LEGACY_SKIP_DIRS


def _toml_paths(folder: Path) -> dict[str, Any]:
    path = folder / CONFIG_NAME
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    paths = data.get("paths")
    return paths if isinstance(paths, dict) else {}


def _pin_paths(toml_path: Path, pins: dict[str, str]) -> bool:
    """Insert missing `[paths]` entries into `trazo.toml` without rewriting the rest."""
    if not pins or not toml_path.is_file():
        return False
    text = toml_path.read_text(encoding="utf-8")
    lines = "\n".join(f'{key} = "{value}"' for key, value in pins.items())
    match = _PATHS_HEADER.search(text)
    if match:
        insert_at = match.end()
        updated = f"{text[:insert_at]}\n{lines}{text[insert_at:]}"
    else:
        sep = "" if text.endswith("\n") else "\n"
        updated = f"{text}{sep}\n[paths]\n{lines}\n"
    tomllib.loads(updated)  # guard against invalid TOML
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
    updated = f"{text}{sep}\n{comment}\n{entry}\n"
    write_atomic(gitignore, updated.encode("utf-8"), durable=True)
    return True


def _remove_empty_gitkeep_dir(folder: Path, rel_dir: str) -> bool:
    """Remove a folder that holds nothing or only an empty .gitkeep; True when it deleted the .gitkeep."""
    target = folder / rel_dir
    if not target.is_dir():
        return False
    keep = target / ".gitkeep"
    entries = list(target.iterdir())
    deleted = entries == [keep] and keep.is_file() and keep.stat().st_size == 0
    if deleted:
        keep.unlink()
    if deleted or not entries:
        target.rmdir()
    return deleted


def _prune_empty_dirs(folder: Path, rel_dirs: tuple[str, ...]) -> None:
    for rel in rel_dirs:
        target = folder / rel
        if target.is_dir() and not any(target.iterdir()):
            target.rmdir()


def migrate_legacy_project(
    folder: Path,
    old: dict[str, Any],
    new_files: dict[str, bytes],
    notes: list[str],
    removed: list[str],
) -> None:
    """Move trazo internals into `.trazo/` and pin preserved legacy author paths."""
    if not is_legacy_layout(old, new_files):
        return

    configured = _toml_paths(folder)

    if "scripts/trazo" in removed and (folder / ".trazo/trazo").is_file():
        notes.append("launcher moved from scripts/trazo to .trazo/trazo")

    _ensure_gitignore_entry(folder, ".trazo/locks/", "# trazo's build lock.")
    if "build" not in configured:
        old_build, new_build = folder / ".build", folder / ".trazo/build"
        if old_build.is_dir() and not new_build.exists():
            _ensure_gitignore_entry(folder, ".trazo/build/", "# trazo's build cache.")
            new_build.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(old_build), str(new_build))
            notes.append("moved .build/ to .trazo/build/")

    if "review" not in configured:
        old_review, new_review = folder / "notes/review", folder / ".trazo/review"
        if old_review.is_dir() and not new_review.exists():
            if _ensure_gitignore_entry(folder, ".trazo/review/", "# Preview review comments and undo history."):
                notes.append("added .trazo/review/ to .gitignore before moving notes/review/")
            new_review.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(old_review), str(new_review))
            notes.append("moved notes/review/ to .trazo/review/")

    if "skills" not in configured:
        old_skills = folder / "agent-workflows/skills"
        if old_skills.is_dir():
            custom = [entry for entry in sorted(old_skills.iterdir())
                      if entry.is_dir() and (entry / "SKILL.md").is_file()]
            if custom:
                new_skills = folder / ".trazo/skills"
                new_skills.mkdir(parents=True, exist_ok=True)
                for skill_dir in custom:
                    dest = new_skills / skill_dir.name
                    if not dest.exists():
                        shutil.move(str(skill_dir), str(dest))
                notes.append("moved project skills from agent-workflows/skills/ to .trazo/skills/")
        _prune_empty_dirs(folder, ("agent-workflows/skills", "agent-workflows"))

    if _remove_empty_gitkeep_dir(folder, "inputs"):
        removed.append("inputs/.gitkeep")
        notes.append("removed unused empty inputs/ folder")
    if _remove_empty_gitkeep_dir(folder, "figures/output/pdf"):
        removed.append("figures/output/pdf/.gitkeep")
    _prune_empty_dirs(folder, ("figures/style", "figures/fonts", "scripts"))

    pins: dict[str, str] = {}
    if ("diagram_output" not in configured
            and (folder / "figures/external").is_dir()
            and not (folder / "figures/output/diagrams").exists()):
        pins["diagram_output"] = "figures/external"
    if ("figure_embeds" not in configured
            and ((folder / "figures/output/svg").is_dir() or (folder / "figures/external").is_dir())):
        pins["figure_embeds"] = "figures/output/svg"
    if ("values_script" not in configured
            and (folder / "scripts/build_values.py").is_file()
            and not (folder / "analysis/build_values.py").exists()):
        pins["values_script"] = "scripts/build_values.py"
    if "figure_tokens" not in configured and (folder / "figures/style/tokens.json").is_file():
        pins["figure_tokens"] = "figures/style/tokens.json"
    if "reference_doc" not in configured and (folder / "templates/reference_universal.docx").is_file():
        pins["reference_doc"] = "templates/reference_universal.docx"

    if _pin_paths(folder / CONFIG_NAME, pins):
        pinned = ", ".join(f"{k}={v}" for k, v in pins.items())
        notes.append(f"kept existing paper paths in trazo.toml [paths] ({pinned})")
