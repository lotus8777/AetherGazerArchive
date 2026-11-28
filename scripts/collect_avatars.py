#!/usr/bin/env python3
"""Collect Aether Gazer character avatars (84 modifier upper crops + official BBS Q-version stickers)."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import tempfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

API_POST = "https://bbs-api.ys4fun.com/bbs-api/post/get/{pid}?_t={ts}"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://bbs.ys4fun.com/",
}
IMG_RE = re.compile(
    r"https?://static-bbs\.ys4fun\.com/public/attachments/[^\s\"<>\\]+?\.(?:jpg|jpeg|png|webp|gif)",
    re.IGNORECASE,
)


def probe_size(path: str) -> tuple[int, int]:
    res = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "csv=p=0:s=x",
            path,
        ],
        capture_output=True,
        text=True,
    )
    if res.returncode != 0 or "x" not in res.stdout:
        return (0, 0)
    w, h = res.stdout.strip().splitlines()[0].split("x")[:2]
    return int(w), int(h)


def build_modifier_avatar(src_path: Path, out_path: Path) -> bool:
    if not src_path.is_file():
        return False
    w, h = probe_size(str(src_path))
    if w <= 0 or h <= 0:
        return False

    if h > w * 1.4:
        side = int(w * 0.86) // 2 * 2
        x = max(0, (w - side) // 2)
        y = int(h * 0.03)
    else:
        side = int(min(w, h) * 0.56) // 2 * 2
        x = max(0, (w - side) // 2)
        y = int(h * 0.04)

    side = max(128, min(side, w, h))
    if x + side > w:
        x = max(0, w - side)
    if y + side > h:
        y = max(0, h - side)

    vf = f"crop={side}:{side}:{x}:{y},scale=256:256"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(src_path), "-vf", vf, "-c:v", "libwebp", "-quality", "86", str(out_path)],
        capture_output=True,
        text=True,
    )
    return proc.returncode == 0 and out_path.is_file()


def fetch_post_images(post: dict) -> tuple[dict, list[str]]:
    pid = post.get("id") or post.get("postId")
    if not pid:
        return post, []
    url = API_POST.format(pid=pid, ts=int(time.time() * 1000))
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = str(data.get("data", {}).get("content", ""))
        imgs = list(dict.fromkeys(IMG_RE.findall(content)))
        return post, imgs
    except Exception:
        return post, []


def download_and_convert_sticker(url: str, out_path: Path) -> bool:
    req = urllib.request.Request(url, headers={"User-Agent": HEADERS["User-Agent"]})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read()
    except Exception:
        return False

    with tempfile.NamedTemporaryFile(delete=False, suffix=".img") as tf:
        tf.write(raw)
        tmp_in = tf.name
    try:
        w, h = probe_size(tmp_in)
        if w <= 0 or h <= 0:
            return False
        ratio = w / float(h)
        if not (0.8 <= ratio <= 1.25 and min(w, h) >= 160 and max(w, h) <= 800):
            return False
        vf = "scale=240:240:force_original_aspect_ratio=decrease,pad=240:240:(ow-iw)/2:(oh-ih)/2:color=0x00000000"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                tmp_in,
                "-frames:v",
                "1",
                "-vf",
                vf,
                "-c:v",
                "libwebp",
                "-quality",
                "86",
                str(out_path),
            ],
            capture_output=True,
            text=True,
        )
        return proc.returncode == 0 and out_path.is_file()
    finally:
        try:
            os.unlink(tmp_in)
        except OSError:
            pass


def extract_series(title: str) -> str:
    m = re.search(r"「([^」]+)」", title or "")
    return m.group(1).strip() if m else "官方Q版"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--modifiers-json", required=True)
    ap.add_argument("--bbs-json", required=True)
    ap.add_argument("--images-dir", default="/var/www/aether-archive/images")
    ap.add_argument("--out-dir", default="/var/www/aether-archive/images/avatars")
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--max-chibi", type=int, default=120)
    args = ap.parse_args()

    images_dir = Path(args.images_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    modifiers = json.loads(Path(args.modifiers_json).read_text(encoding="utf-8"))
    avatars: list[dict] = []

    mod_ok = 0
    for m in modifiers:
        slug = m["slug"]
        portrait_rel = m["portrait"].removeprefix("images/")
        src_path = images_dir / portrait_rel
        out_file = out_dir / f"mod-{slug}.webp"
        if out_file.is_file() or build_modifier_avatar(src_path, out_file):
            mod_ok += 1
            avatars.append(
                {
                    "id": f"mod-{slug}",
                    "name": m["name"],
                    "category": "修正者",
                    "faction": m["faction"],
                    "image": f"images/avatars/mod-{slug}.webp",
                }
            )

    posts = json.loads(Path(args.bbs_json).read_text(encoding="utf-8"))
    emo_posts = [p for p in posts if "表情" in (p.get("title") or "")]

    candidates: list[tuple[str, str]] = []
    seen_urls: set[str] = set()
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(fetch_post_images, p) for p in emo_posts]
        for fut in as_completed(futs):
            post, imgs = fut.result()
            series = extract_series(post.get("title") or "")
            for u in imgs:
                if u not in seen_urls:
                    seen_urls.add(u)
                    candidates.append((series, u))

    chibi_ok = 0
    series_counts: dict[str, int] = {}
    for series, url in candidates:
        if chibi_ok >= args.max_chibi:
            break
        idx = chibi_ok + 1
        out_file = out_dir / f"chibi-{idx:03d}.webp"
        if download_and_convert_sticker(url, out_file):
            chibi_ok += 1
            n = series_counts.get(series, 0) + 1
            series_counts[series] = n
            avatars.append(
                {
                    "id": f"chibi-{idx:03d}",
                    "name": f"{series} #{n}",
                    "category": "官方Q版",
                    "faction": series,
                    "image": f"images/avatars/chibi-{idx:03d}.webp",
                }
            )

    Path(args.out_json).write_text(json.dumps(avatars, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Modifiers avatars: {mod_ok}/{len(modifiers)}")
    print(f"BBS chibi candidates scanned: {len(candidates)}, saved: {chibi_ok}")
    print(f"Total avatars written to {args.out_json}: {len(avatars)}")


if __name__ == "__main__":
    main()
