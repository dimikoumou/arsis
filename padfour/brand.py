"""The name, and where the app keeps its own files. Rename the app here (and APP_NAME in build.command)."""
import os

NAME = "Pad Four"
VERSION = "1.0.0"
# Everything the app remembers. Never inside the app itself: replacing the app keeps your history.
DATA = os.environ.get("PADFOUR_DATA") or os.path.expanduser("~/Library/Application Support/Pad Four")
LOGS = os.environ.get("PADFOUR_LOGS") or os.path.expanduser("~/Library/Logs/Pad Four")
os.makedirs(DATA, exist_ok=True)
