import html
import json
import re
from html.parser import HTMLParser
from pathlib import Path

BASE_DIR = Path(r"D:\GitHub\AetherGazerArchive")
LEGACY_DIR = BASE_DIR / "legacy-html"
OUT_DIR = BASE_DIR / "data"


class Node:
    def __init__(self, tag, attrs=None):
        self.tag = tag
        self.attrs = dict(attrs or [])
        self.children = []
        self.text_parts = []

    def text(self):
        parts = list(self.text_parts)
        for c in self.children:
            parts.append(c.text())
        return "".join(parts)

    def find_all(self, tag=None, cls=None, id_val=None):
        res = []
        for c in self.children:
            ok = True
            if tag and c.tag != tag:
                ok = False
            if cls:
                classes = c.attrs.get("class", "").split()
                if cls not in classes:
                    ok = False
            if id_val and c.attrs.get("id") != id_val:
                ok = False
            if ok:
                res.append(c)
            res.extend(c.find_all(tag, cls, id_val))
        return res

    def find(self, tag=None, cls=None, id_val=None):
        items = self.find_all(tag, cls, id_val)
        return items[0] if items else None


class TreeBuilder(HTMLParser):
    VOID_TAGS = {"meta", "img", "br", "hr", "input", "link"}

    def __init__(self):
        super().__init__()
        self.root = Node("root")
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in self.VOID_TAGS:
            self.stack.append(node)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if self.stack:
            self.stack[-1].text_parts.append(data)


def parse_html(path: Path) -> Node:
    builder = TreeBuilder()
    builder.feed(path.read_text(encoding="utf-8"))
    return builder.root


def norm_img(src: str | None) -> str:
    if not src:
        return ""
    return src.removeprefix("../").lstrip("/")


def norm_slug(href: str | None) -> str:
    if not href:
        return ""
    return href.removeprefix("modifiers/").removesuffix(".html")


def extract_modifiers():
    index_doc = parse_html(LEGACY_DIR / "index.html")
    index_cards = {}
    for card in index_doc.find_all("div", cls="card"):
        a = card.find("a")
        slug = norm_slug(a.attrs.get("href")) if a else ""
        img = card.find("img")
        badges = [b.text().strip() for b in card.find_all("span", cls="badge")]
        index_cards[slug] = {
            "faction": card.attrs.get("data-faction", ""),
            "searchText": card.attrs.get("data-search", "").strip(),
            "combatType": badges[3] if len(badges) > 3 else "",
            "cardImage": norm_img(img.attrs.get("src")) if img else "",
        }

    modifiers = []
    for html_file in sorted((LEGACY_DIR / "modifiers").glob("*.html")):
        slug = html_file.stem
        doc = parse_html(html_file)
        h1 = doc.find("h1")
        sub = doc.find("div", cls="sub")
        portrait_img = doc.find("img", cls="portrait")
        main = doc.find("main")

        tables = main.find_all("table") if main else []
        info_table = tables[0] if len(tables) > 0 else None
        skill_table = tables[1] if len(tables) > 1 else None
        archive_table = tables[2] if len(tables) > 2 else None

        info = {}
        functor_name = ""
        functor_icon = ""
        keyfrom_name = ""
        keyfrom_icon = ""
        if info_table:
            for tr in info_table.find_all("tr"):
                tds = tr.find_all("td")
                if len(tds) >= 2:
                    k = tds[0].text().strip()
                    v = tds[1].text().strip()
                    info[k] = v
                    img = tds[1].find("img")
                    if k == "权钥":
                        functor_name = v
                        functor_icon = norm_img(img.attrs.get("src")) if img else ""
                    elif k == "专属钥从":
                        keyfrom_name = v
                        keyfrom_icon = norm_img(img.attrs.get("src")) if img else ""

        bio = ""
        hero = doc.find("div", cls="hero")
        if hero:
            for p in hero.find_all("p"):
                t = p.text().strip()
                if t:
                    bio = t
                    break

        skins = []
        gallery = doc.find("div", cls="gallery")
        if gallery:
            for fig in gallery.find_all("figure"):
                img = fig.find("img")
                cap = fig.find("figcaption")
                skins.append({
                    "image": norm_img(img.attrs.get("src")) if img else "",
                    "caption": cap.text().strip() if cap else "",
                })

        skills = []
        if skill_table:
            for tr in skill_table.find_all("tr"):
                if "hd" in tr.attrs.get("class", "").split():
                    continue
                tds = tr.find_all("td")
                if len(tds) >= 6:
                    img = tds[1].find("img")
                    skills.append({
                        "slot": tds[0].text().strip(),
                        "icon": norm_img(img.attrs.get("src")) if img else "",
                        "name": tds[1].text().strip(),
                        "element": tds[2].text().strip(),
                        "cooldown": tds[3].text().strip(),
                        "cost": tds[4].text().strip(),
                        "description": tds[5].text().strip(),
                    })

        archive = []
        if archive_table:
            for tr in archive_table.find_all("tr"):
                tds = tr.find_all("td")
                if len(tds) >= 2:
                    archive.append({
                        "label": tds[0].text().strip(),
                        "value": tds[1].text().strip(),
                    })

        idx_meta = index_cards.get(slug, {})
        modifiers.append({
            "slug": slug,
            "name": h1.text().strip() if h1 else slug,
            "shortName": sub.text().strip() if sub else "",
            "portrait": norm_img(portrait_img.attrs.get("src")) if portrait_img else idx_meta.get("cardImage", ""),
            "rarity": info.get("稀有度", ""),
            "faction": info.get("神系", idx_meta.get("faction", "")),
            "element": info.get("属性", ""),
            "combatType": info.get("类型", idx_meta.get("combatType", "")),
            "mechanism": info.get("机制", ""),
            "obtain": info.get("获取", ""),
            "functorName": functor_name,
            "functorIcon": functor_icon,
            "keyfromName": keyfrom_name,
            "keyfromIcon": keyfrom_icon,
            "bio": bio,
            "skins": skins,
            "skills": skills,
            "archive": archive,
        })

    # Preserve index.html order
    order = {slug: i for i, slug in enumerate(index_cards.keys())}
    modifiers.sort(key=lambda m: order.get(m["slug"], 9999))
    return modifiers


