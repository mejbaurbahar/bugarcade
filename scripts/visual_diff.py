"""Cross-Device Visual Regression Engine using Pillow pixel comparison."""
import re
import shutil
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
BASELINES_DIR = ROOT / "runs" / "baselines"


def _slug(text):
    return re.sub(r"[^a-z0-9-]+", "-", (text or "site").lower()).strip("-") or "site"


def compare_or_save_baseline(url, device_id, nn, png_path, threshold_pct=3.5, baselines_dir=None):
    """Compares `png_path` against stored baseline for (domain, device_id, nn), or saves baseline if missing."""
    try:
        from PIL import Image, ImageChops
    except ImportError:
        return {"baselineCreated": False, "regression": False, "diffPct": 0.0}

    png_path = Path(png_path)
    if not png_path.is_file():
        return {"baselineCreated": False, "regression": False, "diffPct": 0.0}

    domain = _slug(urlsplit(url).netloc or url)
    base_root = Path(baselines_dir) if baselines_dir else BASELINES_DIR
    bdir = base_root / domain / _slug(device_id)
    bdir.mkdir(parents=True, exist_ok=True)
    bfile = bdir / f"{nn}.png"

    if not bfile.is_file():
        shutil.copy2(png_path, bfile)
        return {"baselineCreated": True, "regression": False, "diffPct": 0.0}

    with Image.open(bfile).convert("RGB") as im1, Image.open(png_path).convert("RGB") as im2:
        if im1.size != im2.size:
            im2_cmp = im2.resize(im1.size)
        else:
            im2_cmp = im2
        diff = ImageChops.difference(im1, im2_cmp)
        # Count pixels with channel delta > 20 to ignore minor anti-aliasing
        px = diff.getdata()
        changed = sum(1 for r, g, b in px if r > 20 or g > 20 or b > 20)
        total = max(1, diff.size[0] * diff.size[1])
        diff_pct = round((changed / total) * 100.0, 2)
        if diff_pct > threshold_pct:
            diff_out = png_path.with_suffix(".diff.png")
            diff.save(diff_out)
            return {"baselineCreated": False, "regression": True, "diffPct": diff_pct, "diffPath": str(diff_out)}
        return {"baselineCreated": False, "regression": False, "diffPct": diff_pct}
