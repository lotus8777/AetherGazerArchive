#!/usr/bin/env python3
"""Sync missing HD skins, heart-chain/character CGs, and official stickers from asset pack."""

from __future__ import annotations

import json
import re
import struct
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from PIL import Image

REPO_DIR = Path(r"d:\GitHub\AetherGazerArchive")
DATA_DIR = REPO_DIR / "data"
PACK_DIR = Path(r"F:\深空之眼美术素材包")
OUT_ROOT = REPO_DIR / "game-dump" / "pack-sync-webp"


def base_id(name: str) -> str:
    stem = Path(name).stem
    return re.sub(r"\s*#\d+$", "", stem).strip()


def png_size(p: Path) -> tuple[int, int]:
    try:
        b = p.read_bytes()[:24]
        if b[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", b[16:24])
    except Exception:
        pass
    return (0, 0)


def convert_image_webp(src: Path, dst: Path, max_side: int, quality: int, square_pad: int = 0) -> int:
    dst.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        if square_pad > 0:
            rgba = im.convert("RGBA")
            rgba.thumbnail((square_pad, square_pad), Image.Resampling.LANCZOS)
            canvas = Image.new("RGBA", (square_pad, square_pad), (0, 0, 0, 0))
            ox = (square_pad - rgba.width) // 2
            oy = (square_pad - rgba.height) // 2
            canvas.paste(rgba, (ox, oy), rgba)
            canvas.save(dst, format="WEBP", quality=quality, method=5)
        else:
            mode = im.mode
            if mode in ("RGBA", "LA") or (mode == "P" and "transparency" in im.info):
                rgba = im.convert("RGBA")
                # Check if alpha channel is actually opaque everywhere
                alpha_min = rgba.getextrema()[3][0]
                out_im = rgba if alpha_min < 252 else rgba.convert("RGB")
            else:
                out_im = im.convert("RGB")

            cur_max = max(out_im.size)
            if cur_max > max_side:
                scale = max_side / float(cur_max)
                nw = max(1, int(round(out_im.width * scale)))
                nh = max(1, int(round(out_im.height * scale)))
                out_im = out_im.resize((nw, nh), Image.Resampling.LANCZOS)

            out_im.save(dst, format="WEBP", quality=quality, method=5)
    return dst.stat().st_size


def main() -> None:
    hero_cfg = json.loads((REPO_DIR / "game-dump" / "json" / "HeroCfg.json").read_text(encoding="utf-8"))
    skin_cfg = json.loads((REPO_DIR / "game-dump" / "json" / "SkinCfg.json").read_text(encoding="utf-8"))

    mods = json.loads((DATA_DIR / "modifiers.json").read_text(encoding="utf-8"))
    skins = json.loads((DATA_DIR / "skins.json").read_text(encoding="utf-8"))
    cg = json.loads((DATA_DIR / "cg.json").read_text(encoding="utf-8"))
    avatars = json.loads((DATA_DIR / "avatars.json").read_text(encoding="utf-8"))

    mod_by_hid: dict[str, dict] = {}
    for m in mods:
        hid = next((str(e["value"]).strip() for e in m.get("archive", []) if e.get("label") == "ID"), "")
        if hid:
            mod_by_hid[hid] = m

    jobs: list[tuple[Path, Path, int, int, int]] = []

    # ------------------------------------------------------------------
    # Part A: Missing Official Skins
    # ------------------------------------------------------------------
    sk_files: dict[str, list[tuple[Path, tuple[int, int]]]] = {}
    for f in (PACK_DIR / "皮肤立绘").glob("*.png"):
        sk_files.setdefault(base_id(f.name), []).append((f, png_size(f)))

    existing_skin_pairs = {(s["modifierSlug"], s["name"]) for s in skins}
    existing_mod_pairs = {(m["slug"], sk["caption"]) for m in mods for sk in m.get("skins", [])}

    added_skins = 0
    for sid, sc in skin_cfg.items():
        if not isinstance(sc, dict):
            continue
        hid = str(sc.get("hero", ""))
        sname = (sc.get("name") or "").strip()
        if not hid or hid not in mod_by_hid or not sname or str(sid) == hid:
            continue
        m = mod_by_hid[hid]
        if (m["slug"], sname) in existing_skin_pairs or (m["slug"], sname) in existing_mod_pairs:
            continue

        cands = sk_files.get(f"{sid}bg", []) + sk_files.get(str(sid), [])
        if not cands:
            continue
        best_f, _ = max(cands, key=lambda x: x[1][0] * x[1][1])
        rel = f"images/pack-skins/skin-{sid}.webp"
        dst = OUT_ROOT / "pack-skins" / f"skin-{sid}.webp"
        jobs.append((best_f, dst, 1600, 86, 0))

        skins.append(
            {
                "name": sname,
                "faction": m["faction"],
                "image": rel,
                "modifierName": m["name"],
                "modifierSlug": m["slug"],
                "obtain": "官方资源包补充",
            }
        )
        m.setdefault("skins", []).append({"image": rel, "caption": sname})
        existing_skin_pairs.add((m["slug"], sname))
        existing_mod_pairs.add((m["slug"], sname))
        added_skins += 1

    # ------------------------------------------------------------------
    # Part B: Character Activity CGs & Heart-Chain HD CGs
    # ------------------------------------------------------------------
    char_groups: dict[str, list[tuple[Path, tuple[int, int]]]] = {}
    for f in (PACK_DIR / "角色CG").glob("*.png"):
        bid = re.sub(r"\$naive$", "", base_id(f.name))
        char_groups.setdefault(bid, []).append((f, png_size(f)))

    char_cg_items: list[dict] = []
    for bid, cands in sorted(char_groups.items()):
        best_f, _ = max(cands, key=lambda x: (x[1][0] * x[1][1], 0 if "$naive" in x[0].name else 1))
        m_hid = re.match(r"^(\d+)", bid)
        hid = m_hid.group(1) if m_hid else ""
        if hid and hid in mod_by_hid:
            title = f"{mod_by_hid[hid]['name']} · 角色活动 CG"
        elif hid and isinstance(hero_cfg.get(hid), dict):
            h = hero_cfg[hid]
            sf, nm = (h.get("suffix") or "").strip(), (h.get("name") or "").strip()
            title = f"{sf}·{nm} · 角色活动 CG" if sf else f"{nm} · 角色活动 CG"
        else:
            title = f"角色活动 CG · {bid}"

        safe_bid = re.sub(r"[^A-Za-z0-9_-]", "_", bid)
        fname = f"char-{safe_bid}.webp"
        jobs.append((best_f, OUT_ROOT / "pack-cg" / fname, 1600, 84, 0))
        char_cg_items.append({"title": title, "image": f"images/pack-cg/{fname}"})

    hc_groups: dict[str, list[tuple[Path, tuple[int, int]]]] = {}
    for f in (PACK_DIR / "心链CG").glob("*.png"):
        hc_groups.setdefault(base_id(f.name), []).append((f, png_size(f)))

    hc_cg_items: list[dict] = []
    for bid, cands in sorted(hc_groups.items()):
        best_f, _ = max(cands, key=lambda x: x[1][0] * x[1][1])
        safe_bid = re.sub(r"[^A-Za-z0-9_-]", "_", bid)
        fname = f"hc-{safe_bid}.webp"
        jobs.append((best_f, OUT_ROOT / "pack-cg" / fname, 1600, 84, 0))
        hc_cg_items.append({"title": f"心链 CG · {bid}", "image": f"images/pack-cg/{fname}"})

    def upsert_cg_cat(cat_id: str, cat_name: str, items: list[dict]) -> None:
        for c in cg:
            if c.get("id") == cat_id:
                c["name"] = cat_name
                c["items"] = items
                return
        cg.append({"id": cat_id, "name": cat_name, "items": items})

    upsert_cg_cat("角色活动", "角色活动 CG", char_cg_items)
    upsert_cg_cat("心链高清", "心链高清 CG", hc_cg_items)

    # ------------------------------------------------------------------
    # Part C: Official In-Game Stickers (avatars)
    # ------------------------------------------------------------------
    em_groups: dict[str, list[tuple[Path, tuple[int, int]]]] = {}
    for f in (PACK_DIR / "表情包").glob("*.png"):
        w, h = png_size(f)
        if w <= 0 or h <= 0:
            continue
        if min(w, h) >= 160 and max(w, h) <= 512 and 0.8 <= (w / float(h)) <= 1.25:
            bid = re.sub(r"@zh_cn$", "", base_id(f.name))
            em_groups.setdefault(bid, []).append((f, (w, h)))

    avatars = [a for a in avatars if not str(a.get("id", "")).startswith("ingame-")]
    ingame_count = 0
    for bid in sorted(em_groups.keys()):
        cands = em_groups[bid]
        best_f, _ = max(cands, key=lambda x: (1 if "@zh_cn" in x[0].name else 0, x[1][0] * x[1][1], x[0].stat().st_size))
        safe_bid = re.sub(r"[^A-Za-z0-9_-]", "_", bid)
        fname = f"ingame-{safe_bid}.webp"
        jobs.append((best_f, OUT_ROOT / "avatars" / fname, 240, 84, 240))
        ingame_count += 1
        avatars.append(
            {
                "id": f"ingame-{safe_bid}",
                "name": f"游戏表情 #{ingame_count}",
                "category": "游戏表情",
                "faction": "游戏内表情",
                "image": f"images/avatars/{fname}",
            }
        )

    total_bytes = 0
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(convert_image_webp, src, dst, ms, q, sp) for src, dst, ms, q, sp in jobs]
        for fut in as_completed(futs):
            total_bytes += fut.result()

    (DATA_DIR / "skins.json").write_text(json.dumps(skins, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA_DIR / "modifiers.json").write_text(json.dumps(mods, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA_DIR / "cg.json").write_text(json.dumps(cg, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA_DIR / "avatars.json").write_text(json.dumps(avatars, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Converted {len(jobs)} WebP images, total={total_bytes / (1024 * 1024):.2f} MB")
    print(f"  Added missing skins: {added_skins} -> skins.json total={len(skins)}, modifier skins total={sum(len(m.get('skins', [])) for m in mods)}")
    print(f"  Character CGs: {len(char_cg_items)}, Heart-Chain HD CGs: {len(hc_cg_items)} -> cg.json categories={len(cg)}, total items={sum(len(c['items']) for c in cg)}")
    print(f"  In-game stickers added: {ingame_count} -> avatars.json total={len(avatars)}")


if __name__ == "__main__":
    main()
