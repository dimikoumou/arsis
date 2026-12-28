"""Collect the licence texts of everything inside the app: credits.py <site-packages> <out file>"""
import importlib.metadata as md
import os
import sys

sp, out = sys.argv[1:3]
NAMES = ("licen", "copying", "notice", "authors")
parts = [open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "LICENSES.md"), encoding="utf-8").read()]
missing = []
for d in sorted(md.distributions(path=[sp]), key=lambda d: d.metadata["Name"].lower()):
    texts = []
    for f in d.files or []:
        if any(n in os.path.basename(str(f)).lower() for n in NAMES) and not str(f).endswith((".py", ".pyc", ".so")):
            try:
                texts.append(d.locate_file(f).read_text(encoding="utf-8", errors="replace").strip())
            except OSError:
                pass
    name = f"{d.metadata['Name']} {d.version}"
    said = d.metadata.get("License-Expression") or (d.metadata.get("License") or "").split("\n")[0][:80]
    if not texts:
        missing.append(name)
    parts.append(f"{'=' * 78}\n{name}   {said}\n{'=' * 78}\n" + "\n\n".join(dict.fromkeys(texts)))
bad = [p.split("\n")[1] for p in parts[1:] if any(x in p.split("\n")[1].lower() for x in ("nc-", "noncommercial", "gpl-3", "agpl"))]
if bad:
    sys.exit("not allowed in a paid app: " + "; ".join(bad))
with open(out, "w", encoding="utf-8") as f:
    f.write("\n\n\n".join(parts) + "\n")
print(f"     credits: {len(parts) - 1} libraries" + (f", no licence file in: {', '.join(missing)}" if missing else ""))
