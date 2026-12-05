#!/usr/bin/env python3
"""
Extract official AchievementCfg (478 achievements), AchievementStoryCfg (7 lore stories),
category icons (from atlas/achievementsuiatlas.ys), and reward item icons (from item_l/item_s)
into data/achievements.json and game-dump/achievements-webp/.
"""
from __future__ import annotations

import json
from pathlib import Path
from PIL import Image
import UnityPy

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"

REPO_ROOT = Path(__file__).resolve().parent.parent
PC_WIN_ROOT = Path(
    r"E:\games\AetherGazerLauncher\AetherGazer\AetherGazer_Data\StreamingAssets\Windows"
)
ASSET_HASH_PATH = PC_WIN_ROOT / "AssetHash_Info.bytes"
JSON_DIR = REPO_ROOT / "game-dump" / "json"
OUT_IMG_DIR = REPO_ROOT / "game-dump" / "achievements-webp"
OUT_JSON = REPO_ROOT / "data" / "achievements.json"

CATEGORIES = [
    (1, "cultivate", "养成", "icon_cultivate"),
    (2, "collect", "收集", "icon_collect"),
    (4, "player", "玩家", "icon_players"),
    (5, "battle", "战斗", "icon_battle"),
    (3, "level", "关卡", "icon_level"),
    (6, "others", "其他", "icon_other"),
]


def load_asset_index() -> dict[str, str]:
    ah = json.loads(ASSET_HASH_PATH.read_text(encoding="utf-8"))
    return {line.split("|")[0].lower(): line.split("|")[1] for line in ah["assetHashList"] if "|" in line}


def save_webp(img: Image.Image, out_path: Path, max_side: int = 160) -> None:
    rgba = img.convert("RGBA")
    if max(rgba.size) > max_side:
        rgba.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rgba.save(out_path, format="WEBP", quality=90, method=6)


def extract_atlas_sprites(bundle_hash: str, targets: dict[str, str]) -> dict[str, str]:
    ys = PC_WIN_ROOT / bundle_hash[0] / bundle_hash[1] / f"{bundle_hash}.ys"
    raw = ys.read_bytes()
    env = UnityPy.load(raw[raw.find(b"UnityFS"):])

    extracted: dict[str, str] = {}
    for obj in env.objects:
        if obj.type.name == "Sprite":
            sp = obj.read()
            name = getattr(sp, "m_Name", "")
            if name in targets:
                out_name = targets[name]
                save_webp(sp.image, OUT_IMG_DIR / out_name, max_side=128)
                extracted[name] = f"images/achievements/{out_name}"
    return extracted


def extract_item_icon(icon_id: str, assets: dict[str, str], by_stem: dict[str, str]) -> str:
    if not icon_id:
        return ""
    out_name = f"item_{icon_id}.webp"
    out_path = OUT_IMG_DIR / out_name
    if out_path.is_file() and out_path.stat().st_size > 100:
        return f"images/achievements/{out_name}"

    cand_lps = [f"{folder}{icon_id.lower()}.ys" for folder in ("textureconfig/item_l/", "textureconfig/item_s/", "textureconfig/polyhedronitem/artifact/", "textureconfig/character/itemshead/")]
    if icon_id.lower() in by_stem:
        cand_lps.append(by_stem[icon_id.lower()])

    for lp in cand_lps:
        h = assets.get(lp)
        if not h:
            continue
        ys = PC_WIN_ROOT / h[0] / h[1] / f"{h}.ys"
        if not ys.is_file():
            continue
        raw = ys.read_bytes()
        env = UnityPy.load(raw[raw.find(b"UnityFS"):])
        for obj in env.objects:
            if obj.type.name == "Texture2D":
                tex = obj.read()
                save_webp(tex.image, out_path, max_side=144)
                return f"images/achievements/{out_name}"
    return ""


