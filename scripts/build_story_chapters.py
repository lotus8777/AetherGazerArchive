import json
import re
from pathlib import Path

BASE_DIR = Path(r"D:\GitHub\AetherGazerArchive")
GAME_DIR = BASE_DIR / "game-dump" / "json"
STORYCONFIG_DIR = BASE_DIR / "game-dump" / "alt3ri-data" / "x64" / "game" / "storyconfig"
SUBTITLE_DIR = BASE_DIR / "game-dump" / "alt3ri-data" / "x64" / "game" / "subtitle"
DATA_DIR = BASE_DIR / "data"

TAG_RE = re.compile(r"</?(?:color(?:=[^>]*)?|i|b|size(?:=[^>]*)?)>", re.IGNORECASE)
TALK_RE = re.compile(r"curTalkId_\s*=\s*(\d+)")
BGM_RE = re.compile(r'AudioAction\(\s*"play"\s*,\s*"music"\s*,\s*"([^"]+)"')
SUB_ENTRY_RE = re.compile(
    r"\{\s*start\s*=\s*([0-9.]+)\s*,\s*content\s*=\s*\"((?:\\.|[^\"\\])*)\"\s*,\s*endTime\s*=\s*([0-9.]+)\s*\}",
    re.DOTALL,
)


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def clean_text(text: str) -> str:
    if not text:
        return ""
    text = text.replace("#{nickname}#", "管理员").replace("\\n", "\n")
    text = TAG_RE.sub("", text)
    return text.strip()


def parse_story_lua(lua_path: Path, valid_bgm_keys: set[str]) -> tuple[list[int], str]:
    txt = lua_path.read_text(encoding="utf-8", errors="replace")
    talk_ids: list[int] = []
    prev = None
    for m in TALK_RE.finditer(txt):
        tid = int(m.group(1))
        if tid != prev:
            talk_ids.append(tid)
            prev = tid

    bgm_cues = [m.group(1) for m in BGM_RE.finditer(txt)]
    bgm_key = next((k for k in bgm_cues if k in valid_bgm_keys), "")
    if not bgm_key:
        bgm_key = next((k for k in bgm_cues if k.startswith("bgm_")), bgm_cues[0] if bgm_cues else "")
    return talk_ids, bgm_key


def build_subtitles(sc: dict) -> list[dict]:
    if not SUBTITLE_DIR.is_dir():
        return []
    subtitles = []
    for path in sorted(SUBTITLE_DIR.glob("subtitle*.lua")):
        txt = path.read_text(encoding="utf-8", errors="replace")
        m_zh = re.search(r"\bzh_cn\s*=\s*\{(.*?)\n\t\}", txt, re.DOTALL)
        if not m_zh:
            m_zh = re.search(r"\bzh_cn\s*=\s*\{(.*)", txt, re.DOTALL)
        if not m_zh:
            continue
        block = m_zh.group(1)
        lines = []
        for em in SUB_ENTRY_RE.finditer(block):
            content = clean_text(em.group(2).replace('\\"', '"'))
            if content:
                lines.append({
                    "startSec": float(em.group(1)),
                    "endSec": float(em.group(3)),
                    "content": content,
                })
        if not lines:
            continue
        sub_id = re.sub(r"\D+", "", path.stem) or path.stem
        info = sc.get(sub_id) if isinstance(sc.get(sub_id), dict) else None
        title = clean_text((info or {}).get("name") or "") or f"过场动画 {sub_id}"
        subtitles.append({
            "id": sub_id,
            "title": title,
            "lines": lines,
        })
    return subtitles


