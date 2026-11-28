#!/usr/bin/env python3
"""Harvest missing official skins & version wallpapers from official BBS and crop/convert via ffmpeg."""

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
IMG_RE = re.compile(r"https?://static-bbs\.ys4fun\.com/[^\s\"<>\\]+?\.(?:jpg|jpeg|png|webp)", re.IGNORECASE)


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def download_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": HEADERS["User-Agent"]})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def has_libwebp() -> bool:
    out = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    return "libwebp" in out


def probe_size(path: str) -> tuple[int, int]:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", path],
        capture_output=True,
        text=True,
    )
    if res.returncode != 0 or "x" not in res.stdout:
        return (0, 0)
    w, h = res.stdout.strip().splitlines()[0].split("x")[:2]
    return int(w), int(h)


def convert_image(raw: bytes, out_path: Path, use_webp: bool, mode: str) -> tuple[int, int] | None:
    with tempfile.NamedTemporaryFile(delete=False, suffix=".img") as tf:
        tf.write(raw)
        tmp_in = tf.name
    try:
        w, h = probe_size(tmp_in)
        if w <= 0 or h <= 0:
            return None
        if mode == "skin" and min(w, h) < 400:
            return None
        if mode == "wallpaper" and max(w, h) < 800:
            return None

        vf_parts: list[str] = []
        if mode == "skin":
            # Smart-crop tall promo posters (trim top banner ~10% and bottom info bar ~16%)
            if h > w * 1.45:
                vf_parts.append("crop=iw:trunc(ih*0.74/2)*2:0:trunc(ih*0.10/2)*2")
            vf_parts.append("scale='min(1200,iw)':-2")
        else:
            if w >= h:
                vf_parts.append("scale='min(1920,iw)':-2")
            else:
                if h > w * 1.9:
                    vf_parts.append("crop=iw:trunc(ih*0.96/2)*2:0:0")
                vf_parts.append("scale=-2:'min(1920,ih)'")

        out_path.parent.mkdir(parents=True, exist_ok=True)
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", tmp_in, "-vf", ",".join(vf_parts)]
        if use_webp:
            cmd += ["-c:v", "libwebp", "-quality", "86", str(out_path)]
        else:
            cmd += ["-q:v", "3", str(out_path)]

        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0 or not out_path.is_file():
            return None
        return probe_size(str(out_path))
    finally:
        try:
            os.unlink(tmp_in)
        except OSError:
            pass


