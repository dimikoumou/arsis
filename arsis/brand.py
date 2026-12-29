"""The name, and where the app keeps its own files. Rename the app here (and APP_NAME in build.command)."""
import glob
import os
import shutil

NAME = "Arsis"
VERSION = "1.10.0"
# Everything the app remembers. Never inside the app itself: replacing the app keeps your history.
DATA = os.environ.get("ARSIS_DATA") or os.path.expanduser("~/Library/Application Support/Arsis")
LOGS = os.environ.get("ARSIS_LOGS") or os.path.expanduser("~/Library/Logs/Arsis")


def _bring_history(new: str, old: str) -> None:
    """The app was called Pad Four until 1.1: take over what it remembered. Copied, so nothing is lost."""
    if os.path.isdir(new) or not os.path.isdir(old):
        return
    tmp = new + ".copying"
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(old, tmp, ignore=shutil.ignore_patterns("working", "*.tmp"))
    for x in glob.glob(os.path.join(tmp, "**", "*PadFour.xml"), recursive=True):
        os.rename(x, x.replace("PadFour.xml", "Arsis.xml"))
    os.rename(tmp, new)


if "ARSIS_DATA" not in os.environ:
    _bring_history(DATA, os.path.expanduser("~/Library/Application Support/Pad Four"))
os.makedirs(DATA, exist_ok=True)
