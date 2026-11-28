#!/usr/bin/env python3
"""Enrich story_chapters.json, story.json, and bbs_versions.json with official BBS timelines."""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(r"D:\GitHub\AetherGazerArchive")
BBS_PATH = BASE_DIR / "game-dump" / "bbs_official.json"
DATA_DIR = BASE_DIR / "data"

TZ8 = timezone(timedelta(hours=8))


def fmt_date(ms: int | str | None) -> str:
    if not ms:
        return ""
    return datetime.fromtimestamp(int(ms) / 1000, TZ8).strftime("%Y-%m-%d")


def extract_launch_date(post: dict) -> str:
    pub = fmt_date(post.get("issueDate") or post.get("createDate"))
    year = int(pub[:4]) if pub else 2022
    txt = post.get("contentText") or ""
    haystack = txt[:800] + "\n" + (post.get("title") or "")
    m = re.search(
        r"(?:(202\d)\s*年\s*)?(\d{1,2})\s*月\s*(\d{1,2})\s*日[^。\n]{0,24}?(?:正式开启|开启|版本更新|停机维护|维护|上线|登场)",
        haystack,
    )
    if m:
        y = int(m.group(1)) if m.group(1) else year
        mo, dy = int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12 and 1 <= dy <= 31:
            return f"{y:04d}-{mo:02d}-{dy:02d}"
    return pub


def build_bbs_versions(posts: list[dict]) -> list[dict]:
    versions: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for p in sorted(posts, key=lambda x: x.get("issueDate") or x.get("createDate") or 0):
        t = p.get("title") or ""
        ver = ""
        theme = ""
        m = re.search(r"V?(\d+\.\d+)\s*版本[「『]([^」』]+)[」』]版本一览", t)
        if m:
            ver, theme = f"V{m.group(1)}", m.group(2)
        elif "版本更新公告" in t or "陪伴服版本更新说明公告" in t:
            m2 = re.search(r"(?:V(\d+\.\d+))?[「『]([^」』]+)[」』]", t)
            if m2:
                ver = f"V{m2.group(1)}" if m2.group(1) else "V1.0+"
                theme = m2.group(2)
        elif p.get("id") == 2051:
            ver, theme = "V1.0", "公测启程"
        elif p.get("id") == 45671:
            ver, theme = "V1.1", "迷蝶所归处"
        elif p.get("id") == 430649:
            ver, theme = "V5.3+", "人间世"

        if not ver:
            continue

        rel_date = extract_launch_date(p)
        if p.get("id") == 67430:
            rel_date = "2022-08-18"
        elif p.get("id") == 80315:
            rel_date = "2022-09-29"
        elif p.get("id") == 45671:
            rel_date = "2022-05-26"
        elif p.get("id") == 2051:
            rel_date = "2022-04-22"

        key = (ver, theme)
        if key in seen:
            continue
        seen.add(key)

        lines = [ln.strip() for ln in (p.get("contentText") or "").splitlines() if ln.strip()]
        summary = " ".join(lines[:3])
        if len(summary) > 180:
            summary = summary[:177] + "…"

        versions.append({
            "postId": p["id"],
            "version": ver,
            "theme": theme,
            "title": t,
            "releaseDate": rel_date,
            "category": p.get("categoryName") or "",
            "summary": summary,
            "url": p["url"],
        })
    return versions


