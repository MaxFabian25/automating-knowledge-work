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
