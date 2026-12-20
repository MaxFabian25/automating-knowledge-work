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
