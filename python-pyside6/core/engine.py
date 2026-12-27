# -*- coding: utf-8 -*-
"""Safe file scanning, organizing, conflict resolution, and session undo engine."""

from __future__ import annotations

import ctypes
import datetime
import json
import os
import shutil
import sys
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable

from .config import history_file_path

COMPOUND_EXTENSIONS = (".tar.gz", ".tar.bz2", ".tar.xz", ".tar.zst", ".d.ts")


@dataclass
class PlannedItem:
    name: str
    source_path: str
    dest_folder: str
    category: str
    category_color: str
    size_bytes: int
    is_dir: bool


@dataclass
class CategorySummary:
    name: str
    color: str
    count: int = 0
    total_bytes: int = 0


@dataclass
class SkippedEntry:
    name: str
    reason: str


@dataclass
class ScanPreview:
    target_folder: str
    items: list[PlannedItem]
    skipped: list[SkippedEntry]
    categories: list[CategorySummary]
    total_bytes: int


def _norm_cmp(path: Path) -> str:
    try:
        resolved = path.resolve()
    except OSError:
        resolved = path
    text = str(resolved).rstrip("\\/")
    return text.lower() if sys.platform == "win32" else text


def validate_target_folder(target_str: str) -> tuple[bool, str]:
    """Validate path exists, is a directory, and isn't a dangerous system/root path."""
    if not target_str or not target_str.strip():
        return False, "Please select a target folder."

    target = Path(target_str.strip())
    if not target.exists():
        return False, f"Folder does not exist: {target}"
    if not target.is_dir():
        return False, f"Path is not a directory: {target}"

    norm = _norm_cmp(target)
    try:
        resolved = target.resolve()
        if resolved.parent == resolved:
            return False, "Refusing to organize a filesystem root directory."
    except OSError:
        pass

    if norm == _norm_cmp(Path.home()):
        return False, "Refusing to organize your Home directory directly. Select a subfolder like Downloads."

    if sys.platform == "win32":
        for env_key in ("SystemRoot", "WINDIR", "ProgramFiles", "ProgramFiles(x86)", "ProgramData"):
            val = os.environ.get(env_key)
            if val:
                sys_norm = _norm_cmp(Path(val))
                if norm == sys_norm or norm.startswith(sys_norm + "\\"):
                    return False, f"Refusing to organize protected system directory: {target}"

    return True, ""


def extract_extension(filename: str) -> str:
    lower = filename.lower()
    for compound in COMPOUND_EXTENSIONS:
        if lower.endswith(compound) and len(lower) > len(compound):
            return compound
    return Path(lower).suffix


def split_stem_and_ext(filename: str) -> tuple[str, str]:
    lower = filename.lower()
    for compound in COMPOUND_EXTENSIONS:
        if lower.endswith(compound) and len(filename) > len(compound):
            cut = len(filename) - len(compound)
            return filename[:cut], filename[cut:]
    p = Path(filename)
    return p.stem, p.suffix


def safe_destination(dest_folder: Path, filename: str, is_dir: bool = False) -> Path:
    """Return a non-colliding destination path, respecting compound extensions."""
    dest = dest_folder / filename
    if not dest.exists():
        return dest

    stem, suffix = (filename, "") if is_dir else split_stem_and_ext(filename)
    counter = 1
    while True:
        candidate = dest_folder / f"{stem}_({counter}){suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def is_hidden_or_system(path: Path) -> bool:
    if path.name.startswith("."):
        return True
    if sys.platform == "win32":
        try:
            attrs = ctypes.windll.kernel32.GetFileAttributesW(str(path))
            if attrs != -1 and (attrs & 0x2 or attrs & 0x4):
                return True
        except Exception:
            pass
    return False


def is_file_in_use(path: Path) -> bool:
    """Detect active write locks on Windows by attempting a non-truncating r+b open."""
    try:
        with open(path, "r+b"):
            return False
    except (PermissionError, OSError):
        return True


def _match_category(filename: str, cfg: dict[str, Any]) -> tuple[str, str]:
    ext = extract_extension(filename)
    if ext:
        for rule in cfg.get("categories", []):
            if not rule.get("enabled", True):
                continue
            exts = {e.lower() for e in rule.get("extensions", [])}
            if ext in exts:
                return rule["name"], rule.get("color", "#215E61")
    return "Other", "#64748B"


def _own_executable_norm() -> str:
    if getattr(sys, "frozen", False):
        return _norm_cmp(Path(sys.executable))
    return _norm_cmp(Path(sys.argv[0]))


