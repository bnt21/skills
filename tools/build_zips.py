#!/usr/bin/env python3
"""Build one upload-ready ZIP per skill into zips/.

The Claude apps expect the skill's folder at the top of the ZIP with SKILL.md inside it
(a SKILL.md at the ZIP root is not recognized). Run from anywhere: python3 tools/build_zips.py
"""
import os, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "zips")
SKIP_DIRS = {"__pycache__", "node_modules", "evals"}
os.makedirs(OUT, exist_ok=True)
for plugin in sorted(os.listdir(os.path.join(ROOT, "plugins"))):
    skills = os.path.join(ROOT, "plugins", plugin, "skills")
    if not os.path.isdir(skills):
        continue
    for name in sorted(os.listdir(skills)):
        src = os.path.join(skills, name)
        if not os.path.isfile(os.path.join(src, "SKILL.md")):
            continue
        out = os.path.join(OUT, name + ".zip")
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for d, dirs, files in os.walk(src):
                dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
                for f in sorted(files):
                    if f == ".DS_Store":
                        continue
                    p = os.path.join(d, f)
                    z.write(p, os.path.join(name, os.path.relpath(p, src)))
        print(f"{name}.zip  {os.path.getsize(out) / 1024:.0f} KB")
