"""§6.3 — notation.md must carry an equation->function map, and every mapped
function must exist. A map that names a function that has been renamed is worse
than no map: it certifies a correspondence that no longer holds."""
from __future__ import annotations
import importlib, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
nb = ROOT / "math" / "notation_v01.md"
if not nb.exists():
    print("spec   : FAIL -- notation.md missing (§6.3 requires the equation->function map)")
    sys.exit(1)
rows = re.findall(r"\|\s*`([^`]+)`\s*\|\s*`([\w.]+)`\s*\|", nb.read_text())
if not rows:
    print("spec   : FAIL -- notation.md has no equation->function rows")
    sys.exit(1)
missing = []
for eq, fn in rows:
    # Walk the longest importable prefix, then follow attributes. A map row may
    # name module.Class.method, not just module.function.
    parts = fn.split(".")
    obj, k = None, 0
    for k in range(len(parts), 0, -1):
        try:
            obj = importlib.import_module(".".join(parts[:k]))
            break
        except ModuleNotFoundError:
            obj = None
    if obj is None:
        missing.append(f"{eq} -> {fn} (no importable module prefix)")
        continue
    ok = True
    for attr in parts[k:]:
        if not hasattr(obj, attr):
            ok = False
            missing.append(f"{eq} -> {fn} (missing attribute {attr!r})")
            break
        obj = getattr(obj, attr)
    if not ok:
        continue
if missing:
    print(f"spec   : FAIL -- {len(missing)} mapping(s) do not resolve")
    for m in missing:
        print("        ", m)
    sys.exit(1)
print(f"spec   : PASS -- {len(rows)} equation->function mappings all resolve")
