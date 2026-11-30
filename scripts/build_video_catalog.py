#!/usr/bin/env python3
"""
Build data/videos.json, generate lightweight WebP video poster thumbnails under
game-dump/videos/thumbs/, and link DLC/draw videos to data/skins.json & data/modifiers.json.
"""
from __future__ import annotations

import concurrent.futures
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
VIDEOS_ROOT = REPO_ROOT / "game-dump" / "videos"
THUMBS_DIR = VIDEOS_ROOT / "thumbs"
MANIFEST_PATH = VIDEOS_ROOT / "manifest.json"
DATA_DIR = REPO_ROOT / "data"
JSON_DIR = REPO_ROOT / "game-dump" / "json"


def find_ffmpeg() -> str:
    wg = Path(r"C:\Users\Administrator\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe")
    if wg.is_file():
        return str(wg)
    found = shutil.which("ffmpeg")
    if found:
        return found
    for p in Path(r"C:\Users\Administrator\AppData\Local\Microsoft\WinGet").rglob("ffmpeg.exe"):
        return str(p)
    raise FileNotFoundError("ffmpeg.exe not found")


FFMPEG_EXE = find_ffmpeg()


def norm(s: str) -> str:
    return re.sub(r"[·・\s\-—_]", "", s or "")


def make_thumb(item: tuple[str, str]) -> tuple[str, bool]:
    rel_video, thumb_name = item
    src = VIDEOS_ROOT / rel_video
    dst = THUMBS_DIR / thumb_name
    if dst.is_file() and dst.stat().st_size > 500:
        return thumb_name, True

    dst.parent.mkdir(parents=True, exist_ok=True)
    for ss in ("00:00:02", "00:00:00"):
        res = subprocess.run(
            [
                FFMPEG_EXE, "-y", "-v", "error",
                "-ss", ss, "-i", str(src),
                "-frames:v", "1",
                "-vf", "scale=480:-2",
                "-c:v", "libwebp", "-quality", "80",
                str(dst),
            ],
            capture_output=True,
            text=True,
        )
        if res.returncode == 0 and dst.is_file() and dst.stat().st_size > 500:
            return thumb_name, True
    return thumb_name, False


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    mods = json.loads((DATA_DIR / "modifiers.json").read_text(encoding="utf-8"))
    skins = json.loads((DATA_DIR / "skins.json").read_text(encoding="utf-8"))
    hcfg = json.loads((JSON_DIR / "HeroCfg.json").read_text(encoding="utf-8"))
    scfg = json.loads((JSON_DIR / "SkinCfg.json").read_text(encoding="utf-8"))
    stcfg = json.loads((JSON_DIR / "StoryCfg.json").read_text(encoding="utf-8"))

    # Map heroId -> modifier
    hero_by_norm: dict[str, int] = {}
    for k, h in sorted(hcfg.items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 999999):
        if not k.isdigit() or not isinstance(h, dict) or int(k) >= 5000:
            continue
        nm, sf = h.get("name", ""), h.get("suffix", "")
        for cand in (f"{sf}·{nm}", f"{nm}·{sf}", f"{sf}{nm}", f"{nm}{sf}"):
            if cand and norm(cand) not in hero_by_norm:
                hero_by_norm[norm(cand)] = int(k)
    for k, h in sorted(hcfg.items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 999999):
        if not k.isdigit() or not isinstance(h, dict) or int(k) >= 5000:
            continue
        nm = h.get("name", "")
        if nm and norm(nm) not in hero_by_norm:
            hero_by_norm[norm(nm)] = int(k)

    mod_by_hid: dict[int, dict] = {}
    for m in mods:
        hid = hero_by_norm.get(norm(m["name"]))
        if hid:
            mod_by_hid[hid] = m

    # Map picture_id -> skin info
    skin_info_by_pid: dict[str, dict] = {}
    pid_by_mod_skin: dict[tuple[str, str], str] = {}
    for k, v in scfg.items():
        if not k.isdigit() or not isinstance(v, dict):
            continue
        hid = v.get("hero")
        if hid not in mod_by_hid or v["id"] == hid:
            continue
        pid = str(v.get("picture_id") or v["id"])
        m = mod_by_hid[hid]
        sname = v.get("name", "")
        skin_info_by_pid[pid] = {
            "skinName": sname,
            "modifierName": m["name"],
            "modifierSlug": m["slug"],
            "faction": m["faction"],
        }
        pid_by_mod_skin[(m["slug"], sname)] = pid

    # Map story video stem -> title from StoryCfg
    story_title_by_stem: dict[str, str] = {}
    for k, v in stcfg.items():
        if not isinstance(v, dict):
            continue
        for fv in v.values():
            if isinstance(fv, str) and "SofdecAsset/" in fv:
                stem = Path(fv).stem.lower()
                if v.get("name"):
                    story_title_by_stem[stem] = v["name"]

    video_files = {r["file"] for r in manifest if r.get("file")}

    # 1. Link DLC videos to skins.json & modifiers.json
    dlc_linked_skins = 0
    for s in skins:
        pid = pid_by_mod_skin.get((s.get("modifierSlug", ""), s.get("name", "")))
        vurl = ""
        if pid:
            for sfx in ("_login.mp4", "_loop.mp4"):
                cand = f"function/dlc/{pid}{sfx}"
                if cand in video_files:
                    vurl = f"videos/{cand}"
                    break
        s["videoUrl"] = vurl
        if vurl:
            dlc_linked_skins += 1

    draw_linked_mods = 0
    dlc_linked_mod_skins = 0
    for m in mods:
        hid = hero_by_norm.get(norm(m["name"]))
        durl = ""
        if hid:
            for sfx in ("_start.mp4", "_loop.mp4"):
                cand = f"function/draw/{hid}{sfx}"
                if cand in video_files:
                    durl = f"videos/{cand}"
                    break
        m["drawVideo"] = durl
        if durl:
            draw_linked_mods += 1
        for sk in m.get("skins") or []:
            pid = pid_by_mod_skin.get((m["slug"], sk.get("caption", "")))
            svurl = ""
            if pid:
                for sfx in ("_login.mp4", "_loop.mp4"):
                    cand = f"function/dlc/{pid}{sfx}"
                    if cand in video_files:
                        svurl = f"videos/{cand}"
                        break
            sk["videoUrl"] = svurl
            if svurl:
                dlc_linked_mod_skins += 1

    (DATA_DIR / "skins.json").write_text(json.dumps(skins, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (DATA_DIR / "modifiers.json").write_text(json.dumps(mods, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 2. Generate WebP thumbnails for all 302 videos
    thumb_tasks: list[tuple[str, str]] = []
    for r in manifest:
        rel = r["file"]
        tname = rel.replace("/", "__").replace(".mp4", ".webp")
        thumb_tasks.append((rel, tname))

    workers = min(6, max(2, os.cpu_count() or 4))
    thumb_ok: dict[str, bool] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for tname, ok in ex.map(make_thumb, thumb_tasks):
            thumb_ok[tname] = ok

    # 3. Build data/videos.json
    cat_names = {
        "story": "剧情过场",
        "dlc": "皮肤动态",
        "draw": "角色抽卡",
        "activity": "活动与卡池",
    }
    videos_out: list[dict] = []
    for r in sorted(manifest, key=lambda x: x["file"]):
        rel = r["file"]
        stem = Path(rel).stem
        tname = rel.replace("/", "__").replace(".mp4", ".webp")
        poster = f"videos/thumbs/{tname}" if thumb_ok.get(tname) else ""

        mod_slug = ""
        mod_name = ""
        faction = ""
        skin_name = ""

        if rel.startswith("story/"):
            cat = "story"
            st_title = story_title_by_stem.get(stem.lower(), "")
            title = f"{st_title}（{stem}）" if st_title else f"剧情过场 · {stem}"
        elif rel.startswith("function/dlc/"):
            cat = "dlc"
            m_pid = re.match(r"^(\d+)_?(login|loop|start)?", stem, re.I)
            pid = m_pid.group(1) if m_pid else ""
            kind = (m_pid.group(2) or "").lower() if m_pid else ""
            kind_lbl = "登录动态" if kind == "login" else ("循环待机" if kind == "loop" else "皮肤动态")
            info = skin_info_by_pid.get(pid)
            if info:
                mod_slug = info["modifierSlug"]
                mod_name = info["modifierName"]
                faction = info["faction"]
                skin_name = info["skinName"]
                title = f"{skin_name} · {mod_name}（{kind_lbl}）"
            else:
                title = f"皮肤动态 · {stem}"
        elif rel.startswith("function/draw/"):
            cat = "draw"
            m_id = re.match(r"^(\d+)_?(.*)", stem)
            code = m_id.group(1) if m_id else ""
            rest = (m_id.group(2) if m_id else "").lower()
            kind_lbl = "抽卡入场" if "start" in rest else ("抽卡循环" if "loop" in rest else "抽卡动画")
            if code in skin_info_by_pid:
                info = skin_info_by_pid[code]
                mod_slug = info["modifierSlug"]
                mod_name = info["modifierName"]
                faction = info["faction"]
                skin_name = info["skinName"]
                title = f"{mod_name}「{skin_name}」· {kind_lbl}"
            elif code.isdigit() and int(code[:4]) in mod_by_hid:
                m = mod_by_hid[int(code[:4])]
                mod_slug = m["slug"]
                mod_name = m["name"]
                faction = m["faction"]
                title = f"{mod_name} · {kind_lbl}"
            else:
                title = f"角色抽卡 · {stem}"
        else:
            cat = "activity"
            if rel.startswith("function/pool/"):
                m_p = re.match(r"^pool_(\d+)", stem)
                if m_p and int(m_p.group(1)) in mod_by_hid:
                    m = mod_by_hid[int(m_p.group(1))]
                    mod_slug = m["slug"]
                    mod_name = m["name"]
                    faction = m["faction"]
                    title = f"{mod_name} · 卡池预告"
                else:
                    title = f"卡池动画 · {stem}"
            elif rel.startswith("function/login/"):
                title = f"客户端登录背景 · {stem}"
            elif rel.startswith("function/"):
                title = f"跃迁招募特效 · {stem}"
            else:
                title = f"活动动画 · {stem}"

        videos_out.append({
            "id": rel.replace(".mp4", ""),
            "category": cat,
            "categoryName": cat_names[cat],
            "title": title,
            "modifierName": mod_name,
            "modifierSlug": mod_slug,
            "faction": faction,
            "skinName": skin_name,
            "videoUrl": f"videos/{rel}",
            "posterUrl": poster,
            "sizeBytes": r["sizeBytes"],
            "hasAudio": bool(r.get("hasAudio", True)),
        })

    # Sort nicely: story, dlc, draw, activity
    cat_order = {"story": 0, "dlc": 1, "draw": 2, "activity": 3}
    videos_out.sort(key=lambda v: (cat_order.get(v["category"], 9), v["id"]))

    (DATA_DIR / "videos.json").write_text(json.dumps(videos_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ok_thumbs = sum(1 for v in videos_out if v["posterUrl"])
    print(f"Built data/videos.json: {len(videos_out)} videos, {ok_thumbs} WebP posters")
    print(f"Linked DLC videos -> skins.json: {dlc_linked_skins}/{len(skins)}, modifier skins: {dlc_linked_mod_skins}")
    print(f"Linked Draw videos -> modifiers.json: {draw_linked_mods}/{len(mods)}")


if __name__ == "__main__":
    main()
