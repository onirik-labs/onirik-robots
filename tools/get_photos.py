#!/usr/bin/env python3
"""Get the photos of the build guide. They are never in git here (owner, 2026-12-14): they are in a private repository, and this program
copies the folder build/ of one commit of it into docs/src/photos/build. The commit is named here, so every build gets the same photos.
It needs read access to that repository, and it changes nothing there. A photo of the folder that the commit does not have stays."""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "git@github.com:onirik-labs/onirik-v0-photos.git"  # PHOTOS_REPO=<address> takes them from another place, for example over HTTPS
REV = "ae9265fb8bdd9193a462c2411d5b6bec5fea2c72"  # the commit of that repository; write the new one here when a photo is added
STAMP = "rev"  # docs/src/photos/rev: the commit that the folder has. Beside build/, because every file in build/ counts as a photo


def git(folder: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(f"git {args[0]} failed: {done.stderr.strip().splitlines()[-1] if done.stderr.strip() else done.returncode}")
    return done.stdout.strip()


def get(repo: str, rev: str, out: Path) -> int:
    """Copy build/ of that commit into out, and return how many files. Only that one commit comes over the network."""
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        git(folder, "init", "-q")
        git(folder, "fetch", "-q", "--depth", "1", repo, rev)
        if (got := git(folder, "rev-parse", "FETCH_HEAD")) != rev:
            raise SystemExit(f"asked for commit {rev} and got {got}")
        git(folder, "checkout", "-q", "FETCH_HEAD", "--", "build")
        files = sorted(file for file in (folder / "build").iterdir() if file.is_file())
        if not files:
            raise SystemExit(f"commit {rev} has no photos in build/")
        out.mkdir(parents=True, exist_ok=True)
        for file in files:
            shutil.copy2(file, out / file.name)
    return len(files)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", default=os.environ.get("PHOTOS_REPO") or REPO, help="the repository that has the photos")
    parser.add_argument("--rev", default=REV, help="its commit")
    parser.add_argument("--out", type=Path, default=ROOT / "docs/src/photos/build")
    args = parser.parse_args()
    stamp = args.out.parent / STAMP
    if stamp.is_file() and stamp.read_text(encoding="utf-8").strip() == args.rev and any(args.out.glob("*")):
        print(f"the photos of commit {args.rev[:7]} are already in {args.out}")
        return
    count = get(args.repo, args.rev, args.out)
    stamp.write_text(args.rev + "\n", encoding="utf-8")
    print(f"{count} photos of commit {args.rev[:7]} are in {args.out}")


if __name__ == "__main__":
    sys.exit(main())
