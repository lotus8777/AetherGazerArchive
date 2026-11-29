#!/usr/bin/env python3
"""
Deduplicate Modifier.skins in data/modifiers.json and clean skin captions
so each modifier's 换装 tab shows unique outfits with clean names.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MODIFIERS_JSON = REPO_ROOT / "data" / "modifiers.json"
SKINS_JSON = REPO_ROOT / "data" / "skins.json"


def clean_caption(cap: str) -> str:
    c = (cap or "").strip()
    c = re.sub(r"\.(png|jpg|jpeg|webp)$", "", c, flags=re.I)
    c = re.sub(r"^角色皮肤\s+\S+\s+", "", c)
    return c.strip()


def image_priority(img: str) -> int:
    s = (img or "").strip().lower()
    if s.startswith("images/pack-skins/"):
        return 0
    if s.startswith("images/pc-skins/"):
        return 1
    if not s.startswith("images/bbs-skins/"):
        return 2
    return 3


def main() -> None:
    mods = json.loads(MODIFIERS_JSON.read_text(encoding="utf-8"))
    skins = json.loads(SKINS_JSON.read_text(encoding="utf-8"))
    sj_images = {(s.get("modifierSlug"), s.get("name")): (s.get("image") or "").strip() for s in skins}

    before_total = 0
    after_total = 0
    dedup_mod_count = 0

    for m in mods:
        raw_skins = m.get("skins") or []
        before_total += len(raw_skins)
        if not raw_skins:
            continue

        grouped: dict[str, list[dict[str, str]]] = {}
        order: list[str] = []
        for sk in raw_skins:
            img = (sk.get("image") or "").strip()
            if not img:
                continue
            cname = clean_caption(sk.get("caption") or "")
            if not cname:
                continue
            if cname not in grouped:
                grouped[cname] = []
                order.append(cname)
            grouped[cname].append({"image": img, "caption": cname})

        cleaned: list[dict[str, str]] = []
        seen_imgs: set[str] = set()
        for cname in order:
            cands = grouped[cname]
            sj_img = sj_images.get((m["slug"], cname), "")
            # Pick best candidate using fixed priority (pack-skins > pc-skins > slug dir > bbs-skins)
            best = min(
                enumerate(cands),
                key=lambda iv: (image_priority(iv[1]["image"]), 0 if iv[1]["image"] == sj_img else 1, iv[0]),
            )[1]
            if best["image"] in seen_imgs:
                continue
            seen_imgs.add(best["image"])
            cleaned.append({"image": best["image"], "caption": cname})

        if len(cleaned) != len(raw_skins) or cleaned != raw_skins:
            dedup_mod_count += 1
        m["skins"] = cleaned
        after_total += len(cleaned)

    MODIFIERS_JSON.write_text(json.dumps(mods, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    empty_skins = sum(1 for s in skins if not (s.get("image") or "").strip())
    empty_mods = sum(1 for m in mods for sk in (m.get("skins") or []) if not (sk.get("image") or "").strip())
    print(f"ModifierSkins before={before_total}, after={after_total}, removed={before_total - after_total}, modified_mods={dedup_mod_count}")
    print(f"Empty images -> skins.json={empty_skins}, modifiers.json={empty_mods}")

    if after_total != 101 or empty_skins != 0 or empty_mods != 0:
        raise RuntimeError(f"Unexpected counts: after={after_total}, empty_skins={empty_skins}, empty_mods={empty_mods}")


if __name__ == "__main__":
    main()