def extract_skins():
    doc = parse_html(LEGACY_DIR / "skins.html")
    items = []
    for sec in doc.find_all("section", cls="panel"):
        sec_id = sec.attrs.get("id", "")
        if sec_id == "all":
            continue
        for card in sec.find_all("div", cls="card"):
            img = card.find("img")
            title_a = card.find("a")
            meta = card.find("div", cls="meta")
            mod_a = meta.find("a") if meta else None
            meta_text = meta.text() if meta else ""
            obtain = ""
            m = re.search(r"获取：(.*)", meta_text)
            if m:
                obtain = m.group(1).strip()
            items.append({
                "name": title_a.text().strip() if title_a else "",
                "faction": sec_id,
                "image": norm_img(img.attrs.get("src")) if img else "",
                "modifierName": mod_a.text().strip() if mod_a else "",
                "modifierSlug": norm_slug(mod_a.attrs.get("href")) if mod_a else "",
                "obtain": obtain,
            })
    return items


def extract_functors():
    doc = parse_html(LEGACY_DIR / "functors.html")
    all_sec = doc.find("section", id_val="all")
    items = []
    if all_sec:
        for tr in all_sec.find_all("tr"):
            if "hd" in tr.attrs.get("class", "").split():
                continue
            tds = tr.find_all("td")
            if len(tds) >= 4:
                f_img = tds[0].find("img")
                mod_a = tds[1].find("a")
                k_img = tds[3].find("img")
                items.append({
                    "functorName": tds[0].text().strip(),
                    "functorIcon": norm_img(f_img.attrs.get("src")) if f_img else "",
                    "modifierName": mod_a.text().strip() if mod_a else tds[1].text().strip(),
                    "modifierSlug": norm_slug(mod_a.attrs.get("href")) if mod_a else "",
                    "faction": tds[2].text().strip(),
                    "keyfromName": tds[3].text().strip(),
                    "keyfromIcon": norm_img(k_img.attrs.get("src")) if k_img else "",
                })
    return items


def extract_sigils():
    doc = parse_html(LEGACY_DIR / "sigils.html")
    cat_map = {}
    for sec in doc.find_all("section", cls="panel"):
        sec_id = sec.attrs.get("id", "")
        if sec_id == "all":
            continue
        for card in sec.find_all("div", cls="sigcard"):
            nm = card.find("div", cls="nm")
            if nm:
                cat_map[nm.text().strip()] = sec_id

    all_sec = doc.find("section", id_val="all")
    items = []
    if all_sec:
        for card in all_sec.find_all("div", cls="sigcard"):
            img = card.find("img")
            nm = card.find("div", cls="nm")
            q = card.find("div", cls="q")
            ef = card.find("div", cls="ef")
            badges = [b.text().strip() for b in card.find_all("span", cls="badge")]
            name = nm.text().strip() if nm else ""
            items.append({
                "name": name,
                "category": cat_map.get(name, "未标注"),
                "icon": norm_img(img.attrs.get("src")) if img else "",
                "quote": q.text().strip() if q else "",
                "badges": badges,
                "effect": ef.text().strip() if ef else "",
            })
    return items


def extract_cg():
    doc = parse_html(LEGACY_DIR / "cg.html")
    categories = []
    for sec in doc.find_all("section", cls="panel"):
        sec_id = sec.attrs.get("id", "")
        h2 = sec.find("h2")
        items = []
        for fig in sec.find_all("figure"):
            img = fig.find("img")
            cap = fig.find("figcaption")
            span = cap.find("span") if cap else None
            items.append({
                "title": span.text().strip() if span else (img.attrs.get("alt", "") if img else ""),
                "image": norm_img(img.attrs.get("src")) if img else "",
            })
        categories.append({
            "id": sec_id,
            "name": h2.text().strip() if h2 else sec_id,
            "items": items,
        })
    return categories