def main():
    ch = load_json(GAME_DIR / "ChapterCfg.json")
    bc = load_json(GAME_DIR / "BattleChapterStageCfg.json")
    sc = load_json(GAME_DIR / "StoryCfg.json")
    sw = load_json(GAME_DIR / "StoryWordCfg.json")
    bgm_list = load_json(DATA_DIR / "bgm.json")
    valid_bgm_keys = {b["key"] for b in bgm_list if isinstance(b, dict) and b.get("key")}

    sc_by_stage = {}
    for v in sc.values():
        if isinstance(v, dict) and isinstance(v.get("trigger"), list) and len(v["trigger"]) >= 2:
            sc_by_stage.setdefault(v["trigger"][1], []).append(v)

    for stage_id in sc_by_stage:
        sc_by_stage[stage_id].sort(key=lambda x: x.get("id", 0))

    sw_by_prefix = {}
    for k, v in sw.items():
        if isinstance(v, dict) and v.get("content"):
            sw_by_prefix.setdefault(k[:5], []).append((int(k), v))
    for p in sw_by_prefix:
        sw_by_prefix[p].sort(key=lambda x: x[0])

    main_ch = [
        v for v in ch.values()
        if isinstance(v, dict)
        and v.get("type") == 1
        and v.get("difficulty") == 1
        and v.get("section_id_list")
        and not (10300 <= int(v.get("id", 0)) <= 10399)
    ]

    def sort_key(c):
        eng = str(c.get("english") or "999")
        parts = [int(p) if p.isdigit() else 999 for p in eng.split("-")]
        return (parts[0], parts[1] if len(parts) > 1 else 0, c["id"])

    main_ch.sort(key=sort_key)

    chapters = []
    total_stages = 0
    total_stories = 0
    total_node_dialogues = 0
    total_chapter_dialogues = 0
    matched_story_luas = 0

    for c in main_ch:
        cid = c["id"]
        stages = []
        ch_node_dlg_count = 0
        for sid in c["section_id_list"]:
            st = bc.get(str(sid))
            if not isinstance(st, dict):
                continue
            nodes = []
            for snode in sc_by_stage.get(sid, []):
                nid = int(snode.get("id", 0))
                desc = clean_text(snode.get("desc") or "")
                name = clean_text(snode.get("name") or "")
                node_dialogues = []
                bgm_key = ""
                lua_path = STORYCONFIG_DIR / f"Story{nid}.lua"
                if lua_path.is_file():
                    talk_ids, bgm_key = parse_story_lua(lua_path, valid_bgm_keys)
                    for tid in talk_ids:
                        w = sw.get(str(tid))
                        if not isinstance(w, dict):
                            continue
                        content = clean_text(w.get("content") or "")
                        if content:
                            node_dialogues.append({
                                "speaker": clean_text(w.get("speaker") or ""),
                                "content": content,
                            })
                    if node_dialogues:
                        matched_story_luas += 1
                        ch_node_dlg_count += len(node_dialogues)
                        total_node_dialogues += len(node_dialogues)

                if name or desc or node_dialogues:
                    nodes.append({
                        "id": nid,
                        "name": name,
                        "desc": desc,
                        "bgmKey": bgm_key,
                        "dialogues": node_dialogues,
                    })
                    total_stories += 1
            stages.append({
                "id": sid,
                "stageNum": st.get("stage_num") or "",
                "name": clean_text(st.get("name") or ""),
                "nodes": nodes,
            })
            total_stages += 1

        dialogues = []
        if ch_node_dlg_count == 0:
            for _, w in sw_by_prefix.get(str(cid), []):
                content = clean_text(w.get("content") or "")
                if content:
                    dialogues.append({
                        "speaker": clean_text(w.get("speaker") or ""),
                        "content": content,
                    })
                    total_chapter_dialogues += 1

        chapters.append({
            "id": cid,
            "chapterNum": str(c.get("english") or ""),
            "title": clean_text(c.get("subhead") or ""),
            "stages": stages,
            "dialogues": dialogues,
        })

    out = DATA_DIR / "story_chapters.json"
    out.write_text(json.dumps(chapters, ensure_ascii=False, indent=2), encoding="utf-8")

    subtitles = build_subtitles(sc)
    sub_out = DATA_DIR / "story_subtitles.json"
    sub_out.write_text(json.dumps(subtitles, ensure_ascii=False, indent=2), encoding="utf-8")
    total_sub_lines = sum(len(s["lines"]) for s in subtitles)

    print(
        f"Chapters: {len(chapters)}, Stages: {total_stages}, StoryNodes: {total_stories}, "
        f"MatchedStoryLuas: {matched_story_luas}, NodeDialogues: {total_node_dialogues}, "
        f"ChapterFallbackDialogues: {total_chapter_dialogues}, Subtitles: {len(subtitles)} ({total_sub_lines} lines)"
    )


if __name__ == "__main__":
    main()
