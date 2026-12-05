#!/usr/bin/env python3
"""
Extract missing official archive datasets from the PC client (v5.3.6):
  1. Enemies / Monsters (CollectMonsterCfg + MonsterCfg + CharactorParamCfg) -> data/enemies.json + game-dump/enemies-webp/
  2. Full Weapon Servants / Keyfroms (WeaponServantCfg + WeaponEffectCfg + ItemCfg) -> data/servants.json + game-dump/servants-webp/
  3. Combo Skills (ComboSkillCfg + HeroSkillCfg + DescriptionCfg) -> data/combos.json + game-dump/combos-webp/
  4. Official Chat Emojis (ChatStickerCfg + ChatStickerCategoryCfg) -> data/emojis.json + game-dump/emojis-webp/
  5. Special Birthday / Event Letters (MailSpecialLetterCfg) -> data/letters.json
"""
from __future__ import annotations

import concurrent.futures
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import UnityPy
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_decorations import (
    PC_WIN_ROOT,
    RACE_ID_MAP,
    REPO_ROOT,
    TOLUA_DLL,
    ToLuaReader,
    clean_rich_text,
    load_asset_index,
    load_scripts64_lua,
)

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"

MONSTER_RACE_MAP = {
    1: "奥山",
    2: "尼罗",
    3: "真樱",
    4: "圣树",
    5: "众星",
    6: "视骸",
    7: "视骸",
    8: "机械造物",
    9: "天垣",
    10: "人造生命",
    11: "人造机械",
    12: "异界/特殊",
}

MONSTER_TYPE_MAP = {
    1: "普通级",
    2: "精英级",
    3: "首领级",
    4: "天灾级",
}


def extract_tex_task(args: tuple[str, Path, int]) -> bool:
    bhash, out_path, max_dim = args
    if out_path.is_file() and out_path.stat().st_size > 100:
        return True
    ys = PC_WIN_ROOT / bhash[0] / bhash[1] / f"{bhash}.ys"
    if not ys.is_file():
        return False
    raw = ys.read_bytes()
    idx = raw.find(b"UnityFS")
    if idx < 0:
        return False
    try:
        env = UnityPy.load(raw[idx:])
        for obj in env.objects:
            if obj.type.name == "Texture2D":
                tex = obj.read()
                rgba = tex.image.convert("RGBA")
                if max_dim > 0 and max(rgba.size) > max_dim:
                    rgba.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
                out_path.parent.mkdir(parents=True, exist_ok=True)
                rgba.save(out_path, format="WEBP", quality=88, method=6)
                return True
    except Exception:
        pass
    return False


def format_desc_params(desc_entry: dict[str, Any] | None) -> str:
    if not desc_entry:
        return ""
    raw = str(desc_entry.get("description") or "")
    params = desc_entry.get("param")
    if isinstance(params, dict):
        def repl(m: re.Match[str]) -> str:
            idx = int(m.group(1))
            p = params.get(idx)
            if isinstance(p, dict):
                base = p.get(1, "")
                step = p.get(2, 0)
                unit = str(p.get(4) or "")
                try:
                    bnum = float(base)
                    snum = float(step or 0)
                    val = f"{bnum:g}"
                    if snum:
                        top = bnum + snum * 14
                        val = f"{bnum:g}~{top:g}"
                    return f"{val}{unit}"
                except Exception:
                    return f"{base}{unit}"
            return m.group(0)
        raw = re.sub(r"\{(\d+)\}", repl, raw)
    return clean_rich_text(raw)


def format_weapon_effect(eff_entry: dict[str, Any] | None) -> str:
    if not eff_entry:
        return ""
    raw = ""
    ssd = eff_entry.get("simple_strength_description")
    if isinstance(ssd, dict):
        raw = str(ssd.get(2) or "")
    if not raw:
        sd = eff_entry.get("simple_description")
        if isinstance(sd, dict):
            raw = str(sd.get(2) or "")
    if not raw:
        raw = str(eff_entry.get("description") or eff_entry.get("strengthen_description") or "")
    lp = eff_entry.get("level_param")
    if isinstance(lp, dict):
        def repl(m: re.Match[str]) -> str:
            idx = int(m.group(1))
            p = lp.get(idx)
            if isinstance(p, dict):
                v1 = p.get(1, "")
                v5 = p.get(5, p.get(1, ""))
                unit = str(p.get(4) or "")
                if v1 != "" and v5 != "" and v1 != v5:
                    return f"{v1}{unit}→{v5}{unit}"
                return f"{v1}{unit}"
            return m.group(0)
        raw = re.sub(r"\{(\d+)\}", repl, raw)
    return clean_rich_text(raw)


