#!/usr/bin/env python3
"""
Extract and decrypt all 302 CRI Sofdec2 (.usm disguised as .ys) videos from the
Aether Gazer PC client into playable H.264/AAC .mp4 files under game-dump/videos/.
"""
from __future__ import annotations

import concurrent.futures
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from wannacri.usm import Usm

REPO_ROOT = Path(__file__).resolve().parent.parent
PC_WIN_ROOT = Path(
    r"E:\games\AetherGazerLauncher\AetherGazer\AetherGazer_Data\StreamingAssets\Windows"
)
ASSET_HASH_PATH = PC_WIN_ROOT / "AssetHash_Info.bytes"
OUT_ROOT = REPO_ROOT / "game-dump" / "videos"
MANIFEST_PATH = OUT_ROOT / "manifest.json"
VGMSTREAM_EXE = REPO_ROOT / "tools" / "vgm" / "vgmstream-cli.exe"

USM_KEY = 0x15E887143BFF51C6


def find_ffmpeg() -> str:
    winget_link = Path(r"C:\Users\Administrator\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe")
    if winget_link.is_file():
        return str(winget_link)
    found = shutil.which("ffmpeg")
    if found:
        return found
    for p in Path(r"C:\Users\Administrator\AppData\Local\Microsoft\WinGet").rglob("ffmpeg.exe"):
        return str(p)
    raise FileNotFoundError("ffmpeg.exe not found")


FFMPEG_EXE = find_ffmpeg()


def process_one(item: tuple[str, str, int]) -> dict:
    logical_path, bundle_hash, _ = item
    # logical_path e.g. "SofdecAsset/story/101161101.usm"
    rel = logical_path
    if rel.lower().startswith("sofdecasset/"):
        rel = rel[len("sofdecasset/"):]
    out_mp4 = (OUT_ROOT / rel).with_suffix(".mp4")
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    if out_mp4.is_file() and out_mp4.stat().st_size > 1024:
        return {
            "logicalPath": logical_path,
            "file": out_mp4.relative_to(OUT_ROOT).as_posix(),
            "sizeBytes": out_mp4.stat().st_size,
            "status": "skipped_existing",
        }

    phys_ys = PC_WIN_ROOT / bundle_hash[0] / bundle_hash[1] / f"{bundle_hash}.ys"
    if not phys_ys.is_file():
        return {
            "logicalPath": logical_path,
            "file": "",
            "sizeBytes": 0,
            "status": f"missing_source:{phys_ys}",
        }

    with tempfile.TemporaryDirectory(prefix="ag_usm_") as tmpdir:
        tmp_path = Path(tmpdir)
        demux_dir = tmp_path / "demux"
        usm = Usm.open(str(phys_ys), key=USM_KEY, encoding="latin1")
        usm.demux(str(demux_dir))
        del usm

        vids = sorted(
            [
                p for p in demux_dir.rglob("*")
                if p.is_file() and p.suffix.lower() in (".ivf", ".m2v", ".h264", ".mp4", ".sfv")
                and "_alpha" not in p.name.lower()
            ],
            key=lambda p: p.stat().st_size,
            reverse=True,
        )
        if not vids:
            return {
                "logicalPath": logical_path,
                "file": "",
                "sizeBytes": 0,
                "status": "no_video_stream",
            }
        vid_file = vids[0]

        auds = sorted(
            [
                p for p in demux_dir.rglob("*")
                if p.is_file() and p.suffix.lower() in (".sfa", ".adx", ".hca", ".wav")
            ],
            key=lambda p: p.name,
        )

        tmp_mp4 = out_mp4.with_suffix(".tmp.mp4")
        cmd = [FFMPEG_EXE, "-y", "-v", "error", "-i", str(vid_file)]

        has_audio = False
        if auds:
            aud_file = auds[0]
            hdr4 = aud_file.read_bytes()[:4]
            if hdr4[:3] == b"HCA" or (hdr4[0] == 0xC8 and hdr4[1:3] == b"CA"):
                wav_file = tmp_path / "audio.wav"
                r_vgm = subprocess.run(
                    [str(VGMSTREAM_EXE), "-o", str(wav_file), str(aud_file)],
                    capture_output=True,
                    text=True,
                )
                if r_vgm.returncode == 0 and wav_file.is_file():
                    cmd += ["-i", str(wav_file)]
                    has_audio = True
            else:
                cmd += ["-f", "adx", "-i", str(aud_file)]
                has_audio = True

        cmd += [
            "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "22",
            "-pix_fmt", "yuv420p",
        ]
        if has_audio:
            cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
        else:
            cmd += ["-an"]
        cmd += ["-movflags", "+faststart", str(tmp_mp4)]

        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0 or not tmp_mp4.is_file() or tmp_mp4.stat().st_size < 1024:
            if tmp_mp4.exists():
                tmp_mp4.unlink()
            return {
                "logicalPath": logical_path,
                "file": "",
                "sizeBytes": 0,
                "status": f"ffmpeg_err:{res.stderr.strip()[:200]}",
            }

        tmp_mp4.replace(out_mp4)
        return {
            "logicalPath": logical_path,
            "file": out_mp4.relative_to(OUT_ROOT).as_posix(),
            "sizeBytes": out_mp4.stat().st_size,
            "hasAudio": has_audio,
            "status": "ok",
        }


def main() -> None:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    ah = json.loads(ASSET_HASH_PATH.read_text(encoding="utf-8"))
    targets: list[tuple[str, str, int]] = []
    for line in ah["assetHashList"]:
        parts = line.split("|")
        if parts[0].lower().endswith(".usm"):
            targets.append((parts[0], parts[1], int(parts[2])))

    print(f"Found {len(targets)} .usm videos in PC client. Using ffmpeg: {FFMPEG_EXE}")
    workers = min(4, max(2, (os.cpu_count() or 4) // 2))
    results: list[dict] = []
    ok_cnt = 0
    skip_cnt = 0
    err_cnt = 0

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for idx, res in enumerate(ex.map(process_one, targets), start=1):
            results.append(res)
            st = res["status"]
            if st == "ok":
                ok_cnt += 1
            elif st == "skipped_existing":
                skip_cnt += 1
            else:
                err_cnt += 1
                print(f"  [ERR] {res['logicalPath']} -> {st}", flush=True)
            if idx % 25 == 0 or idx == len(targets):
                print(
                    f"Progress: {idx}/{len(targets)} (ok={ok_cnt}, skipped={skip_cnt}, err={err_cnt})",
                    flush=True,
                )

    total_mb = sum(r["sizeBytes"] for r in results) / (1024 * 1024)
    MANIFEST_PATH.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Done! Extracted/verified {ok_cnt + skip_cnt}/{len(targets)} MP4 videos ({total_mb:.1f} MB) -> {OUT_ROOT}")


if __name__ == "__main__":
    main()
