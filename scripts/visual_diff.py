"""Cross-Device Visual Regression Engine using Pillow pixel comparison."""
import os
import re
import shutil
import threading
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
BASELINES_DIR = ROOT / "runs" / "baselines"
_LOCKS = {}
_LOCKS_GUARD = threading.Lock()


def _lock_for(key):
    with _LOCKS_GUARD:
        if key not in _LOCKS:
            _LOCKS[key] = threading.Lock()
        return _LOCKS[key]


def _slug(text):
    return re.sub(r"[^a-z0-9-]+", "-", (text or "site").lower()).strip("-") or "site"


def _atomic_copy(src, dst):
    tmp = dst.with_suffix(".tmp.png")
    shutil.copy2(src, tmp)
    os.replace(tmp, dst)


def compare_or_save_baseline(
    url,
    device_id,
    nn,
    png_path,
    threshold_pct=3.5,
    baselines_dir=None,
    run_status="completed",
    load_err=None,
    init_baselines=True,
    update_baselines=False,
):
    """Compares `png_path` against stored baseline for (domain, device_id, nn), or saves baseline safely."""
    try:
        from PIL import Image, ImageChops
    except ImportError:
        return {"baselineCreated": False, "regression": False, "diffPct": 0.0}

    png_path = Path(png_path)
    if not png_path.is_file() or png_path.stat().st_size == 0:
        return {"baselineCreated": False, "regression": False, "diffPct": 0.0}

    can_write_baseline = (run_status == "completed") and not load_err
    domain = _slug(urlsplit(url).netloc or url)
    dev_slug = _slug(device_id)
    base_root = Path(baselines_dir) if baselines_dir else BASELINES_DIR
    bdir = base_root / domain / dev_slug
    bdir.mkdir(parents=True, exist_ok=True)
    bfile = bdir / f"{nn}.png"

    with _lock_for((domain, dev_slug, nn)):
        if not bfile.is_file():
            if can_write_baseline and init_baselines:
                _atomic_copy(png_path, bfile)
                return {"baselineCreated": True, "regression": False, "diffPct": 0.0}
            return {"baselineCreated": False, "regression": False, "diffPct": 0.0}

        with Image.open(bfile).convert("RGB") as im1, Image.open(png_path).convert("RGB") as im2:
            im2_cmp = im2.resize(im1.size) if im1.size != im2.size else im2
            diff = ImageChops.difference(im1, im2_cmp)
            px = diff.get_flattened_data() if hasattr(diff, "get_flattened_data") else diff.getdata()
            changed = sum(1 for r, g, b in px if r > 20 or g > 20 or b > 20)
            total = max(1, diff.size[0] * diff.size[1])
            diff_pct = round((changed / total) * 100.0, 2)
            if update_baselines and can_write_baseline:
                _atomic_copy(png_path, bfile)
            if diff_pct > threshold_pct:
                diff_out = png_path.with_suffix(".diff.png")
                diff.save(diff_out)
                return {"baselineCreated": False, "regression": True, "diffPct": diff_pct, "diffPath": str(diff_out)}
            return {"baselineCreated": False, "regression": False, "diffPct": diff_pct}
