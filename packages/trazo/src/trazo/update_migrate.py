from __future__ import annotations

import re
import shutil
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .project import CONFIG_NAME
from .review_storage import write_atomic

OLD_NAME_OF_RENAMED_STARTER: dict[str, str] = {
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
LEFTOVER_DIRS = ("figures/output/pdf", "figures/style", "figures/fonts", "scripts",
                 "agent-workflows/skills", "agent-workflows")

_PATHS_HEADER = re.compile(r"^\[paths\][ \t]*(?:#.*)?$", re.M)
_FIRST_TABLE = re.compile(r"^[ \t]*\[", re.M)
LOCK_FILE = ".lock"
PIN_KEYS = ("diagram_output", "figure_embeds", "values_script", "figure_tokens", "reference_doc")


def is_legacy_layout(old: dict[str, Any]) -> bool:
    return "scripts/trazo" in old["files"]


def old_starter_exists(path: str, known: set[str]) -> bool:
    old_name = OLD_NAME_OF_RENAMED_STARTER.get(path)
    return old_name is not None and old_name in known


def legacy_config_paths(folder: Path) -> dict[str, Any]:
    toml_path = folder / CONFIG_NAME
    try:
        text = toml_path.read_text(encoding="utf-8")
        paths = tomllib.loads(text).get("paths", {})
    except (OSError, ValueError) as exc:
        raise ValueError(f"{toml_path} does not parse ({exc}): fix it, then run the update again") from exc
    unset = {key: "-" for key in PIN_KEYS if not isinstance(paths, dict) or key not in paths}
    if not isinstance(paths, dict) or _with_pins(text, unset) is None:
        raise ValueError(f"{toml_path}: the update cannot add keys to its paths; write them as a "
                         "[paths] table, then run the update again")
    return paths


def _with_pins(text: str, pins: dict[str, str]) -> str | None:
    match = _PATHS_HEADER.search(text)
    if match:
        lines = "".join(f'\n{key} = "{value}"' for key, value in pins.items())
        updated = f"{text[:match.end()]}{lines}{text[match.end():]}"
    else:
        lines = "".join(f'paths.{key} = "{value}"\n' for key, value in pins.items())
        table = _FIRST_TABLE.search(text)
        at = table.start() if table else len(text)
        sep = "" if at == 0 or text[:at].endswith("\n") else "\n"
        updated = f"{text[:at]}{sep}{lines}{text[at:]}"
    expected = tomllib.loads(text)
    expected.setdefault("paths", {}).update(pins)
    try:
        return updated if tomllib.loads(updated) == expected else None
    except tomllib.TOMLDecodeError:
        return None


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


def _move_folder(folder: Path, old: str, new: str, gitignore_entry: str, notes: list[str]) -> None:
    source, target = folder / old, folder / new
    if not source.is_dir():
        return
    if _ensure_gitignore_entry(folder, gitignore_entry, f"# trazo's working state ({new}/)."):
        notes.append(f"added {gitignore_entry} to .gitignore")
    if target.exists():
        clashes = sorted(entry.name for entry in source.iterdir()
                         if entry.name != LOCK_FILE and (target / entry.name).exists())
        if clashes:
            notes.append(f"kept {old}/ where it is: {new}/ already has {', '.join(clashes)}")
            return
        if (target / LOCK_FILE).exists():
            (source / LOCK_FILE).unlink(missing_ok=True)
        _move_entries(folder, old, new, notes)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(source), str(target))
    notes.append(f"moved {old}/ to {new}/")


def _move_entries(folder: Path, old: str, new: str, notes: list[str],
                  keep: Callable[[Path], bool] = lambda entry: True) -> None:
    source, target = folder / old, folder / new
    moved, left = [], []
    for entry in sorted(source.iterdir()) if source.is_dir() else []:
        if not keep(entry):
            continue
        if (target / entry.name).exists():
            left.append(entry.name)
            continue
        target.mkdir(parents=True, exist_ok=True)
        shutil.move(str(entry), str(target / entry.name))
        moved.append(entry.name)
    if moved:
        notes.append(f"moved {', '.join(moved)} from {old}/ to {new}/")
    if left:
        notes.append(f"kept {', '.join(left)} in {old}/: {new}/ already has files of those names")
    if source.is_dir() and not any(source.iterdir()):
        source.rmdir()


def _remove_empty_gitkeep_dir(folder: Path, rel_dir: str) -> bool:
    target = folder / rel_dir
    keep = target / ".gitkeep"
    if not (target.is_dir() and list(target.iterdir()) == [keep]
            and keep.is_file() and keep.stat().st_size == 0):
        return False
    keep.unlink()
    target.rmdir()
    return True


def _legacy_pins(folder: Path, configured: dict[str, Any]) -> dict[str, str]:
    candidates = {
        "diagram_output": ("figures/external", (folder / "figures/external").is_dir()),
        "figure_embeds": ("figures/output/svg", True),
        "values_script": ("scripts/build_values.py", (folder / "scripts/build_values.py").is_file()
                          and not (folder / "analysis/build_values.py").exists()),
        "figure_tokens": ("figures/style/tokens.json", (folder / "figures/style/tokens.json").is_file()),
        "reference_doc": ("templates/reference_universal.docx",
                          (folder / "templates/reference_universal.docx").is_file()),
    }
    return {key: path for key, (path, needed) in candidates.items() if needed and key not in configured}


def migrate_legacy_project(folder: Path, configured: dict[str, Any], notes: list[str],
                           removed: list[str]) -> None:
    if "scripts/trazo" in removed:
        notes.append("launcher moved from scripts/trazo to .trazo/trazo")
    _ensure_gitignore_entry(folder, ".trazo/locks/", "# trazo's build lock.")
    if "build" not in configured:
        _move_folder(folder, ".build", ".trazo/build", ".trazo/build/", notes)
    if "review" not in configured:
        _move_folder(folder, "notes/review", ".trazo/review", ".trazo/review/", notes)
    if "skills" not in configured:
        _move_entries(folder, "agent-workflows/skills", ".trazo/skills", notes,
                      lambda entry: (entry / "SKILL.md").is_file())
    if "figure_fonts" not in configured:
        _move_entries(folder, "figures/fonts", ".trazo/fonts", notes, Path.is_file)
    if _remove_empty_gitkeep_dir(folder, "inputs"):
        removed.append("inputs/.gitkeep")
    for rel in LEFTOVER_DIRS:
        target = folder / rel
        if target.is_dir() and not any(target.iterdir()):
            target.rmdir()

    pins = _legacy_pins(folder, configured)
    if not pins:
        return
    toml_path = folder / CONFIG_NAME
    updated = _with_pins(toml_path.read_text(encoding="utf-8"), pins)
    assert updated is not None, "legacy_config_paths checked that these keys fit"
    write_atomic(toml_path, updated.encode("utf-8"), durable=True)
    pinned = ", ".join(f'{key} = "{path}"' for key, path in pins.items())
    notes.append(f"kept the paper's paths in {CONFIG_NAME} [paths]: {pinned}")
