"""Locate the project, its nine input classes and file-relative asset references."""

import os
from pathlib import Path

from .shared_errors import SceneError


def project_directory():
    """Locate the packaged assets from either a Python source file or a notebook kernel."""
    here = Path.cwd()
    starts = [Path(__file__).resolve().parent, here] if "__file__" in globals() else [here]
    for start in starts:
        for parent in (start, *start.parents):
            if (parent / "hanok_usd" / "assets").is_dir():
                return parent
    return here


PROJECT = project_directory()
LIBRARY = PROJECT / "hanok_usd"

# The nine schoolhouse layers are the default compiler input.
DEMO = LIBRARY / "examples" / "01_gable_schoolhouse"
ASSETS = LIBRARY / "assets"
DEFAULT_OUTPUT = PROJECT / "output"
CLASS_NAMES = (
    "foundation",
    "framework",
    "floor",
    "wall",
    "door_window",
    "roof",
    "inner_wall",
    "room",
    "interior",
)


def class_files(folder):
    folder = Path(folder)
    files = []
    for name in CLASS_NAMES:
        usd = folder / (name + ".usd")
        usda = folder / (name + ".usda")
        if usd.is_file() and usda.is_file():
            raise ValueError(f"ambiguous class files: {usd.name} and {usda.name}")
        files.append(usd if usd.is_file() else usda)
    missing = [p.name for p in files if not p.is_file()]
    if missing:
        raise ValueError(f"missing class files: {', '.join(missing)}")
    return files


def asset_path(raw, source, assets, out, site=None):
    """Only the logical assets/ prefix is redirected; nested assets keep their own anchors."""
    path = Path(raw)
    local = source.parent / path
    if not local.is_file() and not path.is_absolute() and path.parts[:1] == ("assets",):
        local = assets.joinpath(*path.parts[1:])
    if not local.is_file():
        raise SceneError(
            "SEM005", f"asset not found: @{raw}@", site=site
        )
    try:
        return Path(os.path.relpath(local.resolve(), out.resolve())).as_posix()
    except ValueError:  # Windows drive volumes differ
        return local.resolve().as_posix()
