#!/usr/bin/env python3
"""
Extract official profile decorations from the PC client (v5.3.6):
  - avatar:     ProfileDecorateItemCfg item_type == 2 (mediumicon / item_l)
  - frame:      ProfileDecorateItemCfg item_type == 3 (frame / frame@zh_cn / item_l)
  - sticker:    ProfileDecorateItemCfg item_type == 5 (sticker/sticker / @zh_cn)
  - bubble:     ChatBubbleCfg / ItemCfg type == 26 (item_l preview with HELLO)
  - sticker_bg: ProfileDecorateItemCfg item_type in (4, 6) (background_l / foreground_l)
  - card_bg:    ProfileDecorateItemCfg item_type == 1 (userinfor / ppbcode_)

Outputs:
  - game-dump/decorations-webp/{avatars,frames,stickers,bubbles,backgrounds,cards}/*.webp
  - data/decorations.json
  - data/avatars.json (appends official game avatars with category "游戏头像")
"""
from __future__ import annotations

import ctypes
import json
import re
from pathlib import Path
from typing import Any

import UnityPy
from PIL import Image

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"

REPO_ROOT = Path(__file__).resolve().parent.parent
PC_WIN_ROOT = Path(
    r"E:\games\AetherGazerLauncher\AetherGazer\AetherGazer_Data\StreamingAssets\Windows"
)
TOLUA_DLL = Path(
    r"E:\games\AetherGazerLauncher\AetherGazer\AetherGazer_Data\Plugins\x86_64\tolua.dll"
)
ASSET_HASH_PATH = PC_WIN_ROOT / "AssetHash_Info.bytes"
OUT_IMG_ROOT = REPO_ROOT / "game-dump" / "decorations-webp"
OUT_JSON = REPO_ROOT / "data" / "decorations.json"
AVATARS_JSON = REPO_ROOT / "data" / "avatars.json"
MODIFIERS_JSON = REPO_ROOT / "data" / "modifiers.json"
HERO_CFG_JSON = REPO_ROOT / "game-dump" / "json" / "HeroCfg.json"

RACE_ID_MAP = {
    1: "奥山",
    2: "尼罗",
    3: "真樱",
    4: "圣树",
    5: "众星",
    9: "天垣",
}

TAG_RE = re.compile(r"</?(?:color|size|b|i|material|quad)[^>]*>", re.IGNORECASE)


def clean_rich_text(raw: Any) -> str:
    if raw is None:
        return ""
    s = TAG_RE.sub("", str(raw))
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in s.replace("\r\n", "\n").split("\n")]
    return "\n".join(ln for ln in lines if ln).strip()


def load_asset_index() -> dict[str, str]:
    ah = json.loads(ASSET_HASH_PATH.read_text(encoding="utf-8"))
    return {
        line.split("|")[0].lower(): line.split("|")[1]
        for line in ah["assetHashList"]
        if "|" in line
    }


def load_scripts64_lua(assets: dict[str, str], wanted: set[str]) -> dict[str, bytes]:
    h = assets["scripts64"]
    ys = PC_WIN_ROOT / h[0] / h[1] / f"{h}.ys"
    raw = ys.read_bytes()
    env = UnityPy.load(raw[raw.find(b"UnityFS") :])
    out: dict[str, bytes] = {}
    for obj in env.objects:
        if obj.type.name == "TextAsset":
            d = obj.read()
            if d.m_Name in wanted:
                script = d.m_Script
                out[d.m_Name] = (
                    script.encode("utf-8", "surrogateescape")
                    if isinstance(script, str)
                    else bytes(script)
                )
    missing = wanted - set(out.keys())
    if missing:
        raise RuntimeError(f"Missing Lua scripts in scripts64 bundle: {sorted(missing)}")
    return out


