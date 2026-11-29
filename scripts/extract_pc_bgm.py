#!/usr/bin/env python3
"""Extract and transcode all missing OST tracks from PC client AssetHash_Info + vgmstream."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

REPO_DIR = Path(r"d:\GitHub\AetherGazerArchive")
DATA_DIR = REPO_DIR / "data"
WIN_DIR = Path(r"E:\games\AetherGazerLauncher\AetherGazer\AetherGazer_Data\StreamingAssets\Windows")
BGM_OUT = REPO_DIR / "game-dump" / "bgm_mp3"
VGM_EXE = REPO_DIR / "tools" / "vgm" / "vgmstream-cli.exe"


def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    winget_dir = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    for p in winget_dir.rglob("ffmpeg.exe"):
        return str(p)
    raise FileNotFoundError("ffmpeg.exe not found")


def probe_stream_count(awb_src: Path, awb_stem: str) -> int:
    with tempfile.TemporaryDirectory() as td:
        tmp_awb = Path(td) / f"{awb_stem}.awb"
        shutil.copyfile(awb_src, tmp_awb)
        r = subprocess.run([str(VGM_EXE), "-m", str(tmp_awb)], capture_output=True, text=True)
        m = re.search(r"stream count:\s*(\d+)", r.stdout)
        return int(m.group(1)) if m else 1


def transcode_one(awb_src: Path, awb_stem: str, subsong: int, out_mp3: Path, ffmpeg_exe: str) -> tuple[str, bool, str]:
    if out_mp3.is_file() and out_mp3.stat().st_size > 10_000:
        return out_mp3.name, True, "cached"

    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        tmp_awb = td_path / f"{awb_stem}.awb"
        tmp_wav = td_path / f"{awb_stem}_s{subsong}.wav"
        tmp_mp3 = td_path / f"{awb_stem}_s{subsong}.mp3"
        shutil.copyfile(awb_src, tmp_awb)

        r1 = subprocess.run(
            [str(VGM_EXE), "-s", str(subsong), "-l", "1.0", "-f", "3.0", "-o", str(tmp_wav), str(tmp_awb)],
            capture_output=True,
            text=True,
        )
        if r1.returncode != 0 or not tmp_wav.is_file() or tmp_wav.stat().st_size < 1000:
            return out_mp3.name, False, f"vgmstream rc={r1.returncode}: {r1.stderr.strip()[:120]}"

        r2 = subprocess.run(
            [
                ffmpeg_exe,
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(tmp_wav),
                "-codec:a",
                "libmp3lame",
                "-b:a",
                "96k",
                "-ar",
                "44100",
                "-ac",
                "2",
                str(tmp_mp3),
            ],
            capture_output=True,
            text=True,
        )
        if r2.returncode != 0 or not tmp_mp3.is_file() or tmp_mp3.stat().st_size < 5_000:
            return out_mp3.name, False, f"ffmpeg rc={r2.returncode}: {r2.stderr.strip()[:120]}"

        shutil.move(str(tmp_mp3), str(out_mp3))
        return out_mp3.name, True, "transcoded"


def main() -> None:
    ffmpeg_exe = find_ffmpeg()
    BGM_OUT.mkdir(parents=True, exist_ok=True)

    ah = json.loads((WIN_DIR / "AssetHash_Info.bytes").read_text(encoding="utf-8"))
    by_lpath = {line.split("|")[0].lower(): line.split("|")[1] for line in ah["assetHashList"] if "|" in line}

    mrec = json.loads((REPO_DIR / "game-dump" / "json" / "MusicRecordCfg.json").read_text(encoding="utf-8"))
    albums = json.loads((DATA_DIR / "music_albums.json").read_text(encoding="utf-8"))
    bgm_list = json.loads((DATA_DIR / "bgm.json").read_text(encoding="utf-8"))

    stream_counts: dict[str, int] = {}
    occ_counts: dict[str, int] = {}
    tasks: dict[str, tuple[Path, str, int, Path]] = {}
    track_plan: list[tuple[dict, dict, str, Path]] = []
    missing_src: list[str] = []

    for al in albums:
        for tr in al["tracks"]:
            rec = mrec.get(str(tr["id"]), {})
            awb_stem = (rec.get("awbName") or rec.get("cuesheet") or tr.get("key") or "").strip().lower()
            if not awb_stem:
                missing_src.append(f"{tr['id']} {tr['title']} (no awbName)")
                continue

            occ = occ_counts.get(awb_stem, 0) + 1
            occ_counts[awb_stem] = occ

            h = by_lpath.get(f"{awb_stem}.awb")
            src_f = (WIN_DIR / h[0] / h[1] / f"{h}.ys") if h else None
            if src_f is None or not src_f.is_file():
                # Fall back if already playable on disk
                if tr.get("playable") and tr.get("file") and (BGM_OUT / Path(tr["file"]).name).is_file():
                    continue
                missing_src.append(f"{tr['id']} {tr['title']} ({awb_stem}.awb)")
                continue

            if occ == 1:
                subsong = 1
                out_key = awb_stem
            else:
                if awb_stem not in stream_counts:
                    stream_counts[awb_stem] = probe_stream_count(src_f, awb_stem)
                if stream_counts[awb_stem] >= occ:
                    subsong = occ
                    out_key = f"{awb_stem}_s{occ}"
                else:
                    subsong = 1
                    out_key = awb_stem

            out_mp3 = BGM_OUT / f"{out_key}.mp3"
            track_plan.append((al, tr, out_key, out_mp3))
            if out_key not in tasks:
                tasks[out_key] = (src_f, awb_stem, subsong, out_mp3)

    if missing_src:
        print(f"WARNING missing sources: {len(missing_src)} samples={missing_src[:5]}")

    failed: list[tuple[str, str]] = []
    done_ok = 0
    cached_cnt = 0
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(transcode_one, src, stem, sub, dst, ffmpeg_exe) for src, stem, sub, dst in tasks.values()]
        for fut in as_completed(futs):
            name, ok, status = fut.result()
            if ok:
                done_ok += 1
                if status == "cached":
                    cached_cnt += 1
            else:
                failed.append((name, status))

    existing_bgm_keys = {b["key"]: b for b in bgm_list}
    playable_count = 0
    for al, tr, out_key, out_mp3 in track_plan:
        if out_mp3.is_file() and out_mp3.stat().st_size > 10_000:
            rel = f"audio/bgm/{out_key}.mp3"
            tr["key"] = out_key
            tr["file"] = rel
            tr["playable"] = True
            playable_count += 1
            if out_key not in existing_bgm_keys:
                entry = {
                    "key": out_key,
                    "title": tr["title"],
                    "category": al.get("verName") or al.get("albumName") or "游戏原声",
                    "file": rel,
                }
                bgm_list.append(entry)
                existing_bgm_keys[out_key] = entry

    (DATA_DIR / "music_albums.json").write_text(json.dumps(albums, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA_DIR / "bgm.json").write_text(json.dumps(bgm_list, ensure_ascii=False, indent=2), encoding="utf-8")

    total_mp3s = list(BGM_OUT.glob("*.mp3"))
    total_mb = sum(p.stat().st_size for p in total_mp3s) / (1024 * 1024)
    print(f"Tasks finished: {done_ok}/{len(tasks)} ok (cached={cached_cnt}, newly transcoded={done_ok - cached_cnt}, failed={len(failed)})")
    if failed:
        print("Failures:", failed[:10])
    print(f"Album tracks playable: {playable_count}/{sum(len(a['tracks']) for a in albums)}")
    print(f"bgm.json total entries: {len(bgm_list)}, bgm_mp3 files: {len(total_mp3s)} ({total_mb:.1f} MB)")


if __name__ == "__main__":
    main()