def main() -> None:
    OUT_IMG_DIR.mkdir(parents=True, exist_ok=True)
    assets = load_asset_index()
    by_stem: dict[str, str] = {}
    for lp in sorted(assets):
        if lp.startswith("textureconfig/") and lp.endswith(".ys"):
            by_stem.setdefault(lp.rsplit("/", 1)[-1][:-3], lp)

    acfg = json.loads((JSON_DIR / "AchievementCfg.json").read_text(encoding="utf-8"))
    icfg = json.loads((JSON_DIR / "ItemCfg.json").read_text(encoding="utf-8"))
    stcfg = json.loads((JSON_DIR / "AchievementStoryCfg.json").read_text(encoding="utf-8"))

    # 1. Category icons from atlas/achievementsuiatlas.ys
    cat_sprite_targets = {sp_name: f"cat_{key}.webp" for _, key, _, sp_name in CATEGORIES}
    atlas_hash = assets["atlas/achievementsuiatlas.ys"]
    cat_icons = extract_atlas_sprites(atlas_hash, cat_sprite_targets)
    print(f"Extracted category icons: {len(cat_icons)}/{len(CATEGORIES)} -> {cat_icons}")

    cat_map = {tid: (key, name, cat_icons.get(sp_name, "")) for tid, key, name, sp_name in CATEGORIES}

    # 2. Parse achievements and extract unique reward item icons
    entries = [v for k, v in acfg.items() if k.isdigit() and isinstance(v, dict)]
    entries.sort(key=lambda v: (int(v.get("type_id", 99)), int(v.get("id", 0))))

    icon_cache: dict[str, str] = {}
    achievements: list[dict] = []
    total_offset_points = 0

    for v in entries:
        tid = int(v.get("type_id", 6))
        tkey, tname, ticon = cat_map.get(tid, ("others", "其他", ""))
        rewards_out: list[dict] = []
        for rw in v.get("reward") or []:
            if not isinstance(rw, list) or len(rw) < 2:
                continue
            rid = int(rw[0])
            cnt = int(rw[1])
            if rid == 33:
                total_offset_points += cnt
            item_info = icfg.get(str(rid), {})
            rname = str(item_info.get("name") or f"道具 #{rid}")
            ricon_id = str(item_info.get("icon") or rid)
            if ricon_id not in icon_cache:
                icon_cache[ricon_id] = extract_item_icon(ricon_id, assets, by_stem)
            rewards_out.append({
                "itemId": rid,
                "name": rname,
                "icon": icon_cache[ricon_id],
                "count": cnt,
            })

        achievements.append({
            "id": int(v["id"]),
            "typeId": tid,
            "typeKey": tkey,
            "typeName": tname,
            "typeIcon": ticon,
            "name": str(v.get("name") or "").strip(),
            "desc": str(v.get("desc") or "").strip(),
            "need": int(v.get("need") or 1),
            "isHide": bool(v.get("is_hide")),
            "rewards": rewards_out,
        })

    # 3. Parse achievement lore stories
    stories = []
    for k, v in stcfg.items():
        if not k.isdigit() or not isinstance(v, dict):
            continue
        stories.append({
            "id": int(v["id"]),
            "name": str(v.get("name") or "").strip(),
            "unlockPoint": int(v.get("unlock_point") or 0),
            "desc": str(v.get("desc") or "").strip(),
        })
    stories.sort(key=lambda s: (s["unlockPoint"], s["id"]))

    categories_out = [
        {
            "id": tid,
            "key": key,
            "name": name,
            "icon": cat_icons.get(sp_name, ""),
            "count": sum(1 for a in achievements if a["typeId"] == tid),
        }
        for tid, key, name, sp_name in CATEGORIES
    ]

    payload = {
        "totalCount": len(achievements),
        "hiddenCount": sum(1 for a in achievements if a["isHide"]),
        "totalOffsetPoints": total_offset_points,
        "categories": categories_out,
        "achievements": achievements,
        "stories": stories,
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    missing_icons = [k for k, val in icon_cache.items() if not val]
    print(f"Built data/achievements.json: {len(achievements)} achievements, {len(stories)} stories, total_offset_points={total_offset_points}")
    print(f"Extracted item icons: {len(icon_cache) - len(missing_icons)}/{len(icon_cache)} (missing={missing_icons})")


if __name__ == "__main__":
    main()
