#!/usr/bin/env python3
"""
Extract all game items from ItemCfg.json and their WebP icons from the PC client
into data/items.json and game-dump/items-webp/.
"""
from __future__ import annotations

import concurrent.futures
import json
import os
from pathlib import Path
from PIL import Image
import UnityPy

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"

REPO_ROOT = Path(__file__).resolve().parent.parent
PC_WIN_ROOT = Path(
    r"E:\games\AetherGazerLauncher\AetherGazer\AetherGazer_Data\StreamingAssets\Windows"
)
ASSET_HASH_PATH = PC_WIN_ROOT / "AssetHash_Info.bytes"
ITEM_CFG_PATH = REPO_ROOT / "game-dump" / "json" / "ItemCfg.json"
OUT_IMG_DIR = REPO_ROOT / "game-dump" / "items-webp"
OUT_JSON = REPO_ROOT / "data" / "items.json"

TYPE_CATEGORY = {
    1: ("currency", "货币与点数"),
    17: ("currency", "货币与点数"),
    19: ("currency", "货币与点数"),
    4: ("stamina", "冷却剂与体力"),
    5: ("pack", "补给与礼包"),
    6: ("material", "养成与材料"),
    10: ("gift", "好感礼物"),
    12: ("decor", "头像框与装饰"),
    22: ("decor", "头像框与装饰"),
    23: ("decor", "头像框与装饰"),
    26: ("decor", "头像框与装饰"),
    28: ("decor", "头像框与装饰"),
    13: ("sticker", "贴纸与表情"),
    18: ("sticker", "贴纸与表情"),
    20: ("sticker", "贴纸与表情"),
    21: ("sticker", "贴纸与表情"),
    25: ("sticker", "贴纸与表情"),
    16: ("fun", "趣味玩法道具"),
    27: ("fun", "趣味玩法道具"),
    7: ("sigil_piece", "刻印装备件"),
}


def load_asset_index() -> tuple[dict[str, str], dict[str, str]]:
    ah = json.loads(ASSET_HASH_PATH.read_text(encoding="utf-8"))
    assets = {line.split("|")[0].lower(): line.split("|")[1] for line in ah["assetHashList"] if "|" in line}
    by_stem: dict[str, str] = {}
    for lp in sorted(assets):
        if lp.startswith("textureconfig/") and lp.endswith(".ys"):
            by_stem.setdefault(lp.rsplit("/", 1)[-1][:-3], lp)
    return assets, by_stem


def resolve_bundle_hash(icon_id: str, assets: dict[str, str], by_stem: dict[str, str]) -> str:
    low = icon_id.lower()
    for folder in (
        "textureconfig/item_l/",
        "textureconfig/item_s/",
        "textureconfig/polyhedronitem/artifact/",
        "textureconfig/character/itemshead/",
    ):
        h = assets.get(f"{folder}{low}.ys")
        if h:
            return h
    lp = by_stem.get(low)
    return assets.get(lp, "") if lp else ""


def extract_one_icon(task: tuple[str, str]) -> tuple[str, str]:
    icon_id, bhash = task
    out_name = f"{icon_id}.webp"
    out_path = OUT_IMG_DIR / out_name
    if out_path.is_file() and out_path.stat().st_size > 100:
        return icon_id, f"images/items/{out_name}"

    ys = PC_WIN_ROOT / bhash[0] / bhash[1] / f"{bhash}.ys"
    if not ys.is_file():
        return icon_id, ""
    raw = ys.read_bytes()
    idx = raw.find(b"UnityFS")
    if idx < 0:
        return icon_id, ""
    try:
        env = UnityPy.load(raw[idx:])
        for obj in env.objects:
            if obj.type.name == "Texture2D":
                tex = obj.read()
                rgba = tex.image.convert("RGBA")
                if max(rgba.size) > 144:
                    rgba.thumbnail((144, 144), Image.Resampling.LANCZOS)
                rgba.save(out_path, format="WEBP", quality=88, method=6)
                return icon_id, f"images/items/{out_name}"
    except Exception:
        pass
    return icon_id, ""


def main() -> None:
    OUT_IMG_DIR.mkdir(parents=True, exist_ok=True)
    assets, by_stem = load_asset_index()
    icfg = json.loads(ITEM_CFG_PATH.read_text(encoding="utf-8"))

    raw_items = []
    tasks_map: dict[str, str] = {}

    for k, v in icfg.items():
        if not k.isdigit() or not isinstance(v, dict):
            continue
        name = str(v.get("name") or "").strip()
        if not name or "测试" in name or "文案预留" in name:
            continue
        iid = int(v["id"])
        icon_id = str(v.get("icon") or iid).strip()
        if icon_id and icon_id not in tasks_map:
            bh = resolve_bundle_hash(icon_id, assets, by_stem)
            if bh:
                tasks_map[icon_id] = bh
        raw_items.append(v)

    print(f"Filtered items={len(raw_items)}, unique icon bundles={len(tasks_map)}")
    icon_urls: dict[str, str] = {}
    workers = min(8, max(2, os.cpu_count() or 4))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for icon_id, url in ex.map(extract_one_icon, tasks_map.items()):
            if url:
                icon_urls[icon_id] = url

    items_out = []
    cat_order = {
        "currency": 0,
        "stamina": 1,
        "material": 2,
        "gift": 3,
        "pack": 4,
        "decor": 5,
        "sticker": 6,
        "fun": 7,
        "sigil_piece": 8,
    }
    for v in raw_items:
        iid = int(v["id"])
        tid = int(v.get("type") or 0)
        cat_key, cat_name = TYPE_CATEGORY.get(tid, ("other", "其他道具"))
        icon_id = str(v.get("icon") or iid).strip()
        items_out.append({
            "id": iid,
            "name": str(v.get("name") or "").strip(),
            "category": cat_key,
            "categoryName": cat_name,
            "rare": int(v.get("display_rare") or v.get("rare") or 0),
            "desc": str(v.get("desc") or "").strip(),
            "icon": icon_urls.get(icon_id, ""),
        })

    items_out.sort(key=lambda x: (cat_order.get(x["category"], 9), -x["rare"], x["id"]))
    OUT_JSON.write_text(json.dumps(items_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with_icon = sum(1 for x in items_out if x["icon"])
    print(f"Built data/items.json: {len(items_out)} items ({with_icon} with icons), {len(icon_urls)} WebP files")


if __name__ == "__main__":
    main()
