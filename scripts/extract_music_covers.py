#!/usr/bin/env python3
"""Extract all 38 official 700x700 CD covers from PC client into WebP and update music_albums.json."""

from __future__ import annotations

import json
from pathlib import Path
import UnityPy

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"

REPO_DIR = Path(r"d:\GitHub\AetherGazerArchive")
DATA_DIR = REPO_DIR / "data"
WIN_DIR = Path(r"E:\games\AetherGazerLauncher\AetherGazer\AetherGazer_Data\StreamingAssets\Windows")
OUT_DIR = REPO_DIR / "game-dump" / "music-covers-webp"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ah = json.loads((WIN_DIR / "AssetHash_Info.bytes").read_text(encoding="utf-8"))
    by_lpath = {line.split("|")[0].lower(): line.split("|")[1] for line in ah["assetHashList"] if "|" in line}

    malb = json.loads((REPO_DIR / "game-dump" / "json" / "MusicAlbumRecordCfg.json").read_text(encoding="utf-8"))
    albums = json.loads((DATA_DIR / "music_albums.json").read_text(encoding="utf-8"))

    extracted = 0
    total_bytes = 0
    seen_covers: set[str] = set()

    for al in albums:
        rec = malb.get(str(al["id"]), {})
        cov = (rec.get("cover") or "").strip().lower()
        lp = f"textureconfig/illustratedhandbook/musiccd/{cov}.ys"
        h = by_lpath.get(lp)
        if not cov or not h:
            raise RuntimeError(f"Missing cover bundle for album {al['id']} ({al['verName']}): {lp}")

        out_path = OUT_DIR / f"{cov}.webp"
        if cov not in seen_covers:
            src = WIN_DIR / h[0] / h[1] / f"{h}.ys"
            raw = src.read_bytes()
            env = UnityPy.load(raw[raw.find(b"UnityFS"):])
            tex = None
            for obj in env.objects:
                if obj.type.name == "Texture2D":
                    tex = obj.read().image
                    break
            if tex is None:
                raise RuntimeError(f"No Texture2D in {lp}")
            rgba = tex.convert("RGBA")
            rgba.save(out_path, format="WEBP", quality=88, method=5)
            seen_covers.add(cov)
            total_bytes += out_path.stat().st_size

        al["cover"] = f"images/music-covers/{cov}.webp"
        extracted += 1

    (DATA_DIR / "music_albums.json").write_text(json.dumps(albums, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Albums updated: {extracted}/{len(albums)}, unique CD covers saved: {len(seen_covers)}, total={total_bytes / (1024 * 1024):.2f} MB")


if __name__ == "__main__":
    main()
