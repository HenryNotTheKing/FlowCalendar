"""Stage an isolated Windows Python from a clean production venv."""
from importlib.metadata import version
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = Path(sys.base_prefix)
TARGET = ROOT / "build-runtime" / "python"


def stage(dest):
    if sys.platform != "win32" or sys.prefix == sys.base_prefix:
        raise SystemExit("Run with the dedicated Windows runtime venv.")
    print("Bundling Internship Catcher", version("internship-catcher"), flush=True)
    for pattern in ("python.exe", "python3*.dll", "vcruntime*.dll", "LICENSE.txt"):
        for file in BASE.glob(pattern):
            shutil.copy2(file, dest)
    for name in ("Lib", "DLLs"):
        shutil.copytree(BASE / name, dest / name, dirs_exist_ok=True, ignore=shutil.ignore_patterns(
            "site-packages", "__pycache__", "*.pyc", "test", "idlelib", "ensurepip", "turtledemo"))
    packages = Path(sys.prefix) / "Lib/site-packages"
    shutil.copytree(packages, dest / "Lib/site-packages", dirs_exist_ok=True, ignore=shutil.ignore_patterns(
        "__pycache__", "*.pyc", "direct_url.json", "pip", "pip-*.dist-info"))
    binary = f"python{sys.version_info.major}{sys.version_info.minor}"
    (dest / (binary + "._pth")).write_text(
        ".\nDLLs\nLib\nLib/site-packages\n../backend\nimport site\n", encoding="ascii")


if __name__ == "__main__":
    TARGET.mkdir(parents=True, exist_ok=True)
    stage(TARGET)
