#!/usr/bin/env python3
"""組出要發布的 _site，並替程式檔加上版本號，手機才不會拿到舊的暫存檔。資料更新不會改變版本號。"""
import hashlib, re, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
out = Path(sys.argv[1] if len(sys.argv) > 1 else "_site")
code = [*sorted(ROOT.glob("*.html")), ROOT / "sw.js", ROOT / "manifest.webmanifest", *sorted((ROOT / "assets").iterdir())]
ver = hashlib.sha256(b"".join(p.read_bytes() for p in code)).hexdigest()[:10]
shutil.rmtree(out, ignore_errors=True)
out.mkdir(parents=True)
for p in ROOT.glob("*.html"):
    s = p.read_text("utf-8").replace('name="radar-version" content="dev"', f'name="radar-version" content="{ver}"')
    s = re.sub(r'(assets/(?:app\.js|style\.css))"', rf'\1?v={ver}"', s)
    assert s.count(ver) == 3, p
    (out / p.name).write_text(s, "utf-8")
for n in ("sw.js", "manifest.webmanifest"):
    shutil.copy(ROOT / n, out)
for d in ("assets", "data"):
    shutil.copytree(ROOT / d, out / d)
print("版本", ver)
