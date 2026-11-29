#!/usr/bin/env python3
"""
Extract blank/missing character skin portraits from the PC client (AssetHash_Info.bytes)
into optimized WebP files and update data/skins.json + data/modifiers.json.
"""
from __future__ import annotations

import json
import pathlib
from typing import Any

import UnityPy
from PIL import Image

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
PC_WIN_ROOT = pathlib.Path(
    r"E:\games\AetherGazerLauncher\AetherGazer\AetherGazer_Data\StreamingAssets\Windows"
)
ASSET_HASH_PATH = PC_WIN_ROOT / "AssetHash_Info.bytes"
OUT_DIR = REPO_ROOT / "game-dump" / "pc-skins-webp"
SKINS_JSON = REPO_ROOT / "data" / "skins.json"
MODIFIERS_JSON = REPO_ROOT / "data" / "modifiers.json"

TARGETS = [
    {
        "logical_path": "textureconfig/character/portraitdlc/113907.ys",
        "out_name": "skin-dlc-113907.webp",
        "web_path": "images/pc-skins/skin-dlc-113907.webp",
        "skin_name": "温柔的回响",
        "modifier_slug": "bingyuan-bosaidong",
    },
    {
        "logical_path": "textureconfig/character/portraitdlc/102201.ys",
        "out_name": "skin-dlc-102201.webp",
        "web_path": "images/pc-skins/skin-dlc-102201.webp",
        "skin_name": "于月色中",
        "modifier_slug": "youyue-saileinie",
    },
]

MAX_SIDE = 1920
WEBP_QUALITY = 88


def load_asset_index() -> dict[str, tuple[str, int]]:
    data = json.loads(ASSET_HASH_PATH.read_text(encoding="utf-8"))
    idx: dict[str, tuple[str, int]] = {}
    for line in data["assetHashList"]:
        parts = line.split("|")
        idx[parts[0].lower()] = (parts[1], int(parts[2]))
    return idx


def extract_bundle_webp(bundle_hash: str, out_path: pathlib.Path) -> tuple[int, int, int]:
    ys_path = PC_WIN_ROOT / bundle_hash[0] / bundle_hash[1] / f"{bundle_hash}.ys"
    raw = ys_path.read_bytes()
    pos = raw.find(b"UnityFS")
    if pos < 0:
        raise RuntimeError(f"UnityFS header not found in {ys_path}")

    env = UnityPy.load(raw[pos:])
    best_img: Image.Image | None = None
    best_area = 0
    for obj in env.objects:
        if obj.type.name == "Texture2D":
            tex = obj.read()
            im = tex.image
            area = im.width * im.height
            if area > best_area:
                best_area = area
                best_img = im

    if best_img is None or best_area == 0:
        raise RuntimeError(f"No valid Texture2D found in {ys_path}")

    rgba = best_img.convert("RGBA")
    if max(rgba.size) > MAX_SIDE:
        scale = MAX_SIDE / max(rgba.size)
        new_size = (round(rgba.width * scale), round(rgba.height * scale))
        rgba = rgba.resize(new_size, Image.Resampling.LANCZOS)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Use RGB if image is fully opaque to save bytes cleanly
    alpha_extrema = rgba.getchannel("A").getextrema()
    save_im = rgba.convert("RGB") if alpha_extrema == (255, 255) else rgba
    save_im.save(out_path, format="WEBP", quality=WEBP_QUALITY, method=6)
    size_bytes = out_path.stat().st_size
    if size_bytes < 50_000:
        raise RuntimeError(f"Extracted image unexpectedly small ({size_bytes}B): {out_path}")
    return save_im.width, save_im.height, size_bytes


def update_skins_json(targets: list[dict[str, Any]]) -> None:
    skins = json.loads(SKINS_JSON.read_text(encoding="utf-8"))
    by_key = {(t["modifier_slug"], t["skin_name"]): t["web_path"] for t in targets}

    updated = 0
    for item in skins:
        key = (item.get("modifierSlug"), item.get("name"))
        if key in by_key:
            item["image"] = by_key[key]
            updated += 1

    if updated != len(targets):
        raise RuntimeError(f"Expected {len(targets)} updates in skins.json, updated {updated}")

    empty_count = sum(1 for s in skins if not (s.get("image") or "").strip())
    if empty_count != 0:
        raise RuntimeError(f"skins.json still has {empty_count} empty images")

    SKINS_JSON.write_text(json.dumps(skins, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Updated skins.json: {updated} entries filled, total={len(skins)}, empty=0")


def update_modifiers_json(targets: list[dict[str, Any]]) -> None:
    mods = json.loads(MODIFIERS_JSON.read_text(encoding="utf-8"))
    by_slug: dict[str, list[dict[str, str]]] = {}
    for t in targets:
        by_slug.setdefault(t["modifier_slug"], []).append(
            {"image": t["web_path"], "caption": t["skin_name"]}
        )

    added_or_updated = 0
    for m in mods:
        slug = m.get("slug")
        if slug not in by_slug:
            continue
        sk_list = m.setdefault("skins", [])
        for entry in by_slug[slug]:
            existing = next(
                (s for s in sk_list if s.get("caption") == entry["caption"] or s.get("image") == entry["image"]),
                None,
            )
            if existing is not None:
                existing["image"] = entry["image"]
                existing["caption"] = entry["caption"]
            else:
                sk_list.append(entry)
            added_or_updated += 1

    if added_or_updated != len(targets):
        raise RuntimeError(f"Expected {len(targets)} modifier skin updates, got {added_or_updated}")

    empty_mod = sum(
        1 for m in mods for s in (m.get("skins") or []) if not (s.get("image") or "").strip()
    )
    if empty_mod != 0:
        raise RuntimeError(f"modifiers.json still has {empty_mod} empty skin images")

    MODIFIERS_JSON.write_text(json.dumps(mods, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    total_ms = sum(len(m.get("skins") or []) for m in mods)
    print(f"Updated modifiers.json: {added_or_updated} modifier skins synced, total={total_ms}, empty=0")


def main() -> None:
    assets = load_asset_index()
    for t in TARGETS:
        lp = t["logical_path"].lower()
        if lp not in assets:
            raise RuntimeError(f"Missing logical asset in index: {lp}")
        bundle_hash, _ = assets[lp]
        out_path = OUT_DIR / t["out_name"]
        w, h, sz = extract_bundle_webp(bundle_hash, out_path)
        print(f"Extracted {lp} -> {out_path.name} ({w}x{h}, {sz:,} bytes)")

    update_skins_json(TARGETS)
    update_modifiers_json(TARGETS)


if __name__ == "__main__":
    main()
