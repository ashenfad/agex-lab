"""Immutable checkpoints of a closed local kvgit store and its external resources."""

import hashlib
import json
import shutil
from pathlib import Path

from ..pilot import load
from ..runner import save


def hashes(root):
    result = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("External snapshot link")
        if path.is_file() and path != root / "snapshot.json":
            with path.open("rb") as fp:
                result[path.relative_to(root).as_posix()] = hashlib.file_digest(
                    fp, "sha256"
                ).hexdigest()
    return result


def fingerprint(files):
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def seal(root, state):
    """Call only after closing every workspace and its store."""
    if (root / "snapshot.json").exists():
        raise FileExistsError(root)
    save(root / "state.json", state)
    files = hashes(root)
    key = fingerprint(files)
    save(root / "snapshot.json", {"files": files, "digest": key})
    return key


def verify(root, expected=None):
    manifest = load(root / "snapshot.json")
    files = hashes(root)
    key = fingerprint(files)
    if (
        files != manifest["files"]
        or key != manifest["digest"]
        or (expected and expected != key)
    ):
        raise ValueError(f"Checkpoint mismatch at {root}")
    return key


def restore(source: Path, destination: Path, expected=None):
    """Always branch to a new path. Never open the archived database in place."""
    key = verify(source, expected)
    if source.resolve() in destination.resolve().parents:
        raise ValueError("Cannot restore inside the checkpoint")
    shutil.copytree(source, destination)
    verify(destination, key)
    (destination / "snapshot.json").unlink()
    return load(destination / "state.json")