def match_modifier(title: str, modifiers: list[dict]) -> dict | None:
    # Try exact modifier name in title, then suffix after '·'
    for m in modifiers:
        if m["name"] in title:
            return m
    for m in modifiers:
        short = m["name"].split("·")[-1]
        if len(short) >= 2 and short in title:
            return m
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bbs-json", required=True)
    ap.add_argument("--skins-json", required=True)
    ap.add_argument("--modifiers-json", required=True)
    ap.add_argument("--out-dir", default="/var/www/aether-archive/images")
    ap.add_argument("--manifest", default="/tmp/bbs_media_manifest.json")
    ap.add_argument("--max-wp-posts", type=int, default=25)
    args = ap.parse_args()

    posts = json.loads(Path(args.bbs_json).read_text(encoding="utf-8"))
    skins = json.loads(Path(args.skins_json).read_text(encoding="utf-8"))
    modifiers = json.loads(Path(args.modifiers_json).read_text(encoding="utf-8"))
    out_dir = Path(args.out_dir)

    use_webp = has_libwebp()
    ext = "webp" if use_webp else "jpg"
    print(f"Image encoder: {'libwebp' if use_webp else 'mjpeg'} (.{ext})")

    existing_skin_names = {s["name"] for s in skins}
    skin_posts = [p for p in posts if p["title"].startswith("新增换装") or "全新换装" in p["title"]]

    # Part A: Missing skins
    skin_tasks = []
    seen_names: set[str] = set()
    for p in skin_posts:
        m = re.search(r"[「『]([^」』]+)[」』]", p["title"])
        sname = m.group(1).strip() if m else ""
        if not sname or sname in existing_skin_names or sname in seen_names:
            continue
        mod = match_modifier(p["title"], modifiers)
        if not mod:
            continue
        seen_names.add(sname)
        skin_tasks.append((p, sname, mod))

    print(f"Missing skin posts to harvest: {len(skin_tasks)}")
    harvested_skins: list[dict] = []

    def proc_skin(item: tuple[dict, str, dict]) -> dict | None:
        p, sname, mod = item
        pid = int(p["id"])
        d = fetch_json(API_POST.format(pid=pid, ts=int(time.time() * 1000))).get("data") or {}
        imgs = list(dict.fromkeys(IMG_RE.findall(d.get("content") or "")))
        for u in imgs:
            try:
                raw = download_bytes(u)
            except Exception:
                continue
            rel = f"bbs-skins/skin-{pid}.{ext}"
            sz = convert_image(raw, out_dir / rel, use_webp, "skin")
            if sz:
                return {
                    "name": sname,
                    "faction": mod["faction"],
                    "image": f"images/{rel}",
                    "modifierName": mod["name"],
                    "modifierSlug": mod["slug"],
                    "obtain": "官方换装",
                    "postId": pid,
                }
        return None

    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(proc_skin, t) for t in skin_tasks]
        for fut in as_completed(futs):
            res = fut.result()
            if res:
                harvested_skins.append(res)
    harvested_skins.sort(key=lambda x: x["postId"], reverse=True)
    print(f"Harvested skins: {len(harvested_skins)}")

    # Part B: Official version wallpapers (latest N posts)
    wp_posts = [p for p in posts if "版本壁纸分享" in p["title"]][: args.max_wp_posts]
    print(f"Wallpaper posts to harvest: {len(wp_posts)}")

    wp_jobs = []
    for p in wp_posts:
        pid = int(p["id"])
        m = re.search(r"[「『]([^」』]+)[」』]", p["title"])
        ver_label = m.group(1) if m else p["title"].replace("版本壁纸分享", "").strip()
        d = fetch_json(API_POST.format(pid=pid, ts=int(time.time() * 1000))).get("data") or {}
        imgs = list(dict.fromkeys(IMG_RE.findall(d.get("content") or "")))
        for idx, u in enumerate(imgs, 1):
            wp_jobs.append((pid, ver_label, idx, u))
        time.sleep(0.08)

    print(f"Total wallpaper image candidates: {len(wp_jobs)}")
    wp_pc: list[dict] = []
    wp_mobile: list[dict] = []

    def proc_wp(job: tuple[int, str, int, str]) -> tuple[str, dict] | None:
        pid, ver_label, idx, u = job
        try:
            raw = download_bytes(u)
        except Exception:
            return None
        rel = f"bbs-wallpapers/wp-{pid}-{idx}.{ext}"
        sz = convert_image(raw, out_dir / rel, use_webp, "wallpaper")
        if not sz:
            return None
        w, h = sz
        item = {
            "title": f"{ver_label} · #{idx}",
            "alt": f"{ver_label} 官方壁纸 {idx}",
            "resolution": f"{w}×{h}",
            "image": f"images/{rel}",
            "_order": (-pid, idx),
        }
        return ("pc" if w >= h else "mobile", item)

    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(proc_wp, j) for j in wp_jobs]
        for fut in as_completed(futs):
            res = fut.result()
            if not res:
                continue
            kind, item = res
            if kind == "pc":
                wp_pc.append(item)
            else:
                wp_mobile.append(item)

    wp_pc.sort(key=lambda x: x.pop("_order"))
    wp_mobile.sort(key=lambda x: x.pop("_order"))
    print(f"Harvested wallpapers -> PC: {len(wp_pc)}, Mobile: {len(wp_mobile)}")

    manifest = {
        "skins": harvested_skins,
        "wallpapers_pc": wp_pc,
        "wallpapers_mobile": wp_mobile,
    }
    Path(args.manifest).write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Wrote manifest:", args.manifest)


if __name__ == "__main__":
    main()
