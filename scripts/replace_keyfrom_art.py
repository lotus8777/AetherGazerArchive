#!/usr/bin/env python3
"""Convert matched 84 HD keyfrom PNGs from asset pack into trimmed RGBA WebP files."""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from PIL import Image

REPO_DIR = Path(r"d:\GitHub\AetherGazerArchive")
PACK_KEYFROM_DIR = Path(r"F:\深空之眼美术素材包\钥从立绘")
OUT_DIR = REPO_DIR / "game-dump" / "keyfrom-art-webp"


def base_id(name: str) -> str:
    stem = Path(name).stem
    return re.sub(r"\s*#\d+$", "", stem).strip()


def convert_one(slug: str, src_path: Path, dst_path: Path) -> tuple[str, tuple[int, int], int]:
    with Image.open(src_path) as im:
        rgba = im.convert("RGBA")
        bbox = rgba.getbbox()
        if bbox:
            pad = max(8, int(max(rgba.size) * 0.02))
            left = max(0, bbox[0] - pad)
            top = max(0, bbox[1] - pad)
            right = min(rgba.width, bbox[2] + pad)
            bottom = min(rgba.height, bbox[3] + pad)
            rgba = rgba.crop((left, top, right, bottom))

        max_side = max(rgba.size)
        if max_side > 1200:
            scale = 1200.0 / max_side
            new_size = (max(1, int(round(rgba.width * scale))), max(1, int(round(rgba.height * scale))))
            rgba = rgba.resize(new_size, Image.Resampling.LANCZOS)

        dst_path.parent.mkdir(parents=True, exist_ok=True)
        rgba.save(dst_path, format="WEBP", quality=88, method=6)
        return slug, rgba.size, dst_path.stat().st_size


def main() -> None:
    mods = json.loads((REPO_DIR / "data" / "modifiers.json").read_text(encoding="utf-8"))
    hero = json.loads((REPO_DIR / "game-dump" / "json" / "HeroCfg.json").read_text(encoding="utf-8"))
    ws = json.loads((REPO_DIR / "game-dump" / "json" / "WeaponServantCfg.json").read_text(encoding="utf-8"))

    hero_by_fullname: dict[str, str] = {}
    for hid, h in hero.items():
        if not isinstance(h, dict):
            continue
        nm, sf = (h.get("name") or "").strip(), (h.get("suffix") or "").strip()
        if nm and sf:
            real_id = str(h.get("id", hid))
            hero_by_fullname[f"{nm}·{sf}"] = real_id
            hero_by_fullname[f"{sf}·{nm}"] = real_id

    ws_id_by_hid: dict[str, str] = {}
    for sid, sv in ws.items():
        if not isinstance(sv, dict):
            continue
        for eff in sv.get("effect") or []:
            if isinstance(eff, int) and eff >= 100000:
                ws_id_by_hid[str(eff // 100)] = str(sid)

    kf_files: dict[str, list[Path]] = {}
    for f in PACK_KEYFROM_DIR.glob("*.png"):
        kf_files.setdefault(base_id(f.name), []).append(f)

    jobs: list[tuple[str, Path, Path]] = []
    missing: list[str] = []
    for m in mods:
        slug = m["slug"]
        hid = next((str(e["value"]).strip() for e in m.get("archive", []) if e.get("label") == "ID"), "")
        if not hid or hid not in hero:
            hid = hero_by_fullname.get(m["name"], "")
        sid = ws_id_by_hid.get(hid, "")
        cands = kf_files.get(sid, []) if sid else []
        if not cands:
            missing.append(f"{m['name']} (hid={hid}, sid={sid})")
            continue
        best = max(cands, key=lambda p: p.stat().st_size)
        jobs.append((slug, best, OUT_DIR / f"keyfrom-{slug}.webp"))

    if missing:
        raise RuntimeError(f"Missing {len(missing)} keyfrom illustrations: {missing[:5]}")

    results = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(convert_one, s, src, dst) for s, src, dst in jobs]
        for fut in as_completed(futs):
            results.append(fut.result())

    total_mb = sum(sz for _, _, sz in results) / (1024 * 1024)
    print(f"Converted: {len(results)}/{len(mods)}, total={total_mb:.2f} MB")
    for slug, dims, sz in sorted(results)[:5]:
        print(f"  {slug}: {dims[0]}x{dims[1]} ({sz // 1024} KB)")


if __name__ == "__main__":
    main()
