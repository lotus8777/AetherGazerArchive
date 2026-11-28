import json
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE_DIR = Path(r"D:\GitHub\AetherGazerArchive")
VO_DIR = BASE_DIR / "game-dump" / "vo_sys"
AUDIO_OUT = BASE_DIR / "game-dump" / "audio"
TMP_WAV = BASE_DIR / "game-dump" / "tmp_wav"
VGM = BASE_DIR / "tools" / "vgm" / "vgmstream-cli.exe"
DATA_DIR = BASE_DIR / "data"


def find_ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    winget_dir = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    for p in winget_dir.rglob("ffmpeg.exe"):
        return str(p)
    raise FileNotFoundError("ffmpeg.exe not found")


def process_one(args):
    slug, ffmpeg_exe = args
    awb = VO_DIR / f"{slug}.awb"
    if not awb.exists():
        return slug, []

    out_dir = AUDIO_OUT / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    files = []
    for idx in range(1, 6):
        mp3 = out_dir / f"{idx}.mp3"
        if mp3.exists() and mp3.stat().st_size > 1000:
            files.append(f"audio/{slug}/{idx}.mp3")
            continue
        wav = TMP_WAV / f"{slug}_{idx}.wav"
        r1 = subprocess.run(
            [str(VGM), "-s", str(idx), "-o", str(wav), str(awb)],
            capture_output=True,
        )
        if r1.returncode != 0 or not wav.exists():
            break
        r2 = subprocess.run(
            [ffmpeg_exe, "-y", "-loglevel", "error", "-i", str(wav), "-codec:a", "libmp3lame", "-qscale:a", "5", str(mp3)],
            capture_output=True,
        )
        wav.unlink(missing_ok=True)
        if r2.returncode == 0 and mp3.exists() and mp3.stat().st_size > 500:
            files.append(f"audio/{slug}/{idx}.mp3")
    return slug, files


def main():
    ffmpeg_exe = find_ffmpeg()
    TMP_WAV.mkdir(parents=True, exist_ok=True)
    AUDIO_OUT.mkdir(parents=True, exist_ok=True)

    mods = json.loads((DATA_DIR / "modifiers.json").read_text(encoding="utf-8"))
    slugs = [m["slug"] for m in mods]

    results = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        for slug, files in ex.map(process_one, [(s, ffmpeg_exe) for s in slugs]):
            results[slug] = files

    total_files = 0
    for m in mods:
        af = results.get(m["slug"], [])
        m["audioFiles"] = af
        total_files += len(af)

    (DATA_DIR / "modifiers.json").write_text(
        json.dumps(mods, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    shutil.rmtree(TMP_WAV, ignore_errors=True)
    print(f"Modifiers with audio: {sum(1 for v in results.values() if v)}/{len(mods)}, total mp3s: {total_files}")


if __name__ == "__main__":
    main()