class ToLuaReader:
    def __init__(self, dll_path: Path) -> None:
        dll = ctypes.CDLL(str(dll_path))
        dll.luaL_newstate.restype = ctypes.c_void_p
        dll.luaL_openlibs.argtypes = [ctypes.c_void_p]
        dll.luaL_loadbuffer.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_size_t,
            ctypes.c_char_p,
        ]
        dll.luaL_loadbuffer.restype = ctypes.c_int
        dll.lua_pcall.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        dll.lua_pcall.restype = ctypes.c_int
        dll.lua_tolstring.argtypes = [
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.POINTER(ctypes.c_size_t),
        ]
        dll.lua_tolstring.restype = ctypes.c_char_p
        dll.lua_type.argtypes = [ctypes.c_void_p, ctypes.c_int]
        dll.lua_type.restype = ctypes.c_int
        dll.lua_settop.argtypes = [ctypes.c_void_p, ctypes.c_int]
        dll.lua_next.argtypes = [ctypes.c_void_p, ctypes.c_int]
        dll.lua_next.restype = ctypes.c_int
        dll.lua_tonumber.argtypes = [ctypes.c_void_p, ctypes.c_int]
        dll.lua_tonumber.restype = ctypes.c_double
        dll.lua_pushnil.argtypes = [ctypes.c_void_p]
        dll.lua_toboolean.argtypes = [ctypes.c_void_p, ctypes.c_int]
        dll.lua_toboolean.restype = ctypes.c_int
        dll.lua_close.argtypes = [ctypes.c_void_p]
        self.dll = dll

    def _to_py(self, L: int, idx: int, depth: int = 0) -> Any:
        if depth > 4:
            return None
        t = self.dll.lua_type(L, idx)
        if t == 0:
            return None
        if t == 1:
            return bool(self.dll.lua_toboolean(L, idx))
        if t == 3:
            v = self.dll.lua_tonumber(L, idx)
            return int(v) if v == int(v) else v
        if t == 4:
            sz = ctypes.c_size_t()
            raw = self.dll.lua_tolstring(L, idx, ctypes.byref(sz))
            return raw.decode("utf-8", "replace") if raw else ""
        if t == 5:
            d: dict[Any, Any] = {}
            self.dll.lua_pushnil(L)
            abs_idx = idx - 1 if idx < 0 else idx
            while self.dll.lua_next(L, abs_idx) != 0:
                k = self._to_py(L, -2, depth + 1)
                v = self._to_py(L, -1, depth + 1)
                if k is not None:
                    d[k] = v
                self.dll.lua_settop(L, -2)
            return d
        return None

    def eval_table(self, name: str, buf: bytes) -> dict[int, dict[str, Any]]:
        L = self.dll.luaL_newstate()
        try:
            self.dll.luaL_openlibs(L)
            rc = self.dll.luaL_loadbuffer(L, buf, len(buf), name.encode("utf-8"))
            if rc != 0:
                raise RuntimeError(f"luaL_loadbuffer failed for {name}: {rc}")
            rc2 = self.dll.lua_pcall(L, 0, 1, 0)
            if rc2 != 0:
                sz = ctypes.c_size_t()
                err = self.dll.lua_tolstring(L, -1, ctypes.byref(sz))
                raise RuntimeError(f"lua_pcall failed for {name}: {err}")
            tbl = self._to_py(L, -1, 0) or {}
            return {k: v for k, v in tbl.items() if isinstance(k, int) and isinstance(v, dict)}
        finally:
            self.dll.lua_close(L)


def extract_texture_from_bundle(bundle_hash: str) -> Image.Image | None:
    ys = PC_WIN_ROOT / bundle_hash[0] / bundle_hash[1] / f"{bundle_hash}.ys"
    if not ys.is_file():
        return None
    raw = ys.read_bytes()
    pos = raw.find(b"UnityFS")
    if pos < 0:
        return None
    env = UnityPy.load(raw[pos:])
    best_im: Image.Image | None = None
    best_area = 0
    for obj in env.objects:
        if obj.type.name == "Texture2D":
            tex = obj.read()
            im = tex.image
            area = im.width * im.height
            if area > best_area:
                best_area = area
                best_im = im
    return best_im


def save_webp(im: Image.Image, out_path: Path, max_side: int, quality: int = 88, allow_rgb: bool = False) -> None:
    rgba = im.convert("RGBA")
    if max(rgba.size) > max_side:
        scale = max_side / float(max(rgba.size))
        nw = max(1, int(round(rgba.width * scale)))
        nh = max(1, int(round(rgba.height * scale)))
        rgba = rgba.resize((nw, nh), Image.Resampling.LANCZOS)

    out_im: Image.Image = rgba
    if allow_rgb:
        alpha_min = rgba.getchannel("A").getextrema()[0]
        if alpha_min >= 252:
            out_im = rgba.convert("RGB")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_im.save(out_path, format="WEBP", quality=quality, method=5)