def scan_preview(cfg: dict[str, Any]) -> ScanPreview:
    """Scan target folder without modifying disk and return Dry-Run preview."""
    ok, err = validate_target_folder(cfg.get("target_folder", ""))
    if not ok:
        raise ValueError(err)

    target = Path(cfg["target_folder"].strip())
    protected = {c["name"].lower() for c in cfg.get("categories", [])} | {"folders", "other"}
    ignored_exts = {e.strip().lower() for e in cfg.get("ignored_extensions", []) if e.strip()}
    ignored_names = {n.strip().lower() for n in cfg.get("ignored_names", []) if n.strip()}
    move_folders = bool(cfg.get("move_folders", False))
    skip_hidden = bool(cfg.get("skip_hidden", True))
    self_norm = _own_executable_norm()

    summaries: dict[str, CategorySummary] = {}
    for rule in cfg.get("categories", []):
        if rule.get("enabled", True):
            summaries[rule["name"]] = CategorySummary(rule["name"], rule.get("color", "#215E61"))
    if move_folders:
        summaries["Folders"] = CategorySummary("Folders", "#F97316")
    summaries["Other"] = CategorySummary("Other", "#64748B")

    items: list[PlannedItem] = []
    skipped: list[SkippedEntry] = []
    total_bytes = 0

    for entry in target.iterdir():
        name = entry.name
        lower_name = name.lower()

        if lower_name in protected or lower_name in ignored_names:
            continue
        if _norm_cmp(entry) == self_norm:
            continue
        if entry.is_symlink():
            skipped.append(SkippedEntry(name, "Symlink skipped for safety"))
            continue
        if skip_hidden and is_hidden_or_system(entry):
            continue

        if entry.is_dir():
            if not move_folders:
                continue
            items.append(
                PlannedItem(
                    name=name,
                    source_path=str(entry),
                    dest_folder=str(target / "Folders"),
                    category="Folders",
                    category_color="#F97316",
                    size_bytes=0,
                    is_dir=True,
                )
            )
            summaries["Folders"].count += 1
            continue

        if not entry.is_file():
            continue

        ext = extract_extension(name)
        if ext and ext in ignored_exts:
            skipped.append(SkippedEntry(name, f"Ignored / active download ({ext})"))
            continue

        try:
            size = entry.stat().st_size
        except OSError:
            size = 0

        cat, color = _match_category(name, cfg)
        items.append(
            PlannedItem(
                name=name,
                source_path=str(entry),
                dest_folder=str(target / cat),
                category=cat,
                category_color=color,
                size_bytes=size,
                is_dir=False,
            )
        )
        total_bytes += size
        if cat not in summaries:
            summaries[cat] = CategorySummary(cat, color)
        summaries[cat].count += 1
        summaries[cat].total_bytes += size

    items.sort(key=lambda i: (i.category.lower(), i.name.lower()))
    return ScanPreview(
        target_folder=str(target),
        items=items,
        skipped=skipped,
        categories=list(summaries.values()),
        total_bytes=total_bytes,
    )


def execute_organize(
    cfg: dict[str, Any],
    selected_sources: set[str] | None = None,
    trigger: str = "manual",
    on_progress: Callable[[int, int, str], None] | None = None,
    should_stop: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Move selected (or all) items into category folders and record an undo session."""
    preview = scan_preview(cfg)
    target = Path(preview.target_folder)

    to_move = (
        [i for i in preview.items if i.source_path in selected_sources]
        if selected_sources is not None
        else preview.items
    )

    total = len(to_move)
    records: list[dict[str, Any]] = []
    skipped = [asdict(s) for s in preview.skipped]

    for idx, item in enumerate(to_move, start=1):
        if should_stop and should_stop():
            break
        if on_progress:
            on_progress(idx, total, item.name)

        src = Path(item.source_path)
        if not src.exists():
            continue

        if not item.is_dir and is_file_in_use(src):
            skipped.append({"name": item.name, "reason": "File is currently in use"})
            continue

        dest_dir = target / item.category
        try:
            dest_dir.mkdir(parents=True, exist_ok=True)
            dst = safe_destination(dest_dir, item.name, item.is_dir)
            shutil.move(str(src), str(dst))
            records.append(
                {
                    "name": item.name,
                    "from": str(src),
                    "to": str(dst),
                    "category": item.category,
                    "size_bytes": item.size_bytes,
                    "is_dir": item.is_dir,
                }
            )
        except PermissionError:
            skipped.append({"name": item.name, "reason": "Permission denied"})
        except OSError as exc:
            skipped.append({"name": item.name, "reason": str(exc)})

    session = {
        "id": str(uuid.uuid4()),
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "target_folder": preview.target_folder,
        "trigger": trigger,
        "records": records,
        "skipped": skipped,
        "undone": False,
    }
    if records:
        append_history(session)
    return session


def load_history() -> list[dict[str, Any]]:
    path = history_file_path()
    try:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
    except Exception:
        pass
    return []


def save_history(sessions: list[dict[str, Any]]) -> None:
    path = history_file_path()
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(sessions[:50], indent=2), encoding="utf-8")
    os.replace(tmp, path)


def append_history(session: dict[str, Any]) -> None:
    history = load_history()
    history.insert(0, session)
    save_history(history)


def undo_session(session_id: str) -> dict[str, Any]:
    """Restore moved files from a saved session and remove empty category folders."""
    history = load_history()
    target_session = next((s for s in history if s["id"] == session_id), None)
    if not target_session:
        raise ValueError("Session not found.")
    if target_session.get("undone"):
        raise ValueError("Session has already been undone.")

    restored = 0
    failed: list[str] = []
    touched_dirs: set[Path] = set()

    for rec in reversed(target_session.get("records", [])):
        current = Path(rec["to"])
        original = Path(rec["from"])
        if not current.exists():
            failed.append(f"Missing: {rec['name']}")
            continue

        touched_dirs.add(current.parent)
        restore_dst = (
            safe_destination(original.parent, rec["name"], rec.get("is_dir", False))
            if original.exists()
            else original
        )
        try:
            shutil.move(str(current), str(restore_dst))
            restored += 1
        except OSError as exc:
            failed.append(f"{rec['name']}: {exc}")

    for folder in touched_dirs:
        try:
            if folder.exists() and not any(folder.iterdir()):
                folder.rmdir()
        except OSError:
            pass

    if restored > 0 or not failed:
        target_session["undone"] = True
        save_history(history)

    return {"session_id": session_id, "restored": restored, "failed": failed}
