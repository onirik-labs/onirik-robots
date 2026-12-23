"""Files that are made from the sources: bring a folder up to date, or say which files are not."""
import hashlib
from pathlib import Path


def sync(root, wanted, owned=()):
    """Write the files that differ from wanted, a mapping from path to bytes. In the owned folders any other file goes away.

    Returns the paths of the files that were written or removed."""
    root, changed = Path(root), []
    for name, data in wanted.items():
        file = root / name
        if not file.is_file() or file.read_bytes() != data:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
            changed.append(name)
    for name in _left_over(root, wanted, owned):
        (root / name).unlink()
        changed.append(name)
    return changed


def problems(root, hashes, owned=()):
    """One line per file that is missing, left over, or has another hash than in hashes, a mapping from path to SHA-256."""
    root, found = Path(root), []
    for name, digest in hashes.items():
        if not (root / name).is_file():
            found.append(f"{name}: missing")
        elif sha256((root / name).read_bytes()) != digest:
            found.append(f"{name}: not what make generate writes")
    return found + [f"{name}: make generate does not make this file" for name in _left_over(root, hashes, owned)]


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def _left_over(root, wanted, owned):
    present = {file.relative_to(root).as_posix() for folder in owned for file in files(root / folder)}
    return sorted(present - wanted.keys())


def files(folder):
    """Everything in a folder except folders; a link to a folder counts, because git keeps it."""
    return [file for file in folder.rglob("*") if file.is_symlink() or not file.is_dir()]