def export_first_match(
    candidates: list[str],
    assets: dict[str, str],
    out_path: Path,
    max_side: int,
    quality: int = 88,
    allow_rgb: bool = False,
) -> bool:
    if out_path.is_file() and out_path.stat().st_size > 100:
        return True
    for lp in candidates:
        h = assets.get(lp.lower())
        if not h:
            continue
        im = extract_texture_from_bundle(h)
        if im is not None:
            save_webp(im, out_path, max_side=max_side, quality=quality, allow_rgb=allow_rgb)
            return True
    return False


def build_hero_faction_map() -> dict[str, str]:
    faction_map: dict[str, str] = {}
    if MODIFIERS_JSON.is_file():
        mods = json.loads(MODIFIERS_JSON.read_text(encoding="utf-8"))
        for m in mods:
            fac = (m.get("faction") or "").strip()
            hid = next(
                (str(e.get("value", "")).strip() for e in m.get("archive", []) if e.get("label") == "ID"),
                "",
            )
            if hid and fac:
                faction_map[hid] = fac

    if HERO_CFG_JSON.is_file():
        hero_cfg = json.loads(HERO_CFG_JSON.read_text(encoding="utf-8"))
        for hid, h in hero_cfg.items():
            if not isinstance(h, dict) or hid in faction_map:
                continue
            race = h.get("race")
            if isinstance(race, int) and race in RACE_ID_MAP:
                faction_map[str(hid)] = RACE_ID_MAP[race]
    return faction_map


def resolve_avatar_faction(resource: str, item_id: int, hero_factions: dict[str, str]) -> str:
    if str(item_id).startswith("22"):
        return "活动限定"
    # Direct hero ID or 4-digit hero prefix of skin ID (e.g. 101201 -> 1012)
    for cand in (resource, resource[:4]):
        if cand in hero_factions:
            return hero_factions[cand]
    return "修正者"


