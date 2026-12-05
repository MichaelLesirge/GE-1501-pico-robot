import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROBOT_DIR = Path(__file__).parent / "robot"


def stage(destination: Path) -> int:
    """Copy robot/'s .py files into `destination`, keeping the folder layout. Returns how many."""
    count = 0
    for source in ROBOT_DIR.rglob("*.py"):
        relative = source.relative_to(ROBOT_DIR)
        if any(part.startswith(".") or part == "__pycache__" for part in relative.parts):
            continue
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        count += 1
    return count


def mpremote(*args: str, cwd: Path) -> None:
    subprocess.run([sys.executable, "-m", "mpremote", *args], cwd=cwd, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--wipe", action="store_true", help="delete everything on the Pico before copying")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as staging:
        staging_dir = Path(staging)
        print(f"Copying {stage(staging_dir)} files to the Pico")
        if args.wipe:
            mpremote("rm", "-r", ":", cwd=staging_dir)
        mpremote("cp", "-r", ".", ":", "+", "reset", cwd=staging_dir)


if __name__ == "__main__":
    main()
