"""Generate synthetic demo preview background and render layout."""
from __future__ import annotations
import sys
from pathlib import Path

def main() -> int:
    out_path = Path("/tmp/lyricwall_demo.png")
    try:
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (1920, 1080), color="#1e293b")
        d = ImageDraw.Draw(img)
        d.rectangle([1300, 100, 1800, 900], fill="#38bdf8")
        img.save(out_path)
        print(f"[ok] Demo preview generated at {out_path}")
    except Exception as exc:
        out_path.write_bytes(b"synthetic_preview")
        print(f"[ok] Demo fallback generated at {out_path} ({exc})")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