def dedup_by_resource(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deduplicate timed duplicate items sharing the same resource (keep lowest/permanent ID)."""
    best_by_res: dict[str, dict[str, Any]] = {}
    for entry in sorted(entries, key=lambda x: int(x["id"])):
        res = str(entry.get("resource") or entry["id"]).strip()
        if res not in best_by_res:
            best_by_res[res] = entry
    return sorted(best_by_res.values(), key=lambda x: int(x["id"]))


def main() -> None:
    OUT_IMG_ROOT.mkdir(parents=True, exist_ok=True)
    assets = load_asset_index()
    lua_files = load_scripts64_lua(
        assets,
        {"ItemCfg.lua", "ItemCfg2.lua", "ProfileDecorateItemCfg.lua", "ChatBubbleCfg.lua"},
    )

    tolua = ToLuaReader(TOLUA_DLL)
    items: dict[int, dict[str, Any]] = {}
    for fname in ("ItemCfg.lua", "ItemCfg2.lua"):
        items.update(tolua.eval_table(fname, lua_files[fname]))

    pdec = tolua.eval_table("ProfileDecorateItemCfg.lua", lua_files["ProfileDecorateItemCfg.lua"])
    bubbles = tolua.eval_table("ChatBubbleCfg.lua", lua_files["ChatBubbleCfg.lua"])
    hero_factions = build_hero_faction_map()

    all_items: list[dict[str, Any]] = []
    missing: list[tuple[str, int, str]] = []

    def make_meta(iid: int, fallback_name: str = "") -> tuple[str, str, str]:
        it = items.get(iid, {})
        name = clean_rich_text(it.get("name") or fallback_name or f"装扮 #{iid}")
        desc = clean_rich_text(it.get("desc"))
        obtain = clean_rich_text(it.get("desc_source"))
        return name, desc, obtain

    # 1. Official Avatars (item_type == 2)
    raw_avatars = [v for v in pdec.values() if v.get("item_type") == 2]
    for v in dedup_by_resource(raw_avatars):
        iid = int(v["id"])
        res = str(v.get("resource") or iid).strip()
        is_dyn = int(v.get("type") or 1) == 2
        if str(iid).startswith("22"):
            cands = [
                f"textureconfig/item_l/{res}.ys",
                f"textureconfig/character/mediumicon/{res}.ys",
            ]
        else:
            # Never check item_l for 4-digit hero IDs (avoids currency/material collisions)
            cands = [f"textureconfig/character/mediumicon/{res}.ys"]

        out_file = OUT_IMG_ROOT / "avatars" / f"avatar_{res}.webp"
        ok = export_first_match(cands, assets, out_file, max_side=240, quality=88, allow_rgb=False)
        if not ok:
            missing.append(("avatar", iid, res))
            continue
        name, desc, obtain = make_meta(iid)
        sub_group = resolve_avatar_faction(res, iid, hero_factions)
        all_items.append({
            "id": iid,
            "category": "avatar",
            "categoryName": "官方头像",
            "name": name,
            "desc": desc,
            "obtain": obtain,
            "image": f"images/decorations/avatars/avatar_{res}.webp",
            "isDynamic": is_dyn,
            "resource": res,
            "subGroup": sub_group,
        })

    # 2. Avatar Frames (item_type == 3)
    raw_frames = [v for v in pdec.values() if v.get("item_type") == 3]
    for v in dedup_by_resource(raw_frames):
        iid = int(v["id"])
        res = str(v.get("resource") or iid).strip()
        is_dyn = int(v.get("type") or 1) == 2
        cands = [
            f"textureconfig/frame/{res}.ys",
            f"textureconfig/frame/{res}@zh_cn.ys",
            f"textureconfig/item_l/{res}.ys",
            f"textureconfig/item_l/{res}@zh_cn.ys",
        ]
        out_file = OUT_IMG_ROOT / "frames" / f"frame_{res}.webp"
        ok = export_first_match(cands, assets, out_file, max_side=320, quality=90, allow_rgb=False)
        if not ok:
            missing.append(("frame", iid, res))
            continue
        name, desc, obtain = make_meta(iid)
        all_items.append({
            "id": iid,
            "category": "frame",
            "categoryName": "头像框",
            "name": name,
            "desc": desc,
            "obtain": obtain,
            "image": f"images/decorations/frames/frame_{res}.webp",
            "isDynamic": is_dyn,
            "resource": res,
            "subGroup": "动态头像框" if is_dyn else "静态头像框",
        })

    # 3. Stickers (item_type == 5)
    raw_stickers = [v for v in pdec.values() if v.get("item_type") == 5]
    for v in dedup_by_resource(raw_stickers):
        iid = int(v["id"])
        res = str(v.get("resource") or iid).strip()
        is_dyn = int(v.get("type") or 1) == 2
        cands = [
            f"textureconfig/sticker/sticker/{res}.ys",
            f"textureconfig/sticker/sticker/{res}@zh_cn.ys",
        ]
        out_file = OUT_IMG_ROOT / "stickers" / f"sticker_{res}.webp"
        ok = export_first_match(cands, assets, out_file, max_side=512, quality=88, allow_rgb=False)
        if not ok:
            missing.append(("sticker", iid, res))
            continue
        name, desc, obtain = make_meta(iid)
        all_items.append({
            "id": iid,
            "category": "sticker",
            "categoryName": "贴纸",
            "name": name,
            "desc": desc,
            "obtain": obtain,
            "image": f"images/decorations/stickers/sticker_{res}.webp",
            "isDynamic": is_dyn,
            "resource": res,
            "subGroup": "动态贴纸" if is_dyn else "档案贴纸",
        })

    # 4. Chat Bubbles (ChatBubbleCfg)
    for iid in sorted(bubbles.keys()):
        b = bubbles[iid]
        is_dyn = int(b.get("type") or 1) == 2
        cands = [
            f"textureconfig/item_l/{iid}.ys",
            f"textureconfig/chatbubble/{b.get('image1', iid)}.ys",
        ]
        out_file = OUT_IMG_ROOT / "bubbles" / f"bubble_{iid}.webp"
        ok = export_first_match(cands, assets, out_file, max_side=240, quality=90, allow_rgb=False)
        if not ok:
            missing.append(("bubble", iid, str(iid)))
            continue
        name, desc, obtain = make_meta(iid)
        all_items.append({
            "id": iid,
            "category": "bubble",
            "categoryName": "聊天气泡",
            "name": name,
            "desc": desc,
            "obtain": obtain,
            "image": f"images/decorations/bubbles/bubble_{iid}.webp",
            "isDynamic": is_dyn,
            "resource": str(iid),
            "subGroup": "动态气泡" if is_dyn else "静态气泡",
        })

    # 5. Sticker Backgrounds & Foregrounds (item_type in (4, 6))
    raw_bgs = [v for v in pdec.values() if v.get("item_type") in (4, 6)]
    for v in dedup_by_resource(raw_bgs):
        iid = int(v["id"])
        res = str(v.get("resource") or iid).strip()
        itype = int(v.get("item_type"))
        is_dyn = int(v.get("type") or 1) == 2
        if itype == 6:
            cands = [f"textureconfig/sticker/foreground_l/stickerfg_l_{res}.ys"]
            sub_group = "贴纸前景"
        else:
            cands = [
                f"textureconfig/sticker/background_l/stickerbg_l_{res}.ys",
                f"textureconfig/sticker/background_l/4stickerbg_l_{res}_1.ys",
            ]
            sub_group = "贴纸背景"
        out_file = OUT_IMG_ROOT / "backgrounds" / f"bg_{res}.webp"
        ok = export_first_match(cands, assets, out_file, max_side=1600, quality=88, allow_rgb=(itype != 6))
        if not ok:
            missing.append(("sticker_bg", iid, res))
            continue
        name, desc, obtain = make_meta(iid)
        all_items.append({
            "id": iid,
            "category": "sticker_bg",
            "categoryName": "贴纸背景板",
            "name": name,
            "desc": desc,
            "obtain": obtain,
            "image": f"images/decorations/backgrounds/bg_{res}.webp",
            "isDynamic": is_dyn,
            "resource": res,
            "subGroup": sub_group,
        })

    # 6. Business Card Backgrounds (item_type == 1)
    raw_cards = [v for v in pdec.values() if v.get("item_type") == 1]
    for v in dedup_by_resource(raw_cards):
        iid = int(v["id"])
        res = str(v.get("resource") or iid).strip()
        is_dyn = int(v.get("type") or 1) == 2
        cands = [
            f"textureconfig/userinfor/{res}.ys",
            f"textureconfig/userinfor/ppbcode_{res}.ys",
        ]
        out_file = OUT_IMG_ROOT / "cards" / f"card_{res}.webp"
        ok = export_first_match(cands, assets, out_file, max_side=1600, quality=88, allow_rgb=True)
        if not ok:
            missing.append(("card_bg", iid, res))
            continue
        name, desc, obtain = make_meta(iid)
        all_items.append({
            "id": iid,
            "category": "card_bg",
            "categoryName": "名片背景",
            "name": name,
            "desc": desc,
            "obtain": obtain,
            "image": f"images/decorations/cards/card_{res}.webp",
            "isDynamic": is_dyn,
            "resource": res,
            "subGroup": "动态名片" if is_dyn else "静态名片",
        })

    if missing:
        raise RuntimeError(f"Missing textures for {len(missing)} items: {missing}")

    cat_order = [
        ("avatar", "官方头像"),
        ("frame", "头像框"),
        ("sticker", "贴纸"),
        ("bubble", "聊天气泡"),
        ("sticker_bg", "贴纸背景板"),
        ("card_bg", "名片背景"),
    ]
    categories_out = [
        {
            "key": key,
            "name": cname,
            "count": sum(1 for x in all_items if x["category"] == key),
        }
        for key, cname in cat_order
    ]

    payload = {
        "totalCount": len(all_items),
        "categories": categories_out,
        "items": all_items,
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Sync official avatars into data/avatars.json (preserve existing 476 entries, idempotent)
    existing_avatars = json.loads(AVATARS_JSON.read_text(encoding="utf-8"))
    kept_avatars = [
        a for a in existing_avatars
        if not str(a.get("id", "")).startswith("official-")
    ]
    official_avatars = [
        {
            "id": f"official-{item['id']}",
            "name": item["name"],
            "category": "游戏头像",
            "faction": item["subGroup"] or "活动限定",
            "image": item["image"],
        }
        for item in all_items
        if item["category"] == "avatar"
    ]
    merged_avatars = kept_avatars + official_avatars
    AVATARS_JSON.write_text(
        json.dumps(merged_avatars, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(f"Built {OUT_JSON}: total={len(all_items)}")
    for c in categories_out:
        print(f"  - {c['name']} ({c['key']}): {c['count']}")
    print(f"Updated {AVATARS_JSON}: kept={len(kept_avatars)}, added_official={len(official_avatars)}, total={len(merged_avatars)}")


if __name__ == "__main__":
    main()