# Exact BBS-verified chapter timeline mapping (all 40 chapters in story_chapters.json)
CHAPTER_TIMELINE: dict[int, tuple[str, str, int]] = {
    10100: ("V1.0 公测首发", "2022-04-22", 2725),
    10101: ("V1.0 公测首发", "2022-04-22", 2725),
    10102: ("V1.0 公测首发", "2022-04-22", 2725),
    10103: ("V1.0 公测首发", "2022-04-22", 2725),
    10104: ("V1.0 公测首发", "2022-04-22", 2725),
    10105: ("V1.0 公测首发", "2022-04-22", 2725),
    10106: ("V1.0 公测首发", "2022-04-22", 2725),
    10107: ("V1.0 公测首发", "2022-04-22", 2725),
    10108: ("V1.0 公测首发", "2022-04-22", 2725),
    10109: ("V1.0 公测首发", "2022-04-22", 2725),
    10110: ("V1.3 铃兰灯下影", "2022-08-18", 67430),
    10111: ("V1.4 百年盛典", "2022-09-29", 80315),
    10112: ("V1.6 空白之梦（梦纱篇）", "2022-12-22", 99737),
    11112: ("V1.6 空白之梦（游园篇）", "2023-01-12", 102594),
    12112: ("V1.6 空白之梦（追忆篇）", "2023-01-12", 102594),
    10113: ("V2.0 暮起云歌", "2023-03-30", 116805),
    11113: ("V2.0 暮起云歌（二期）", "2023-04-27", 123163),
    12113: ("V2.0 暮起云歌（后篇）", "2023-05-16", 127418),
    10114: ("V2.1 赤宵天倾", "2023-06-08", 129328),
    10115: ("V2.2 龙偃夜明", "2023-07-20", 132063),
    11115: ("V2.2 龙偃夜明", "2023-07-20", 132063),
    12115: ("V2.2 龙偃夜明", "2023-07-20", 132063),
    10116: ("V2.5 百兽夜行", "2023-10-12", 154744),
    11116: ("V2.5 百兽夜行", "2023-10-12", 154744),
    10117: ("V2.6 鸦杀荧惑", "2023-11-09", 156293),
    11117: ("V2.6 鸦杀荧惑", "2023-11-09", 156293),
    10118: ("V2.11 人神倾落", "2024-03-21", 164492),
    11118: ("V2.11 人神倾落", "2024-03-21", 164492),
    10119: ("V3.0 远遥空庭", "2024-04-11", 166550),
    10120: ("V3.6 高墙上下事", "2024-09-26", 262594),
    11120: ("V3.6 高墙上下事", "2024-09-26", 262594),
    10121: ("V4.1 苦岸行旅", "2025-05-08", 346342),
    11121: ("V4.1 苦岸行旅", "2025-05-08", 346342),
    12121: ("V4.1 苦岸行旅", "2025-05-08", 346342),
    10122: ("V4.5 劫乘大千", "2025-09-25", 360106),
    10123: ("V4.8 知北游", "2026-02-05", 372422),
    11123: ("V4.8 知北游", "2026-02-05", 372422),
    10124: ("V5.0 览宙合", "2026-04-02", 376313),
    10125: ("V5.1 入无间", "2026-05-28", 421206),
    10126: ("V5.3 陪伴服更新", "2026-11-12", 430649),
}


def main() -> None:
    posts = json.loads(BBS_PATH.read_text(encoding="utf-8"))
    by_id = {int(p["id"]): p for p in posts}

    versions = build_bbs_versions(posts)
    (DATA_DIR / "bbs_versions.json").write_text(
        json.dumps(versions, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    chapters_path = DATA_DIR / "story_chapters.json"
    chapters = json.loads(chapters_path.read_text(encoding="utf-8"))
    unmatched = []
    for ch in chapters:
        cid = int(ch["id"])
        info = CHAPTER_TIMELINE.get(cid)
        if not info:
            unmatched.append(cid)
            continue
        ver, rel_date, pid = info
        ch["version"] = ver
        ch["releaseDate"] = rel_date
        ch["bbsUrl"] = f"https://bbs.ys4fun.com/posts/{pid}"

    chapters_path.write_text(json.dumps(chapters, ensure_ascii=False, indent=2), encoding="utf-8")

    # Rebuild story.json (main = all 40 chapters summarized cleanly + events = full official version archive)
    story_path = DATA_DIR / "story.json"
    story = json.loads(story_path.read_text(encoding="utf-8"))
    old_main_summaries = {m.get("title", ""): m.get("summary", "") for m in story.get("main", [])}

    main_list = []
    for ch in chapters:
        ch_num = ch.get("chapterNum") or ""
        label = "序章" if ch_num == "0" else f"第 {ch_num} 章"
        first_desc = ""
        for st in ch.get("stages") or []:
            for nd in st.get("nodes") or []:
                if nd.get("desc"):
                    first_desc = nd["desc"].replace("\n", " ")
                    break
            if first_desc:
                break
        summary = old_main_summaries.get(ch["title"], "") or (
            first_desc[:120] + "…" if len(first_desc) > 120 else first_desc
        )
        main_list.append({
            "chapter": label,
            "title": ch["title"],
            "version": ch.get("version", ""),
            "releaseDate": ch.get("releaseDate", ""),
            "summary": summary,
            "bbsUrl": ch.get("bbsUrl", ""),
        })

    # Merge official version list into story["events"] chronologically
    old_ev_by_title = {e.get("title", ""): e for e in story.get("events", [])}
    events_list = []
    for v in versions:
        if v["version"] == "V1.0":
            continue
        old = old_ev_by_title.get(v["theme"])
        summary = old["summary"] if old and old.get("summary") else v["summary"]
        events_list.append({
            "title": v["theme"],
            "version": v["version"],
            "releaseDate": v["releaseDate"],
            "summary": summary,
            "bbsUrl": v["url"],
        })

    story["main"] = main_list
    story["events"] = events_list
    story_path.write_text(json.dumps(story, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"Enriched {len(chapters)} chapters (unmatched={unmatched}), "
        f"bbs_versions={len(versions)}, story.main={len(main_list)}, story.events={len(events_list)}"
    )


if __name__ == "__main__":
    main()
