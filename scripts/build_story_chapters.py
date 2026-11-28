import json
from pathlib import Path

BASE_DIR = Path(r"D:\GitHub\AetherGazerArchive")
GAME_DIR = BASE_DIR / "game-dump" / "json"
DATA_DIR = BASE_DIR / "data"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def clean_text(text: str) -> str:
    if not text:
        return ""
    return text.replace("#{nickname}#", "管理员").strip()


def main():
    ch = load_json(GAME_DIR / "ChapterCfg.json")
    bc = load_json(GAME_DIR / "BattleChapterStageCfg.json")
    sc = load_json(GAME_DIR / "StoryCfg.json")
    sw = load_json(GAME_DIR / "StoryWordCfg.json")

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
    total_dialogues = 0

    for c in main_ch:
        cid = c["id"]
        stages = []
        for sid in c["section_id_list"]:
            st = bc.get(str(sid))
            if not isinstance(st, dict):
                continue
            nodes = []
            for snode in sc_by_stage.get(sid, []):
                desc = clean_text(snode.get("desc") or "")
                name = clean_text(snode.get("name") or "")
                if name or desc:
                    nodes.append({"id": snode.get("id", 0), "name": name, "desc": desc})
                    total_stories += 1
            stages.append({
                "id": sid,
                "stageNum": st.get("stage_num") or "",
                "name": clean_text(st.get("name") or ""),
                "nodes": nodes,
            })
            total_stages += 1

        dialogues = []
        for _, w in sw_by_prefix.get(str(cid), []):
            content = clean_text(w.get("content") or "")
            if content:
                dialogues.append({
                    "speaker": clean_text(w.get("speaker") or ""),
                    "content": content,
                })
                total_dialogues += 1

        chapters.append({
            "id": cid,
            "chapterNum": str(c.get("english") or ""),
            "title": clean_text(c.get("subhead") or ""),
            "stages": stages,
            "dialogues": dialogues,
        })

    out = DATA_DIR / "story_chapters.json"
    out.write_text(json.dumps(chapters, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Chapters: {len(chapters)}, Stages: {total_stages}, StoryNodes: {total_stories}, Dialogues: {total_dialogues}")


if __name__ == "__main__":
    main()
