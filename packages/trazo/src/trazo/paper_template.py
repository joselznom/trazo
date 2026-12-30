"""A paper's template version against the one this trazo ships."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from . import manifest


def paper_status(folder: Path) -> dict[str, Any] | None:
    """The paper's template against the one this trazo ships (its files on
    disk, so a reinstall since this process started counts): `template`,
    `current` and `behind`. None for a folder without a manifest (not a
    paper, or one made with Copier) or whose version is unknown."""
    # Imported here: variants imports dataclasses, and a stdlib module setup
    # did not import before would write new .pyc files into the data
    # folder's Python, which an offline setup must leave as it is.
    from . import variants
    try:
        have, ship = manifest.read(folder)["template"], variants.Store().template
        behind = manifest.version_key(have) < manifest.version_key(ship)
    except (ValueError, RuntimeError):
        return None
    return {"template": have, "current": ship, "behind": behind}


def paper_notice(folder: str) -> str | None:
    """The line the setup skill turns into a note that the paper will be
    updated, when FOLDER was made by `trazo new` with an older template
    than this trazo's."""
    status = paper_status(Path(folder))
    if status and status["behind"]:
        return f"paper: older template ({status['template']}; this trazo has {status['current']})"
    return None
