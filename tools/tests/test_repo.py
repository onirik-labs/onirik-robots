"""The repository stays small, so that everybody can clone and run it, and it is public."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LARGEST = 1_700_000  # bytes. The largest file today is the STEP file of K6.1, 1.60 MB with the end caps and the printed lidar plate (K6 had 0.97 MB)
HOME = re.compile(rb"/(?:Users|home)/[A-Za-z0-9._-]+/")  # a home folder, and in it a login


def _tracked():
    names = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True, text=True).stdout.split("\0")
    return [name for name in names if name and (ROOT / name).is_file()]


def test_no_heavy_files():
    sizes = {name: (ROOT / name).stat().st_size for name in _tracked()}
    assert sizes
    heavy = {name: size for name, size in sizes.items() if size > LARGEST}
    assert not heavy, f"put large files somewhere else, or make them smaller: {heavy}"


def test_no_home_folders():
    # Built files too: a .wasm keeps the paths of its sources (see simulation/browser/navwasm/build.sh)
    found = [name for name in _tracked() if HOME.search((ROOT / name).read_bytes())]
    assert not found, f"these files name a home folder: {found}"
