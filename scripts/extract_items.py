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

DECOR_TYPES = {12, 13, 18, 23, 25, 26}

TYPE_CATEGORY = {
    1: ("currency", "货币与点数"),
    17: ("currency", "货币与点数"),
    19: ("currency", "货币与点数"),
    4: ("stamina", "冷却剂与体力"),
    5: ("pack", "补给与礼包"),
    6: ("material", "养成与材料"),
    10: ("gift", "好感礼物"),
    20: ("emoji", "聊天表情"),
    21: ("scene", "主界面场景"),
    22: ("title", "个人称号"),
    16: ("fun", "趣味玩法道具"),
    27: ("fun", "趣味玩法道具"),
    28: ("fun", "趣味玩法道具"),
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


def resolve_bundle_hash(tid: int, icon_id: str, assets: dict[str, str], by_stem: dict[str, str]) -> tuple[str, str]:
    low = icon_id.lower()
    if tid == 7:
        for folder in ("textureconfig/equip/icon_l/", "textureconfig/equip/icon_s/"):
            h = assets.get(f"{folder}{low}.ys")
            if h:
                return f"equip_{icon_id}", h
        return f"equip_{icon_id}", ""
    if tid == 13:
        for folder in ("textureconfig/sticker/sticker/", "textureconfig/sticker/sticker_s/", "textureconfig/item_l/"):
            h = assets.get(f"{folder}{low}.ys")
            if h:
                return f"sticker_{icon_id}", h
        lp = by_stem.get(low)
        return f"sticker_{icon_id}", (assets.get(lp, "") if lp else "")

    for folder in (
        "textureconfig/item_l/",
        "textureconfig/item_s/",
        "textureconfig/prizeitem/",
        "textureconfig/frame/",
        "textureconfig/polyhedronitem/artifact/",
        "textureconfig/character/itemshead/",
    ):
        h = assets.get(f"{folder}{low}.ys")
        if h:
            return icon_id, h
    lp = by_stem.get(low)
    return icon_id, (assets.get(lp, "") if lp else "")


def extract_one_icon(task: tuple[str, str]) -> tuple[str, str]:
    out_key, bhash = task
    out_name = f"{out_key}.webp"
    out_path = OUT_IMG_DIR / out_name
    if out_path.is_file() and out_path.stat().st_size > 100:
        return out_key, f"images/items/{out_name}"

    ys = PC_WIN_ROOT / bhash[0] / bhash[1] / f"{bhash}.ys"
    if not ys.is_file():
        return out_key, ""
    raw = ys.read_bytes()
    idx = raw.find(b"UnityFS")
    if idx < 0:
        return out_key, ""
    try:
        env = UnityPy.load(raw[idx:])
        for obj in env.objects:
            if obj.type.name == "Texture2D":
                tex = obj.read()
                rgba = tex.image.convert("RGBA")
                if max(rgba.size) > 144:
                    rgba.thumbnail((144, 144), Image.Resampling.LANCZOS)
                rgba.save(out_path, format="WEBP", quality=88, method=6)
                return out_key, f"images/items/{out_name}"
    except Exception:
        pass
    return out_key, ""


def main() -> None:
    OUT_IMG_DIR.mkdir(parents=True, exist_ok=True)
    assets, by_stem = load_asset_index()
    icfg = json.loads(ITEM_CFG_PATH.read_text(encoding="utf-8"))

    dec_path = REPO_ROOT / "data" / "decorations.json"
    dec_ids: set[int] = set()
    if dec_path.is_file():
        dec_data = json.loads(dec_path.read_text(encoding="utf-8"))
        dec_ids = {int(x["id"]) for x in dec_data.get("items") or []}

    raw_items = []
    tasks_map: dict[str, str] = {}

    for k, v in icfg.items():
        if not k.isdigit() or not isinstance(v, dict):
            continue
        name = str(v.get("name") or "").strip()
        if not name or "测试" in name or "文案预留" in name:
            continue
        iid = int(v["id"])
        tid = int(v.get("type") or 0)
        if tid in DECOR_TYPES or iid in dec_ids:
            continue
        icon_id = str(v.get("icon") or iid).strip()
        if icon_id:
            out_key, bh = resolve_bundle_hash(tid, icon_id, assets, by_stem)
            if bh and out_key not in tasks_map:
                tasks_map[out_key] = bh
            v["_out_key"] = out_key
        else:
            v["_out_key"] = ""
        raw_items.append(v)

    print(f"Filtered items={len(raw_items)}, unique icon bundles={len(tasks_map)}")
    icon_urls: dict[str, str] = {}
    workers = min(8, max(2, os.cpu_count() or 4))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for out_key, url in ex.map(extract_one_icon, tasks_map.items()):
            if url:
                icon_urls[out_key] = url

    items_out = []
    cat_order = {
        "currency": 0,
        "stamina": 1,
        "material": 2,
        "gift": 3,
        "pack": 4,
        "emoji": 5,
        "scene": 6,
        "title": 7,
        "fun": 8,
        "sigil_piece": 9,
    }
    for v in raw_items:
        iid = int(v["id"])
        tid = int(v.get("type") or 0)
        cat_key, cat_name = TYPE_CATEGORY.get(tid, ("other", "其他道具"))
        out_key = v.get("_out_key", "")
        items_out.append({
            "id": iid,
            "name": str(v.get("name") or "").strip(),
            "category": cat_key,
            "categoryName": cat_name,
            "rare": int(v.get("display_rare") or v.get("rare") or 0),
            "desc": str(v.get("desc") or "").strip(),
            "icon": icon_urls.get(out_key, ""),
        })

    items_out.sort(key=lambda x: (cat_order.get(x["category"], 9), -x["rare"], x["id"]))
    OUT_JSON.write_text(json.dumps(items_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with_icon = sum(1 for x in items_out if x["icon"])
    print(f"Built data/items.json: {len(items_out)} items ({with_icon} with icons), {len(icon_urls)} WebP files")


if __name__ == "__main__":
    main()