def extract_wallpapers():
    doc = parse_html(LEGACY_DIR / "wallpapers.html")
    categories = []
    for sec in doc.find_all("section", cls="panel"):
        sec_id = sec.attrs.get("id", "")
        h2 = sec.find("h2")
        items = []
        for fig in sec.find_all("figure"):
            img = fig.find("img")
            cap = fig.find("figcaption")
            res_span = cap.find("span", cls="src") if cap else None
            res = res_span.text().strip() if res_span else ""
            full_title = img.attrs.get("alt", "") if img else ""
            short_title = ""
            if cap:
                outer_span = cap.find("span")
                if outer_span:
                    short_title = outer_span.text().replace(res, "").strip()
            items.append({
                "title": short_title or full_title,
                "alt": full_title,
                "resolution": "" if res == "×" else res,
                "image": norm_img(img.attrs.get("src")) if img else "",
            })
        categories.append({
            "id": sec_id,
            "name": h2.text().strip() if h2 else sec_id,
            "items": items,
        })
    return categories


def extract_story():
    doc = parse_html(LEGACY_DIR / "story.html")
    data = {"main": [], "events": [], "chars": []}
    for sec in doc.find_all("section", cls="panel"):
        sec_id = sec.attrs.get("id", "")
        for tr in sec.find_all("tr"):
            if "hd" in tr.attrs.get("class", "").split():
                continue
            tds = tr.find_all("td")
            if sec_id == "main" and len(tds) >= 4:
                data["main"].append({
                    "chapter": tds[0].text().strip(),
                    "title": tds[1].text().strip(),
                    "version": tds[2].text().strip(),
                    "summary": tds[3].text().strip(),
                })
            elif sec_id == "events" and len(tds) >= 3:
                data["events"].append({
                    "title": tds[0].text().strip(),
                    "version": tds[1].text().strip(),
                    "summary": tds[2].text().strip(),
                })
            elif sec_id == "chars" and len(tds) >= 2:
                data["chars"].append({
                    "modifierName": tds[0].text().strip(),
                    "story": tds[1].text().strip(),
                })
    return data


def extract_world():
    doc = parse_html(LEGACY_DIR / "world.html")
    data = {"factions": [], "glossary": [], "timeline": []}
    factions_sec = doc.find("section", id_val="factions")
    if factions_sec:
        for card in factions_sec.find_all("div", cls="card"):
            fbar = card.find("div", cls="fbar")
            color = ""
            if fbar:
                m = re.search(r"background:\s*([^;]+)", fbar.attrs.get("style", ""))
                if m:
                    color = m.group(1).strip()
            a = card.find("a")
            img = card.find("img")
            meta = card.find("div", cls="meta")
            src_div = card.find("div", cls="src")
            src_a = src_div.find("a") if src_div else None
            data["factions"].append({
                "name": a.text().strip() if a else "",
                "color": color,
                "icon": norm_img(img.attrs.get("src")) if img else "",
                "description": meta.text().strip() if meta else "",
                "sourceName": src_a.text().strip() if src_a else "",
                "sourceUrl": src_a.attrs.get("href", "") if src_a else "",
            })

    glossary_sec = doc.find("section", id_val="glossary")
    if glossary_sec:
        for tr in glossary_sec.find_all("tr"):
            tds = tr.find_all("td")
            if len(tds) >= 2:
                data["glossary"].append({
                    "term": tds[0].text().strip(),
                    "definition": tds[1].text().strip(),
                })

    timeline_sec = doc.find("section", id_val="timeline")
    if timeline_sec:
        for tr in timeline_sec.find_all("tr"):
            tds = tr.find_all("td")
            if len(tds) >= 2:
                data["timeline"].append({
                    "era": tds[0].text().strip(),
                    "event": tds[1].text().strip(),
                })
    return data


def save_json(name: str, obj):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / name
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def main():
    modifiers = extract_modifiers()
    skins = extract_skins()
    functors = extract_functors()
    sigils = extract_sigils()
    cg = extract_cg()
    wallpapers = extract_wallpapers()
    story = extract_story()
    world = extract_world()

    save_json("modifiers.json", modifiers)
    save_json("skins.json", skins)
    save_json("functors.json", functors)
    save_json("sigils.json", sigils)
    save_json("cg.json", cg)
    save_json("wallpapers.json", wallpapers)
    save_json("story.json", story)
    save_json("world.json", world)

    print(f"modifiers: {len(modifiers)}")
    print(f"skins: {len(skins)}")
    print(f"functors: {len(functors)}")
    print(f"sigils: {len(sigils)}")
    print("cg:", {c["id"]: len(c["items"]) for c in cg})
    print("wallpapers:", {c["id"]: len(c["items"]) for c in wallpapers})
    print("story:", {k: len(v) for k, v in story.items()})
    print("world:", {k: len(v) for k, v in world.items()})


if __name__ == "__main__":
    main()
