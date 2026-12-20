import csv
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def only_modified_test():
    if len(sys.argv) != 2:
        return None
    diff = subprocess.run(
        ["git", "diff", "--name-status", "--no-renames", "-z", sys.argv[1], "HEAD", "--"],
        stdout=subprocess.PIPE,
    )
    if diff.returncode == 0:
        match diff.stdout.split(b"\0"):
            case [b"M", path, b""]:
                return path
    return None


def check_served_files(root):
    expected = {}
    with (root / "toolkit/served-manifest.tsv").open(encoding="utf-8", newline="") as manifest:
        for row in csv.DictReader(manifest, delimiter="\t"):
            name = row["path"]
            if not name or name in expected:
                sys.exit(f"Invalid or duplicate served path: {name!r}")
            expected[name] = row["sha256"]
    if not expected:
        sys.exit("Empty served manifest")

    room = root / "data-room"
    actual = {}
    for path in room.rglob("*"):
        name = path.relative_to(room).as_posix()
        if path.is_symlink():
            sys.exit(f"Served file mismatch: {name} is a symbolic link")
        if path.is_file() and name != "_headers":
            with path.open("rb") as stream:
                actual[name] = hashlib.file_digest(stream, "sha256").hexdigest()

    for name in sorted(expected.keys() | actual.keys()):
        if name not in actual or actual[name] != expected.get(name):
            sys.exit(f"Served file mismatch: {name}")
    print(f"Verified {len(expected)} served files.")


root = Path("browser/tansy")
score = root / "toolkit/test_score.py"
generator = root / "generator/test_generator.py"
python = [sys.executable, "-I", "-B"]
changed = only_modified_test()

if changed != bytes(generator):
    subprocess.run([*python, score, root / "case/score-key.json"], check=True)

if changed != bytes(score):
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        shutil.copytree(root / "generator", work, dirs_exist_ok=True)
        shutil.copytree(root / "case", work / "cases/pub-tansy")
        shutil.copytree(root / "data-room", work / "dist/pub-tansy")
        subprocess.run([*python, generator.name], cwd=work, check=True)
        if changed != bytes(generator):
            print("Checking the archived data room with a test deployment configuration.", flush=True)
            with (work / "wrangler.pub-tansy.jsonc").open("x", encoding="utf-8") as fixture:
                json.dump({
                    "name": "akw-data-room",
                    "compatibility_date": "2026-11-01",
                    "assets": {"directory": "dist/pub-tansy", "not_found_handling": "404-page"},
                }, fixture)
            subprocess.run([*python, "check.py", "--case", "pub-tansy"], cwd=work, check=True)
            check_served_files(root)
