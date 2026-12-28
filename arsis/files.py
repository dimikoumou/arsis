"""Which files are music."""
import os

AUDIO = (".mp3", ".wav", ".aiff", ".aif", ".flac", ".m4a")


def _collect(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                for f in sorted(files):
                    if f.lower().endswith(AUDIO) and not f.startswith("._"):
                        yield os.path.join(root, f)
        else:
            yield p
