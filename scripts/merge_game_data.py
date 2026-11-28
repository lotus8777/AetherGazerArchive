import json
from pathlib import Path

BASE_DIR = Path(r"D:\GitHub\AetherGazerArchive")
DATA_DIR = BASE_DIR / "data"
GAME_DIR = BASE_DIR / "game-dump" / "json"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def clean_text(text: str) -> str:
    if not text:
        return ""
    return text.replace("#{nickname}#", "管理员").strip()


def main():
    modifiers = load_json(DATA_DIR / "modifiers.json")
    functors = load_json(DATA_DIR / "functors.json")

    hero_cfg = load_json(GAME_DIR / "HeroCfg.json")
    hero_record = load_json(GAME_DIR / "HeroRecordCfg.json")
    hero_anedote = load_json(GAME_DIR / "HeroAnedoteCfg.json")
    voice_desc = load_json(GAME_DIR / "HeroVoiceDescCfg.json")
    servant_cfg = load_json(GAME_DIR / "WeaponServantCfg.json")
    stage_arch = load_json(GAME_DIR / "StageArchiveCfg.json")

    # Build lookup maps
    record_by_hero_id = {}
    for rec in hero_record.values():
        if not isinstance(rec, dict):
            continue
        for hid in rec.get("hero_id", []) or []:
            record_by_hero_id[str(hid)] = rec

    hero_by_fullname = {}
    for hid, h in hero_cfg.items():
        if not isinstance(h, dict):
            continue
        name = (h.get("name") or "").strip()
        suffix = (h.get("suffix") or "").strip()
        if name and suffix:
            hero_by_fullname[f"{name}·{suffix}"] = h
            hero_by_fullname[f"{suffix}·{name}"] = h

    servant_by_hero_id = {}
    for sv in servant_cfg.values():
        if not isinstance(sv, dict):
            continue
        for eff in sv.get("effect") or []:
            if isinstance(eff, int) and eff >= 100000:
                servant_by_hero_id[str(eff // 100)] = sv

    voices_by_hero = {}
    for vd in voice_desc.values():
        if not isinstance(vd, dict):
            continue
        if vd.get("hide_word") == 1:
            continue
        content = clean_text(vd.get("content") or "")
        if not content:
            continue
        for key in ("form_id", "chara_id"):
            val = vd.get(key)
            if val:
                k = str(val)
                voices_by_hero.setdefault(k, [])
                if content not in voices_by_hero[k]:
                    voices_by_hero[k].append(content)

    matched_hero = 0
    matched_hc = 0
    matched_anec = 0
    matched_voice = 0
    matched_kf = 0
    mod_by_slug = {}

    for m in modifiers:
        hero_id = ""
        for entry in m.get("archive", []):
            if entry.get("label") == "ID":
                hero_id = str(entry.get("value", "")).strip()
                break

        h = hero_cfg.get(hero_id) if hero_id else None
        if not isinstance(h, dict):
            h = hero_by_fullname.get(m["name"])
            if isinstance(h, dict):
                hero_id = str(h.get("id", ""))

        if isinstance(h, dict):
            matched_hero += 1
            m["officialDesc"] = clean_text(h.get("hero_desc") or "")
            m["weaponDesc"] = clean_text(h.get("weapon_desc") or "")
        else:
            m.setdefault("officialDesc", "")
            m.setdefault("weaponDesc", "")

        # Heart chains from HeroRecordCfg
        rec = record_by_hero_id.get(hero_id) if hero_id else None
        heart_chains = []
        if isinstance(rec, dict):
            titles = rec.get("plot_title") or []
            for idx in range(1, 6):
                txt = clean_text(rec.get(f"heart_chain{idx}") or "")
                if txt:
                    title = titles[idx - 1] if idx - 1 < len(titles) else f"心链档案 {idx}"
                    heart_chains.append({"title": title, "content": txt})
        if heart_chains:
            matched_hc += 1
        m["heartChains"] = heart_chains

        # Anecdote from HeroAnedoteCfg
        anec = hero_anedote.get(hero_id) if hero_id else None
        if isinstance(anec, dict) and anec.get("anecdote"):
            matched_anec += 1
            m["anecdoteTitle"] = clean_text(anec.get("name") or "角色逸闻")
            m["anecdoteContent"] = clean_text(anec.get("anecdote") or "")
        else:
            m["anecdoteTitle"] = ""
            m["anecdoteContent"] = ""

        # Voice lines
        v_list = voices_by_hero.get(hero_id, [])
        if v_list:
            matched_voice += 1
        m["voiceLines"] = v_list[:40]

        # Keyfrom desc & story from WeaponServantCfg
        sv = servant_by_hero_id.get(hero_id) if hero_id else None
        if isinstance(sv, dict):
            m["keyfromDesc"] = clean_text(sv.get("desc") or "")
            m["keyfromStory"] = clean_text(sv.get("story") or "")
            if m["keyfromStory"]:
                matched_kf += 1
        else:
            m["keyfromDesc"] = ""
            m["keyfromStory"] = ""
        mod_by_slug[m["slug"]] = m

    # Enrich functors.json with weaponDesc, keyfromDesc and keyfromStory
    for f in functors:
        mod = mod_by_slug.get(f.get("modifierSlug") or "")
        if mod is not None:
            f["weaponDesc"] = mod.get("weaponDesc", "")
            f["keyfromDesc"] = mod.get("keyfromDesc", "")
            f["keyfromStory"] = mod.get("keyfromStory", "")
        else:
            f.setdefault("weaponDesc", "")
            f.setdefault("keyfromDesc", "")
            f.setdefault("keyfromStory", "")

    # Build lore_archives.json from StageArchiveCfg
    lore_archives = []
    for item in stage_arch.values():
        if not isinstance(item, dict):
            continue
        desc = clean_text(item.get("desc") or "")
        if not desc:
            continue
        lore_archives.append({
            "id": item.get("id", 0),
            "name": clean_text(item.get("name") or f"文献 #{item.get('id', '')}"),
            "content": desc,
        })
    lore_archives.sort(key=lambda x: x["id"])

    save_json(DATA_DIR / "modifiers.json", modifiers)
    save_json(DATA_DIR / "functors.json", functors)
    save_json(DATA_DIR / "lore_archives.json", lore_archives)

    print(f"Modifiers total: {len(modifiers)}")
    print(f"  matched HeroCfg: {matched_hero}")
    print(f"  matched HeartChains: {matched_hc}")
    print(f"  matched Anecdote: {matched_anec}")
    print(f"  matched VoiceLines: {matched_voice}")
    print(f"  matched KeyfromStory: {matched_kf}")
    print(f"LoreArchives total: {len(lore_archives)}")


if __name__ == "__main__":
    main()
