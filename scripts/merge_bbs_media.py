#!/usr/bin/env python3
"""Merge harvested BBS skins & wallpapers into data/skins.json, data/modifiers.json, and data/wallpapers.json."""

from __future__ import annotations

import json
from pathlib import Path

BASE_DIR = Path(r"D:\GitHub\AetherGazerArchive")
DATA_DIR = BASE_DIR / "data"
MANIFEST = BASE_DIR / "game-dump" / "bbs_media_manifest.json"


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

    # 1. Merge into data/skins.json & data/modifiers.json
    skins_path = DATA_DIR / "skins.json"
    skins = json.loads(skins_path.read_text(encoding="utf-8"))
    existing_names = {s["name"] for s in skins}

    mods_path = DATA_DIR / "modifiers.json"
    mods = json.loads(mods_path.read_text(encoding="utf-8"))
    mod_by_slug = {m["slug"]: m for m in mods}

    added_skins = 0
    added_mod_skins = 0
    for sk in manifest.get("skins") or []:
        if sk["name"] not in existing_names:
            skins.insert(0, {
                "name": sk["name"],
                "faction": sk["faction"],
                "image": sk["image"],
                "modifierName": sk["modifierName"],
                "modifierSlug": sk["modifierSlug"],
                "obtain": sk.get("obtain") or "官方换装",
            })
            existing_names.add(sk["name"])
            added_skins += 1

        mod = mod_by_slug.get(sk["modifierSlug"])
        if mod is not None:
            mskins = mod.setdefault("skins", [])
            captions = {x.get("caption") for x in mskins}
            imgs = {x.get("image") for x in mskins}
            if sk["name"] not in captions and sk["image"] not in imgs:
                mskins.append({"image": sk["image"], "caption": sk["name"]})
                added_mod_skins += 1

    skins_path.write_text(json.dumps(skins, ensure_ascii=False, indent=2), encoding="utf-8")
    mods_path.write_text(json.dumps(mods, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. Merge into data/wallpapers.json
    wp_path = DATA_DIR / "wallpapers.json"
    wps = [c for c in json.loads(wp_path.read_text(encoding="utf-8")) if c["id"] not in ("bbs-pc", "bbs-mobile")]
    pc_items = manifest.get("wallpapers_pc") or []
    mb_items = manifest.get("wallpapers_mobile") or []
    if pc_items:
        wps.append({"id": "bbs-pc", "name": "官方版本壁纸 · 横屏", "items": pc_items})
    if mb_items:
        wps.append({"id": "bbs-mobile", "name": "官方版本壁纸 · 竖屏", "items": mb_items})

    wp_path.write_text(json.dumps(wps, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Merged: +{added_skins} skins (total {len(skins)}), +{added_mod_skins} modifier skins, +PC={len(pc_items)}, +Mobile={len(mb_items)}")


if __name__ == "__main__":
    main()
