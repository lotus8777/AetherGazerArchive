#!/usr/bin/env python3
"""Extract official 680x680 权钥同调 (weaponmodule) artworks from PC client into WebP."""

from __future__ import annotations

import json
import re
from pathlib import Path
import UnityPy

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"

REPO_DIR = Path(r"d:\GitHub\AetherGazerArchive")
DATA_DIR = REPO_DIR / "data"
WIN_DIR = Path(r"E:\games\AetherGazerLauncher\AetherGazer\AetherGazer_Data\StreamingAssets\Windows")
OUT_DIR = REPO_DIR / "game-dump" / "weapon-modules-webp"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ah = json.loads((WIN_DIR / "AssetHash_Info.bytes").read_text(encoding="utf-8"))
    by_lpath = {line.split("|")[0].lower(): line.split("|")[1] for line in ah["assetHashList"] if "|" in line}

    mods = json.loads((DATA_DIR / "modifiers.json").read_text(encoding="utf-8"))
    funcs = json.loads((DATA_DIR / "functors.json").read_text(encoding="utf-8"))

    wm_by_slug: dict[str, str] = {}
    extracted = 0
    total_bytes = 0

    for m in mods:
        slug = m["slug"]
        hid = next((str(e["value"]).strip() for e in m.get("archive", []) if e.get("label") == "ID"), "")
        lp = f"textureconfig/weaponmodule/{hid}.ys"
        h = by_lpath.get(lp)
        if not hid or not h:
            m["weaponModuleIcon"] = ""
            continue

        src = WIN_DIR / h[0] / h[1] / f"{h}.ys"
        if not src.is_file():
            m["weaponModuleIcon"] = ""
            continue

        raw = src.read_bytes()
        idx = raw.find(b"UnityFS")
        if idx < 0:
            m["weaponModuleIcon"] = ""
            continue

        env = UnityPy.load(raw[idx:])
        tex = None
        for obj in env.objects:
            if obj.type.name == "Texture2D":
                tex = obj.read().image
                break
        if tex is None:
            m["weaponModuleIcon"] = ""
            continue

        rgba = tex.convert("RGBA")
        out_path = OUT_DIR / f"{slug}.webp"
        rgba.save(out_path, format="WEBP", quality=88, method=6)
        rel = f"images/weapon-modules/{slug}.webp"
        m["weaponModuleIcon"] = rel
        wm_by_slug[slug] = rel
        extracted += 1
        total_bytes += out_path.stat().st_size

    for f in funcs:
        f["weaponModuleIcon"] = wm_by_slug.get(f.get("modifierSlug", ""), "")

    (DATA_DIR / "modifiers.json").write_text(json.dumps(mods, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA_DIR / "functors.json").write_text(json.dumps(funcs, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Extracted weapon modules: {extracted}/{len(mods)}, total={total_bytes / (1024 * 1024):.2f} MB")


if __name__ == "__main__":
    main()
