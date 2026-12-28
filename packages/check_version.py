"""One version everywhere: server.json, npm and Python (and the release tag, when given). Run: python packages/check_version.py [v0.6.0]"""
import json
import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
found = {
    "server.json": json.loads((root / "server.json").read_text())["version"],
    "packages/npm/package.json": json.loads((root / "packages/npm/package.json").read_text())["version"],
    "packages/npm/index.js": re.search(r'VERSION = "(.+?)"', (root / "packages/npm/index.js").read_text())[1],
    "packages/python": re.search(r'__version__ = "(.+?)"', (root / "packages/python/arbit_agent/__init__.py").read_text())[1],
}
if len(sys.argv) > 1:
    found["tag"] = sys.argv[1].removeprefix("v")
print(found)
sys.exit(len(set(found.values())) != 1 and "The versions differ")