def main() -> None:
    assets = load_asset_index()
    wanted = {
        "CollectMonsterCfg.lua",
        "MonsterCfg.lua",
        "CharactorParamCfg.lua",
        "WeaponServantCfg.lua",
        "WeaponEffectCfg.lua",
        "ComboSkillCfg.lua",
        "HeroSkillCfg.lua",
        "DescriptionCfg.lua",
        "ChatStickerCfg.lua",
        "ChatStickerCategoryCfg.lua",
        "MailSpecialLetterCfg.lua",
        "ItemCfg2.lua",
    }
    luas = load_scripts64_lua(assets, wanted)
    reader = ToLuaReader(TOLUA_DLL)
    cfgs = {name: reader.eval_table(name, luas[name]) for name in wanted}

    item_cfg = json.loads((REPO_ROOT / "game-dump" / "json" / "ItemCfg.json").read_text(encoding="utf-8"))
    item_cfg2 = cfgs["ItemCfg2.lua"]
    hero_cfg = json.loads((REPO_ROOT / "game-dump" / "json" / "HeroCfg.json").read_text(encoding="utf-8"))
    modifiers = json.loads((REPO_ROOT / "data" / "modifiers.json").read_text(encoding="utf-8"))

    mod_by_name = {m["name"]: m for m in modifiers}
    mod_by_short = {m.get("shortName", ""): m for m in modifiers if m.get("shortName")}
    mod_by_keyfrom = {m.get("keyfromName", ""): m for m in modifiers if m.get("keyfromName")}
    hero_by_id: dict[int, dict[str, Any]] = {}
    for hk, hv in hero_cfg.items():
        if hk.isdigit() and isinstance(hv, dict):
            hid = int(hv["id"])
            hname = f"{hv.get('name', '').strip()}·{hv.get('suffix', '').strip()}".strip("·")
            mod = mod_by_name.get(hname) or mod_by_short.get(hv.get("name", "").strip())
            hero_by_id[hid] = {
                "id": hid,
                "name": hname or hv.get("name", "").strip(),
                "slug": mod["slug"] if mod else "",
                "portrait": mod.get("portrait", "") if mod else "",
            }

    tex_tasks: list[tuple[str, Path, int]] = []
    data_dir = REPO_ROOT / "data"

    # 1. Enemies
    enemy_dir = REPO_ROOT / "game-dump" / "enemies-webp"
    enemies_out = []
    cmonster = cfgs["CollectMonsterCfg.lua"]
    monsters = cfgs["MonsterCfg.lua"]
    cparam = cfgs["CharactorParamCfg.lua"]
    for mid in sorted(k for k in cmonster if isinstance(k, int)):
        cm = cmonster[mid]
        if int(cm.get("hide") or 0) != 0:
            continue
        mv = monsters.get(mid)
        if not isinstance(mv, dict):
            continue
        cp = cparam.get(mid) or {}
        name = str(cp.get("Name") or f"敌对单元 #{mid}").strip()
        race_id = int(mv.get("race") or 0)
        mtype = int(mv.get("type") or 1)
        infos = [clean_rich_text(mv.get(f"information{i}")) for i in (1, 2, 3)]
        infos = [x for x in infos if x]
        skills = []
        for i in range(1, 7):
            sn = clean_rich_text(mv.get(f"skill{i}"))
            sd = clean_rich_text(mv.get(f"skill_desc{i}"))
            if sn or sd:
                skills.append({"name": sn, "desc": sd})

        bh = (
            assets.get(f"textureconfig/illustratedhandbook/boss/{mid}.ys")
            or assets.get(f"textureconfig/mardukui/boss/solo582x648/{mid}.ys")
            or assets.get(f"textureconfig/mardukui/boss/solomainpic/{mid}.ys")
            or ""
        )
        img_rel = ""
        if bh:
            tex_tasks.append((bh, enemy_dir / f"{mid}.webp", 420))
            img_rel = f"images/enemies/{mid}.webp"

        enemies_out.append({
            "id": mid,
            "name": name,
            "raceId": race_id,
            "raceName": MONSTER_RACE_MAP.get(race_id, "未知"),
            "typeId": mtype,
            "typeName": MONSTER_TYPE_MAP.get(mtype, "普通级"),
            "desc": clean_rich_text(mv.get("desc")),
            "information": infos,
            "skills": skills,
            "image": img_rel,
        })

    # 2. Full Weapon Servants / Keyfroms
    servant_dir = REPO_ROOT / "game-dump" / "servants-webp"
    servants_out = []
    wscfg = cfgs["WeaponServantCfg.lua"]
    wecfg = cfgs["WeaponEffectCfg.lua"]
    for wid in sorted(k for k in wscfg if isinstance(k, int)):
        wv = wscfg[wid]
        ic = item_cfg.get(str(wid)) or item_cfg2.get(wid) or {}
        name = str(ic.get("name") or "").strip()
        if not name or "测试" in name:
            continue
        rare = int(wv.get("starlevel") or ic.get("display_rare") or ic.get("rare") or 3)
        race_id = int(wv.get("race") or 0)
        faction = RACE_ID_MAP.get(race_id, "通用")
        eff_desc = ""
        eff_val = wv.get("effect")
        if isinstance(eff_val, dict):
            eff_id = eff_val.get(1)
            if eff_id and eff_id in wecfg:
                eff_desc = format_weapon_effect(wecfg[eff_id])
        if not eff_desc:
            eff_desc = clean_rich_text(wv.get("effect_desc"))

        mod = mod_by_keyfrom.get(name)
        bh = (
            assets.get(f"textureconfig/weaponservant/portrait/{wid}.ys")
            or assets.get(f"textureconfig/weaponservant/illuservant/{wid}.ys")
            or assets.get(f"textureconfig/weaponservant/icon/{wid}.ys")
            or ""
        )
        img_rel = ""
        if bh:
            tex_tasks.append((bh, servant_dir / f"{wid}.webp", 420))
            img_rel = f"images/servants/{wid}.webp"

        servants_out.append({
            "id": wid,
            "name": name,
            "rare": rare,
            "faction": faction,
            "desc": clean_rich_text(ic.get("desc") or wv.get("desc")),
            "effectDesc": eff_desc,
            "story": clean_rich_text(wv.get("story")),
            "modifierSlug": mod["slug"] if mod else "",
            "modifierName": mod["name"] if mod else "",
            "image": img_rel,
        })
    servants_out.sort(key=lambda x: (-x["rare"], x["faction"], x["id"]))

    # 3. Combo Skills
    combo_dir = REPO_ROOT / "game-dump" / "combos-webp"
    combos_out = []
    cscfg = cfgs["ComboSkillCfg.lua"]
    hscfg = cfgs["HeroSkillCfg.lua"]
    dcfg = cfgs["DescriptionCfg.lua"]
    for cid in sorted(k for k in cscfg if isinstance(k, int)):
        cv = cscfg[cid]
        sid = int(cv.get("skill_id") or 0)
        if not sid:
            continue
        sv = hscfg.get(sid) or {}
        sname = str(sv.get("name") or f"连携奥义 #{sid}").strip()
        desc_id = None
        if isinstance(sv.get("desc"), dict):
            desc_id = sv["desc"].get(1)
        sdesc = format_desc_params(dcfg.get(desc_id)) if desc_id else ""

        heroes = []
        rids = cv.get("cooperate_role_ids")
        if isinstance(rids, dict):
            for idx in sorted(rids):
                hid = int(rids[idx])
                hinfo = hero_by_id.get(hid) or {"id": hid, "name": f"修正者 #{hid}", "slug": "", "portrait": ""}
                heroes.append(hinfo)

        bh = assets.get(f"textureconfig/comboskill/{sid}.ys") or ""
        icon_rel = ""
        if bh:
            tex_tasks.append((bh, combo_dir / f"{sid}.webp", 256))
            icon_rel = f"images/combos/{sid}.webp"

        combos_out.append({
            "id": cid,
            "skillId": sid,
            "name": sname,
            "desc": sdesc,
            "heroes": heroes,
            "icon": icon_rel,
        })

    # 4. Chat Emojis
    emoji_dir = REPO_ROOT / "game-dump" / "emojis-webp"
    emojis_out = []
    stcfg = cfgs["ChatStickerCfg.lua"]
    cat_first_prefix: dict[int, str] = {}
    for eid in sorted(k for k in stcfg if isinstance(k, int)):
        if eid == 0:
            continue
        ev = stcfg[eid]
        cat_id = int(ev.get("category") or 0)
        ename = str(ev.get("name") or "").strip()
        if cat_id not in cat_first_prefix and "_" in ename:
            cat_first_prefix[cat_id] = ename.split("_", 1)[0]

    for eid in sorted(k for k in stcfg if isinstance(k, int)):
        if eid == 0:
            continue
        ev = stcfg[eid]
        ename = str(ev.get("name") or "").strip()
        if not ename or "测试" in ename:
            continue
        icon_id = str(ev.get("icon") or "").strip()
        if not icon_id:
            continue
        bh = (
            assets.get(f"textureconfig/chat/chatsticker/{icon_id.lower()}@zh_cn.ys")
            or assets.get(f"textureconfig/chat/chatsticker/{icon_id.lower()}.ys")
            or ""
        )
        if not bh:
            continue
        cat_id = int(ev.get("category") or 0)
        cat_name = cat_first_prefix.get(cat_id, f"系列 #{cat_id}")
        tex_tasks.append((bh, emoji_dir / f"{icon_id}.webp", 240))
        emojis_out.append({
            "id": eid,
            "name": ename,
            "categoryId": cat_id,
            "categoryName": cat_name,
            "desc": clean_rich_text(ev.get("desc_source") or ev.get("desc_source_1")),
            "image": f"images/emojis/{icon_id}.webp",
        })

    # 5. Special Letters
    letters_out = []
    mlcfg = cfgs["MailSpecialLetterCfg.lua"]
    for lid in sorted(k for k in mlcfg if isinstance(k, int)):
        lv = mlcfg[lid]
        title = str(lv.get("letter_title") or "").strip()
        content = clean_rich_text(lv.get("letter_desc"))
        if not title or not content:
            continue
        sender = str(lv.get("letter_sender") or "未知寄件人").strip()
        raw_date = str(lv.get("letter_send_time_1") or "").strip()
        send_date = "-".join(p.strip().zfill(2) if idx > 0 else p.strip() for idx, p in enumerate(raw_date.split(","))) if raw_date else ""
        hid = int(lv.get("letter_belongs") or 0)
        hinfo = hero_by_id.get(hid) or {}
        letters_out.append({
            "id": lid,
            "title": title,
            "sender": sender,
            "sendDate": send_date,
            "heroId": hid,
            "modifierSlug": hinfo.get("slug", ""),
            "avatar": hinfo.get("portrait", ""),
            "content": content,
        })
    letters_out.sort(key=lambda x: (x["sendDate"], x["id"]), reverse=True)

    # Extract all textures in parallel
    # Deduplicate by out_path
    unique_tasks = {t[1]: t for t in tex_tasks}
    print(f"Extracting {len(unique_tasks)} unique WebP assets...")
    workers = min(8, max(2, os.cpu_count() or 4))
    ok = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(extract_tex_task, unique_tasks.values()):
            if res:
                ok += 1
    print(f"Extracted {ok}/{len(unique_tasks)} WebPs")

    # Filter out any missing image references
    for lst, key in ((enemies_out, "image"), (servants_out, "image"), (combos_out, "icon"), (emojis_out, "image")):
        for row in lst:
            p = row.get(key, "")
            if p:
                folder = p.split("/")[1]
                fname = p.rsplit("/", 1)[-1]
                if not (REPO_ROOT / "game-dump" / f"{folder}-webp" / fname).is_file():
                    row[key] = ""

    emojis_out = [e for e in emojis_out if e["image"]]

    (data_dir / "enemies.json").write_text(json.dumps(enemies_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (data_dir / "servants.json").write_text(json.dumps(servants_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (data_dir / "combos.json").write_text(json.dumps(combos_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (data_dir / "emojis.json").write_text(json.dumps(emojis_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (data_dir / "letters.json").write_text(json.dumps(letters_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(
        f"Summary -> enemies={len(enemies_out)}, servants={len(servants_out)}, "
        f"combos={len(combos_out)}, emojis={len(emojis_out)}, letters={len(letters_out)}"
    )


if __name__ == "__main__":
    main()
