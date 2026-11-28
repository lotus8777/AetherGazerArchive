#!/usr/bin/env python3
"""Fetch official posts (announcements, events, news) from the official Aether Gazer BBS."""

from __future__ import annotations

import json
import re
import time
import urllib.request
from pathlib import Path

BASE_DIR = Path(r"D:\GitHub\AetherGazerArchive")
OUT_PATH = BASE_DIR / "game-dump" / "bbs_official.json"

API_LIST = "https://bbs-api.ys4fun.com/bbs-api/post/list"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://bbs.ys4fun.com/",
}


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def strip_html(html: str) -> str:
    if not html:
        return ""
    txt = re.sub(r"<br\s*/?>", "\n", html, flags=re.IGNORECASE)
    txt = re.sub(r"</p\s*>", "\n", txt, flags=re.IGNORECASE)
    txt = re.sub(r"<[^>]+>", "", txt)
    txt = (
        txt.replace("&nbsp;", " ")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&amp;", "&")
        .replace("&quot;", '"')
    )
    txt = re.sub(r"\n{3,}", "\n\n", txt)
    return txt.strip()


def fetch_category(cat_id: int, max_pages: int = 80) -> list[dict]:
    posts: list[dict] = []
    last_id = 0
    is_first = "true"
    for page in range(max_pages):
        ts = int(time.time() * 1000)
        url = (
            f"{API_LIST}?gameId=1&isFirstPage={is_first}&lastId={last_id}&size=50"
            f"&postType=0&officialFlag=true&sort=1&categoryIds={cat_id}&listType=3&_t={ts}"
        )
        res = fetch_json(url)
        if str(res.get("code")) != "0":
            print(f"WARN cat={cat_id} page={page} code={res.get('code')} msg={res.get('message')}")
            break
        d = res.get("data") or {}
        items = d.get("list") or []
        if not items:
            break
        posts.extend(items)
        last_id = d.get("lastId") or 0
        is_first = "false"
        if d.get("isLastPage") or not last_id:
            break
        time.sleep(0.12)
    return posts


def main() -> None:
    by_id: dict[int, dict] = {}
    for cat_id in (18, 17, 19):
        raw = fetch_category(cat_id)
        print(f"Fetched category {cat_id}: {len(raw)} raw posts")
        for it in raw:
            pid = int(it["id"])
            if pid in by_id:
                continue
            by_id[pid] = {
                "id": pid,
                "categoryId": it.get("categoryId"),
                "categoryName": it.get("categoryName") or "",
                "title": (it.get("title") or "").strip(),
                "issueDate": it.get("issueDate") or "",
                "createDate": it.get("createDate") or "",
                "contentAbstract": (it.get("contentAbstract") or "").strip(),
                "contentText": strip_html(it.get("content") or ""),
                "url": f"https://bbs.ys4fun.com/posts/{pid}",
            }

    records = sorted(by_id.values(), key=lambda x: (x["issueDate"] or x["createDate"], x["id"]), reverse=True)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")

    from datetime import datetime, timedelta, timezone
    tz8 = timezone(timedelta(hours=8))
    def fmt_dt(ms): return datetime.fromtimestamp(int(ms) / 1000, tz8).strftime("%Y-%m-%d") if ms else ""

    dates = [r["issueDate"] or r["createDate"] for r in records if (r["issueDate"] or r["createDate"])]
    print(f"Total unique official posts: {len(records)} | Date range: {fmt_dt(min(dates))} .. {fmt_dt(max(dates))}")

    ver_pat = re.compile(r"V?\d+\.\d+|版本更新|停机维护更新|维护更新公告|公测|陪伴服|主线", re.IGNORECASE)
    ver_posts = [r for r in records if ver_pat.search(r["title"])]
    print(f"Version/Main-story announcements matched: {len(ver_posts)}")
    for r in ver_posts[:45]:
        dt = fmt_dt(r["issueDate"] or r["createDate"])
        print(f"  {dt} [{r['categoryName']}] {r['id']} | {r['title']}")


if __name__ == "__main__":
    main()
