#!/usr/bin/env python3
"""Migrate all 12 JSON archive datasets into normalized SQLite tables in archive.db."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
from pathlib import Path

SCHEMA_SQL = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS Modifiers (
    Slug TEXT PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    Name TEXT NOT NULL DEFAULT '',
    ShortName TEXT NOT NULL DEFAULT '',
    Portrait TEXT NOT NULL DEFAULT '',
    Rarity TEXT NOT NULL DEFAULT '',
    Faction TEXT NOT NULL DEFAULT '',
    Element TEXT NOT NULL DEFAULT '',
    CombatType TEXT NOT NULL DEFAULT '',
    Mechanism TEXT NOT NULL DEFAULT '',
    Obtain TEXT NOT NULL DEFAULT '',
    FunctorName TEXT NOT NULL DEFAULT '',
    FunctorIcon TEXT NOT NULL DEFAULT '',
    WeaponModuleIcon TEXT NOT NULL DEFAULT '',
    WeaponModel TEXT NOT NULL DEFAULT '',
    KeyfromName TEXT NOT NULL DEFAULT '',
    KeyfromIcon TEXT NOT NULL DEFAULT '',
    KeyfromDesc TEXT NOT NULL DEFAULT '',
    KeyfromStory TEXT NOT NULL DEFAULT '',
    Bio TEXT NOT NULL DEFAULT '',
    OfficialDesc TEXT NOT NULL DEFAULT '',
    WeaponDesc TEXT NOT NULL DEFAULT '',
    AnecdoteTitle TEXT NOT NULL DEFAULT '',
    AnecdoteContent TEXT NOT NULL DEFAULT '',
    DrawVideo TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS ModifierHeartChains (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    ModifierSlug TEXT NOT NULL,
    SortOrder INTEGER NOT NULL,
    Title TEXT NOT NULL DEFAULT '',
    Content TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS IX_ModifierHeartChains_Slug ON ModifierHeartChains(ModifierSlug, SortOrder);

CREATE TABLE IF NOT EXISTS ModifierVoiceLines (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    ModifierSlug TEXT NOT NULL,
    SortOrder INTEGER NOT NULL,
    Line TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS IX_ModifierVoiceLines_Slug ON ModifierVoiceLines(ModifierSlug, SortOrder);

CREATE TABLE IF NOT EXISTS ModifierAudioFiles (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    ModifierSlug TEXT NOT NULL,
    SortOrder INTEGER NOT NULL,
    FilePath TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS IX_ModifierAudioFiles_Slug ON ModifierAudioFiles(ModifierSlug, SortOrder);

CREATE TABLE IF NOT EXISTS ModifierSkins (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    ModifierSlug TEXT NOT NULL,
    SortOrder INTEGER NOT NULL,
    Image TEXT NOT NULL DEFAULT '',
    Caption TEXT NOT NULL DEFAULT '',
    VideoUrl TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS IX_ModifierSkins_Slug ON ModifierSkins(ModifierSlug, SortOrder);

CREATE TABLE IF NOT EXISTS ModifierSkills (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    ModifierSlug TEXT NOT NULL,
    SortOrder INTEGER NOT NULL,
    Slot TEXT NOT NULL DEFAULT '',
    Icon TEXT NOT NULL DEFAULT '',
    Name TEXT NOT NULL DEFAULT '',
    Element TEXT NOT NULL DEFAULT '',
    Cooldown TEXT NOT NULL DEFAULT '',
    Cost TEXT NOT NULL DEFAULT '',
    Description TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS IX_ModifierSkills_Slug ON ModifierSkills(ModifierSlug, SortOrder);

CREATE TABLE IF NOT EXISTS ModifierArchives (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    ModifierSlug TEXT NOT NULL,
    SortOrder INTEGER NOT NULL,
    Label TEXT NOT NULL DEFAULT '',
    Value TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS IX_ModifierArchives_Slug ON ModifierArchives(ModifierSlug, SortOrder);

CREATE TABLE IF NOT EXISTS Skins (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    SortOrder INTEGER NOT NULL,
    Name TEXT NOT NULL DEFAULT '',
    Faction TEXT NOT NULL DEFAULT '',
    Image TEXT NOT NULL DEFAULT '',
    ModifierName TEXT NOT NULL DEFAULT '',
    ModifierSlug TEXT NOT NULL DEFAULT '',
    Obtain TEXT NOT NULL DEFAULT '',
    VideoUrl TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS Functors (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    SortOrder INTEGER NOT NULL,
    FunctorName TEXT NOT NULL DEFAULT '',
    FunctorIcon TEXT NOT NULL DEFAULT '',
    WeaponModuleIcon TEXT NOT NULL DEFAULT '',
    WeaponModel TEXT NOT NULL DEFAULT '',
    ModifierName TEXT NOT NULL DEFAULT '',
    ModifierSlug TEXT NOT NULL DEFAULT '',
    Faction TEXT NOT NULL DEFAULT '',
    WeaponDesc TEXT NOT NULL DEFAULT '',
    KeyfromName TEXT NOT NULL DEFAULT '',
    KeyfromIcon TEXT NOT NULL DEFAULT '',
    KeyfromDesc TEXT NOT NULL DEFAULT '',
    KeyfromStory TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS Sigils (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    SortOrder INTEGER NOT NULL,
    Name TEXT NOT NULL DEFAULT '',
    Category TEXT NOT NULL DEFAULT '',
    Icon TEXT NOT NULL DEFAULT '',
    Quote TEXT NOT NULL DEFAULT '',
    Effect TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS SigilBadges (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    SigilId INTEGER NOT NULL,
    SortOrder INTEGER NOT NULL,
    Badge TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS IX_SigilBadges_SigilId ON SigilBadges(SigilId, SortOrder);

CREATE TABLE IF NOT EXISTS CgCategories (
    Id TEXT PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    Name TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS CgItems (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    CategoryId TEXT NOT NULL,
    SortOrder INTEGER NOT NULL,
    Title TEXT NOT NULL DEFAULT '',
    Image TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS IX_CgItems_CategoryId ON CgItems(CategoryId, SortOrder);

CREATE TABLE IF NOT EXISTS WallpaperCategories (
    Id TEXT PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    Name TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS WallpaperItems (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    CategoryId TEXT NOT NULL,
    SortOrder INTEGER NOT NULL,
    Title TEXT NOT NULL DEFAULT '',
    Alt TEXT NOT NULL DEFAULT '',
    Resolution TEXT NOT NULL DEFAULT '',
    Image TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS IX_WallpaperItems_CategoryId ON WallpaperItems(CategoryId, SortOrder);

CREATE TABLE IF NOT EXISTS StoryMain (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    SortOrder INTEGER NOT NULL,
    Chapter TEXT NOT NULL DEFAULT '',
    Title TEXT NOT NULL DEFAULT '',
    Version TEXT NOT NULL DEFAULT '',
    ReleaseDate TEXT NOT NULL DEFAULT '',
    Summary TEXT NOT NULL DEFAULT '',
    BbsUrl TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS StoryEvents (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    SortOrder INTEGER NOT NULL,
    Title TEXT NOT NULL DEFAULT '',
    Version TEXT NOT NULL DEFAULT '',
    ReleaseDate TEXT NOT NULL DEFAULT '',
    Summary TEXT NOT NULL DEFAULT '',
    BbsUrl TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS StoryChars (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    SortOrder INTEGER NOT NULL,
    ModifierName TEXT NOT NULL DEFAULT '',
    Story TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS WorldFactions (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    SortOrder INTEGER NOT NULL,
    Name TEXT NOT NULL DEFAULT '',
    Color TEXT NOT NULL DEFAULT '',
    Icon TEXT NOT NULL DEFAULT '',
    Description TEXT NOT NULL DEFAULT '',
    SourceName TEXT NOT NULL DEFAULT '',
    SourceUrl TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS WorldGlossary (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    SortOrder INTEGER NOT NULL,
    Term TEXT NOT NULL DEFAULT '',
    Definition TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS WorldTimeline (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    SortOrder INTEGER NOT NULL,
    Era TEXT NOT NULL DEFAULT '',
    Event TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS LoreArchives (
    Id INTEGER PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    Name TEXT NOT NULL DEFAULT '',
    Content TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS StoryChapters (
    Id INTEGER PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    ChapterNum TEXT NOT NULL DEFAULT '',
    Title TEXT NOT NULL DEFAULT '',
    Version TEXT NOT NULL DEFAULT '',
    ReleaseDate TEXT NOT NULL DEFAULT '',
    BbsUrl TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS StoryStages (
    RowId INTEGER PRIMARY KEY AUTOINCREMENT,
    StageId INTEGER NOT NULL,
    ChapterId INTEGER NOT NULL,
    SortOrder INTEGER NOT NULL,
    StageNum TEXT NOT NULL DEFAULT '',
    Name TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS IX_StoryStages_ChapterId ON StoryStages(ChapterId, SortOrder);

CREATE TABLE IF NOT EXISTS StoryNodes (
    RowId INTEGER PRIMARY KEY AUTOINCREMENT,
    NodeId INTEGER NOT NULL,
    StageRowId INTEGER NOT NULL,
    SortOrder INTEGER NOT NULL,
    Name TEXT NOT NULL DEFAULT '',
    Desc TEXT NOT NULL DEFAULT '',
    BgmKey TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS IX_StoryNodes_StageRowId ON StoryNodes(StageRowId, SortOrder);

CREATE TABLE IF NOT EXISTS StoryNodeDialogues (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    NodeRowId INTEGER NOT NULL,
    SortOrder INTEGER NOT NULL,
    Speaker TEXT NOT NULL DEFAULT '',
    Content TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS IX_StoryNodeDialogues_NodeRowId ON StoryNodeDialogues(NodeRowId, SortOrder);

CREATE TABLE IF NOT EXISTS StorySubtitles (
    Id TEXT PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    Title TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS StorySubtitleLines (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    SubtitleId TEXT NOT NULL,
    SortOrder INTEGER NOT NULL,
    StartSec REAL NOT NULL DEFAULT 0,
    EndSec REAL NOT NULL DEFAULT 0,
    Content TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS IX_StorySubtitleLines_SubtitleId ON StorySubtitleLines(SubtitleId, SortOrder);

CREATE TABLE IF NOT EXISTS StoryDialogues (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    ChapterId INTEGER NOT NULL,
    SortOrder INTEGER NOT NULL,
    Speaker TEXT NOT NULL DEFAULT '',
    Content TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS IX_StoryDialogues_ChapterId ON StoryDialogues(ChapterId, SortOrder);

CREATE TABLE IF NOT EXISTS BgmTracks (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    SortOrder INTEGER NOT NULL,
    Key TEXT NOT NULL DEFAULT '',
    Title TEXT NOT NULL DEFAULT '',
    Category TEXT NOT NULL DEFAULT '',
    File TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS MusicAlbums (
    Id INTEGER PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    AlbumName TEXT NOT NULL DEFAULT '',
    VerName TEXT NOT NULL DEFAULT '',
    Cover TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS MusicAlbumTracks (
    RowId INTEGER PRIMARY KEY AUTOINCREMENT,
    TrackId INTEGER NOT NULL,
    AlbumId INTEGER NOT NULL,
    SortOrder INTEGER NOT NULL,
    Title TEXT NOT NULL DEFAULT '',
    Author TEXT NOT NULL DEFAULT '',
    Detail TEXT NOT NULL DEFAULT '',
    Key TEXT NOT NULL DEFAULT '',
    File TEXT NOT NULL DEFAULT '',
    Playable INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS IX_MusicAlbumTracks_AlbumId ON MusicAlbumTracks(AlbumId, SortOrder);

CREATE TABLE IF NOT EXISTS Avatars (
    Id TEXT PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    Name TEXT NOT NULL DEFAULT '',
    Category TEXT NOT NULL DEFAULT '',
    Faction TEXT NOT NULL DEFAULT '',
    Image TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS Videos (
    Id TEXT PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    Category TEXT NOT NULL DEFAULT '',
    CategoryName TEXT NOT NULL DEFAULT '',
    Title TEXT NOT NULL DEFAULT '',
    ModifierName TEXT NOT NULL DEFAULT '',
    ModifierSlug TEXT NOT NULL DEFAULT '',
    Faction TEXT NOT NULL DEFAULT '',
    SkinName TEXT NOT NULL DEFAULT '',
    VideoUrl TEXT NOT NULL DEFAULT '',
    PosterUrl TEXT NOT NULL DEFAULT '',
    SizeBytes INTEGER NOT NULL DEFAULT 0,
    HasAudio INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS IX_Videos_Category ON Videos(Category, SortOrder);

CREATE TABLE IF NOT EXISTS AchievementCategories (
    Id INTEGER PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    Key TEXT NOT NULL DEFAULT '',
    Name TEXT NOT NULL DEFAULT '',
    Icon TEXT NOT NULL DEFAULT '',
    Count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS Achievements (
    Id INTEGER PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    TypeId INTEGER NOT NULL,
    TypeKey TEXT NOT NULL DEFAULT '',
    TypeName TEXT NOT NULL DEFAULT '',
    TypeIcon TEXT NOT NULL DEFAULT '',
    Name TEXT NOT NULL DEFAULT '',
    Desc TEXT NOT NULL DEFAULT '',
    Need INTEGER NOT NULL DEFAULT 1,
    IsHide INTEGER NOT NULL DEFAULT 0,
    RewardsJson TEXT NOT NULL DEFAULT '[]'
);
CREATE INDEX IF NOT EXISTS IX_Achievements_TypeId ON Achievements(TypeId, SortOrder);

CREATE TABLE IF NOT EXISTS AchievementStories (
    Id INTEGER PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    Name TEXT NOT NULL DEFAULT '',
    UnlockPoint INTEGER NOT NULL DEFAULT 0,
    Desc TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS DecorationCategories (
    Key TEXT PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    Name TEXT NOT NULL DEFAULT '',
    Count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS Decorations (
    Id INTEGER PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    Category TEXT NOT NULL DEFAULT '',
    CategoryName TEXT NOT NULL DEFAULT '',
    Name TEXT NOT NULL DEFAULT '',
    Desc TEXT NOT NULL DEFAULT '',
    Obtain TEXT NOT NULL DEFAULT '',
    Image TEXT NOT NULL DEFAULT '',
    IsDynamic INTEGER NOT NULL DEFAULT 0,
    Resource TEXT NOT NULL DEFAULT '',
    SubGroup TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS IX_Decorations_Category ON Decorations(Category, SortOrder);

CREATE TABLE IF NOT EXISTS Items (
    Id INTEGER PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    Name TEXT NOT NULL DEFAULT '',
    Category TEXT NOT NULL DEFAULT '',
    CategoryName TEXT NOT NULL DEFAULT '',
    Rare INTEGER NOT NULL DEFAULT 1,
    Desc TEXT NOT NULL DEFAULT '',
    Icon TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS IX_Items_Category ON Items(Category, SortOrder);

CREATE TABLE IF NOT EXISTS Enemies (
    Id INTEGER PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    Name TEXT NOT NULL DEFAULT '',
    RaceId INTEGER NOT NULL DEFAULT 0,
    RaceName TEXT NOT NULL DEFAULT '',
    TypeId INTEGER NOT NULL DEFAULT 1,
    TypeName TEXT NOT NULL DEFAULT '',
    Desc TEXT NOT NULL DEFAULT '',
    InformationJson TEXT NOT NULL DEFAULT '[]',
    SkillsJson TEXT NOT NULL DEFAULT '[]',
    Image TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS IX_Enemies_Type ON Enemies(TypeId, SortOrder);

CREATE TABLE IF NOT EXISTS Servants (
    Id INTEGER PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    Name TEXT NOT NULL DEFAULT '',
    Rare INTEGER NOT NULL DEFAULT 3,
    Faction TEXT NOT NULL DEFAULT '',
    Desc TEXT NOT NULL DEFAULT '',
    EffectDesc TEXT NOT NULL DEFAULT '',
    Story TEXT NOT NULL DEFAULT '',
    ModifierSlug TEXT NOT NULL DEFAULT '',
    ModifierName TEXT NOT NULL DEFAULT '',
    Image TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS IX_Servants_Faction ON Servants(Faction, SortOrder);

CREATE TABLE IF NOT EXISTS ComboSkills (
    Id INTEGER PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    SkillId INTEGER NOT NULL DEFAULT 0,
    Name TEXT NOT NULL DEFAULT '',
    Desc TEXT NOT NULL DEFAULT '',
    HeroesJson TEXT NOT NULL DEFAULT '[]',
    Icon TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS ChatEmojis (
    Id INTEGER PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    Name TEXT NOT NULL DEFAULT '',
    CategoryId INTEGER NOT NULL DEFAULT 0,
    CategoryName TEXT NOT NULL DEFAULT '',
    Desc TEXT NOT NULL DEFAULT '',
    Image TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS IX_ChatEmojis_Cat ON ChatEmojis(CategoryId, SortOrder);

CREATE TABLE IF NOT EXISTS SpecialLetters (
    Id INTEGER PRIMARY KEY,
    SortOrder INTEGER NOT NULL,
    Title TEXT NOT NULL DEFAULT '',
    Sender TEXT NOT NULL DEFAULT '',
    SendDate TEXT NOT NULL DEFAULT '',
    HeroId INTEGER NOT NULL DEFAULT 0,
    ModifierSlug TEXT NOT NULL DEFAULT '',
    Avatar TEXT NOT NULL DEFAULT '',
    Content TEXT NOT NULL DEFAULT ''
);
"""

CATALOG_TABLES = [
    "SpecialLetters",
    "ChatEmojis",
    "ComboSkills",
    "Servants",
    "Enemies",
    "Items",
    "Decorations",
    "DecorationCategories",
    "AchievementStories",
    "Achievements",
    "AchievementCategories",
    "Videos",
    "Avatars",
    "MusicAlbumTracks",
    "MusicAlbums",
    "BgmTracks",
    "StorySubtitleLines",
    "StorySubtitles",
    "StoryDialogues",
    "StoryNodeDialogues",
    "StoryNodes",
    "StoryStages",
    "StoryChapters",
    "LoreArchives",
    "WorldTimeline",
    "WorldGlossary",
    "WorldFactions",
    "StoryChars",
    "StoryEvents",
    "StoryMain",
    "WallpaperItems",
    "WallpaperCategories",
    "CgItems",
    "CgCategories",
    "SigilBadges",
    "Sigils",
    "Functors",
    "Skins",
    "ModifierArchives",
    "ModifierSkills",
    "ModifierSkins",
    "ModifierAudioFiles",
    "ModifierVoiceLines",
    "ModifierHeartChains",
    "Modifiers",
]


def s(val: object) -> str:
    return "" if val is None else str(val)


def i(val: object) -> int:
    if val is None or val == "":
        return 0
    return int(val)


def load_json(data_dir: Path, name: str):
    with (data_dir / name).open("r", encoding="utf-8") as f:
        return json.load(f)


def migrate(data_dir: Path, db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        for tbl in CATALOG_TABLES:
            conn.execute(f"DROP TABLE IF EXISTS {tbl}")
        conn.executescript(SCHEMA_SQL)
        cur = conn.cursor()
        cur.execute("BEGIN")

        # 1. modifiers.json
        for idx, m in enumerate(load_json(data_dir, "modifiers.json")):
            slug = s(m.get("slug"))
            cur.execute(
                """INSERT INTO Modifiers (
                    Slug, SortOrder, Name, ShortName, Portrait, Rarity, Faction, Element,
                    CombatType, Mechanism, Obtain, FunctorName, FunctorIcon, WeaponModuleIcon, WeaponModel, KeyfromName, KeyfromIcon,
                    KeyfromDesc, KeyfromStory, Bio, OfficialDesc, WeaponDesc, AnecdoteTitle, AnecdoteContent, DrawVideo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    slug, idx, s(m.get("name")), s(m.get("shortName")), s(m.get("portrait")),
                    s(m.get("rarity")), s(m.get("faction")), s(m.get("element")),
                    s(m.get("combatType")), s(m.get("mechanism")), s(m.get("obtain")),
                    s(m.get("functorName")), s(m.get("functorIcon")), s(m.get("weaponModuleIcon")), s(m.get("weaponModel")),
                    s(m.get("keyfromName")), s(m.get("keyfromIcon")),
                    s(m.get("keyfromDesc")), s(m.get("keyfromStory")),
                    s(m.get("bio")), s(m.get("officialDesc")), s(m.get("weaponDesc")),
                    s(m.get("anecdoteTitle")), s(m.get("anecdoteContent")), s(m.get("drawVideo")),
                ),
            )
            for j, hc in enumerate(m.get("heartChains") or []):
                cur.execute(
                    "INSERT INTO ModifierHeartChains (ModifierSlug, SortOrder, Title, Content) VALUES (?, ?, ?, ?)",
                    (slug, j, s(hc.get("title")), s(hc.get("content"))),
                )
            for j, line in enumerate(m.get("voiceLines") or []):
                cur.execute(
                    "INSERT INTO ModifierVoiceLines (ModifierSlug, SortOrder, Line) VALUES (?, ?, ?)",
                    (slug, j, s(line)),
                )
            for j, af in enumerate(m.get("audioFiles") or []):
                cur.execute(
                    "INSERT INTO ModifierAudioFiles (ModifierSlug, SortOrder, FilePath) VALUES (?, ?, ?)",
                    (slug, j, s(af)),
                )
            for j, sk in enumerate(m.get("skins") or []):
                cur.execute(
                    "INSERT INTO ModifierSkins (ModifierSlug, SortOrder, Image, Caption, VideoUrl) VALUES (?, ?, ?, ?, ?)",
                    (slug, j, s(sk.get("image")), s(sk.get("caption")), s(sk.get("videoUrl"))),
                )
            for j, skill in enumerate(m.get("skills") or []):
                cur.execute(
                    """INSERT INTO ModifierSkills (
                        ModifierSlug, SortOrder, Slot, Icon, Name, Element, Cooldown, Cost, Description
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        slug, j, s(skill.get("slot")), s(skill.get("icon")), s(skill.get("name")),
                        s(skill.get("element")), s(skill.get("cooldown")), s(skill.get("cost")),
                        s(skill.get("description")),
                    ),
                )
            for j, ar in enumerate(m.get("archive") or []):
                cur.execute(
                    "INSERT INTO ModifierArchives (ModifierSlug, SortOrder, Label, Value) VALUES (?, ?, ?, ?)",
                    (slug, j, s(ar.get("label")), s(ar.get("value"))),
                )

        # 2. skins.json
        for idx, sk in enumerate(load_json(data_dir, "skins.json")):
            cur.execute(
                """INSERT INTO Skins (SortOrder, Name, Faction, Image, ModifierName, ModifierSlug, Obtain, VideoUrl)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    idx, s(sk.get("name")), s(sk.get("faction")), s(sk.get("image")),
                    s(sk.get("modifierName")), s(sk.get("modifierSlug")), s(sk.get("obtain")), s(sk.get("videoUrl")),
                ),
            )

        # 3. functors.json
        for idx, fn in enumerate(load_json(data_dir, "functors.json")):
            cur.execute(
                """INSERT INTO Functors (
                    SortOrder, FunctorName, FunctorIcon, WeaponModuleIcon, WeaponModel, ModifierName, ModifierSlug, Faction,
                    WeaponDesc, KeyfromName, KeyfromIcon, KeyfromDesc, KeyfromStory
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    idx, s(fn.get("functorName")), s(fn.get("functorIcon")), s(fn.get("weaponModuleIcon")), s(fn.get("weaponModel")),
                    s(fn.get("modifierName")), s(fn.get("modifierSlug")), s(fn.get("faction")),
                    s(fn.get("weaponDesc")), s(fn.get("keyfromName")), s(fn.get("keyfromIcon")),
                    s(fn.get("keyfromDesc")), s(fn.get("keyfromStory")),
                ),
            )

        # 4. sigils.json
        for idx, sg in enumerate(load_json(data_dir, "sigils.json")):
            cur.execute(
                "INSERT INTO Sigils (SortOrder, Name, Category, Icon, Quote, Effect) VALUES (?, ?, ?, ?, ?, ?)",
                (idx, s(sg.get("name")), s(sg.get("category")), s(sg.get("icon")), s(sg.get("quote")), s(sg.get("effect"))),
            )
            sigil_id = cur.lastrowid
            for j, badge in enumerate(sg.get("badges") or []):
                cur.execute(
                    "INSERT INTO SigilBadges (SigilId, SortOrder, Badge) VALUES (?, ?, ?)",
                    (sigil_id, j, s(badge)),
                )

        # 5. cg.json
        for idx, cat in enumerate(load_json(data_dir, "cg.json")):
            cid = s(cat.get("id"))
            cur.execute(
                "INSERT INTO CgCategories (Id, SortOrder, Name) VALUES (?, ?, ?)",
                (cid, idx, s(cat.get("name"))),
            )
            for j, item in enumerate(cat.get("items") or []):
                cur.execute(
                    "INSERT INTO CgItems (CategoryId, SortOrder, Title, Image) VALUES (?, ?, ?, ?)",
                    (cid, j, s(item.get("title")), s(item.get("image"))),
                )

        # 6. wallpapers.json
        for idx, cat in enumerate(load_json(data_dir, "wallpapers.json")):
            cid = s(cat.get("id"))
            cur.execute(
                "INSERT INTO WallpaperCategories (Id, SortOrder, Name) VALUES (?, ?, ?)",
                (cid, idx, s(cat.get("name"))),
            )
            for j, item in enumerate(cat.get("items") or []):
                cur.execute(
                    "INSERT INTO WallpaperItems (CategoryId, SortOrder, Title, Alt, Resolution, Image) VALUES (?, ?, ?, ?, ?, ?)",
                    (cid, j, s(item.get("title")), s(item.get("alt")), s(item.get("resolution")), s(item.get("image"))),
                )

        # 7. story.json
        story = load_json(data_dir, "story.json")
        for idx, row in enumerate(story.get("main") or []):
            cur.execute(
                "INSERT INTO StoryMain (SortOrder, Chapter, Title, Version, ReleaseDate, Summary, BbsUrl) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (idx, s(row.get("chapter")), s(row.get("title")), s(row.get("version")), s(row.get("releaseDate")), s(row.get("summary")), s(row.get("bbsUrl"))),
            )
        for idx, row in enumerate(story.get("events") or []):
            cur.execute(
                "INSERT INTO StoryEvents (SortOrder, Title, Version, ReleaseDate, Summary, BbsUrl) VALUES (?, ?, ?, ?, ?, ?)",
                (idx, s(row.get("title")), s(row.get("version")), s(row.get("releaseDate")), s(row.get("summary")), s(row.get("bbsUrl"))),
            )
        for idx, row in enumerate(story.get("chars") or []):
            cur.execute(
                "INSERT INTO StoryChars (SortOrder, ModifierName, Story) VALUES (?, ?, ?)",
                (idx, s(row.get("modifierName")), s(row.get("story"))),
            )

        # 8. world.json
        world = load_json(data_dir, "world.json")
        for idx, row in enumerate(world.get("factions") or []):
            cur.execute(
                """INSERT INTO WorldFactions (SortOrder, Name, Color, Icon, Description, SourceName, SourceUrl)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    idx, s(row.get("name")), s(row.get("color")), s(row.get("icon")),
                    s(row.get("description")), s(row.get("sourceName")), s(row.get("sourceUrl")),
                ),
            )
        for idx, row in enumerate(world.get("glossary") or []):
            cur.execute(
                "INSERT INTO WorldGlossary (SortOrder, Term, Definition) VALUES (?, ?, ?)",
                (idx, s(row.get("term")), s(row.get("definition"))),
            )
        for idx, row in enumerate(world.get("timeline") or []):
            cur.execute(
                "INSERT INTO WorldTimeline (SortOrder, Era, Event) VALUES (?, ?, ?)",
                (idx, s(row.get("era")), s(row.get("event"))),
            )

        # 9. lore_archives.json
        for idx, row in enumerate(load_json(data_dir, "lore_archives.json")):
            cur.execute(
                "INSERT INTO LoreArchives (Id, SortOrder, Name, Content) VALUES (?, ?, ?, ?)",
                (i(row.get("id")), idx, s(row.get("name")), s(row.get("content"))),
            )

        # 10. story_chapters.json
        for idx, ch in enumerate(load_json(data_dir, "story_chapters.json")):
            ch_id = i(ch.get("id"))
            cur.execute(
                "INSERT INTO StoryChapters (Id, SortOrder, ChapterNum, Title, Version, ReleaseDate, BbsUrl) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (ch_id, idx, s(ch.get("chapterNum")), s(ch.get("title")), s(ch.get("version")), s(ch.get("releaseDate")), s(ch.get("bbsUrl"))),
            )
            for j, st in enumerate(ch.get("stages") or []):
                cur.execute(
                    "INSERT INTO StoryStages (StageId, ChapterId, SortOrder, StageNum, Name) VALUES (?, ?, ?, ?, ?)",
                    (i(st.get("id")), ch_id, j, s(st.get("stageNum")), s(st.get("name"))),
                )
                stage_row_id = cur.lastrowid
                for k, nd in enumerate(st.get("nodes") or []):
                    cur.execute(
                        "INSERT INTO StoryNodes (NodeId, StageRowId, SortOrder, Name, Desc, BgmKey) VALUES (?, ?, ?, ?, ?, ?)",
                        (i(nd.get("id")), stage_row_id, k, s(nd.get("name")), s(nd.get("desc")), s(nd.get("bgmKey"))),
                    )
                    node_row_id = cur.lastrowid
                    for d_idx, dlg in enumerate(nd.get("dialogues") or []):
                        cur.execute(
                            "INSERT INTO StoryNodeDialogues (NodeRowId, SortOrder, Speaker, Content) VALUES (?, ?, ?, ?)",
                            (node_row_id, d_idx, s(dlg.get("speaker")), s(dlg.get("content"))),
                        )
            for j, dlg in enumerate(ch.get("dialogues") or []):
                cur.execute(
                    "INSERT INTO StoryDialogues (ChapterId, SortOrder, Speaker, Content) VALUES (?, ?, ?, ?)",
                    (ch_id, j, s(dlg.get("speaker")), s(dlg.get("content"))),
                )

        # 11. bgm.json
        for idx, tr in enumerate(load_json(data_dir, "bgm.json")):
            cur.execute(
                "INSERT INTO BgmTracks (SortOrder, Key, Title, Category, File) VALUES (?, ?, ?, ?, ?)",
                (idx, s(tr.get("key")), s(tr.get("title")), s(tr.get("category")), s(tr.get("file"))),
            )

        # 12. music_albums.json
        for idx, al in enumerate(load_json(data_dir, "music_albums.json")):
            al_id = i(al.get("id"))
            cur.execute(
                "INSERT INTO MusicAlbums (Id, SortOrder, AlbumName, VerName, Cover) VALUES (?, ?, ?, ?, ?)",
                (al_id, idx, s(al.get("albumName")), s(al.get("verName")), s(al.get("cover"))),
            )
            for j, tr in enumerate(al.get("tracks") or []):
                cur.execute(
                    """INSERT INTO MusicAlbumTracks (
                        TrackId, AlbumId, SortOrder, Title, Author, Detail, Key, File, Playable
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        i(tr.get("id")), al_id, j, s(tr.get("title")), s(tr.get("author")),
                        s(tr.get("detail")), s(tr.get("key")), s(tr.get("file")),
                        1 if tr.get("playable") else 0,
                    ),
                )

        # 13. story_subtitles.json (optional)
        sub_path = data_dir / "story_subtitles.json"
        if sub_path.is_file():
            for idx, sub in enumerate(load_json(data_dir, "story_subtitles.json")):
                sid = s(sub.get("id"))
                cur.execute(
                    "INSERT INTO StorySubtitles (Id, SortOrder, Title) VALUES (?, ?, ?)",
                    (sid, idx, s(sub.get("title"))),
                )
                for j, ln in enumerate(sub.get("lines") or []):
                    cur.execute(
                        "INSERT INTO StorySubtitleLines (SubtitleId, SortOrder, StartSec, EndSec, Content) VALUES (?, ?, ?, ?, ?)",
                        (sid, j, float(ln.get("startSec") or 0), float(ln.get("endSec") or 0), s(ln.get("content"))),
                    )

        # 14. avatars.json (optional)
        av_path = data_dir / "avatars.json"
        if av_path.is_file():
            for idx, av in enumerate(load_json(data_dir, "avatars.json")):
                cur.execute(
                    "INSERT INTO Avatars (Id, SortOrder, Name, Category, Faction, Image) VALUES (?, ?, ?, ?, ?, ?)",
                    (s(av.get("id")), idx, s(av.get("name")), s(av.get("category")), s(av.get("faction")), s(av.get("image"))),
                )

        # 15. videos.json (optional)
        vid_path = data_dir / "videos.json"
        if vid_path.is_file():
            for idx, v in enumerate(load_json(data_dir, "videos.json")):
                cur.execute(
                    """INSERT INTO Videos (
                        Id, SortOrder, Category, CategoryName, Title, ModifierName, ModifierSlug,
                        Faction, SkinName, VideoUrl, PosterUrl, SizeBytes, HasAudio
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        s(v.get("id")), idx, s(v.get("category")), s(v.get("categoryName")), s(v.get("title")),
                        s(v.get("modifierName")), s(v.get("modifierSlug")), s(v.get("faction")),
                        s(v.get("skinName")), s(v.get("videoUrl")), s(v.get("posterUrl")),
                        i(v.get("sizeBytes")), 1 if v.get("hasAudio", True) else 0,
                    ),
                )

        # 16. achievements.json (optional)
        ach_path = data_dir / "achievements.json"
        if ach_path.is_file():
            ach_data = load_json(data_dir, "achievements.json")
            for idx, c in enumerate(ach_data.get("categories") or []):
                cur.execute(
                    "INSERT INTO AchievementCategories (Id, SortOrder, Key, Name, Icon, Count) VALUES (?, ?, ?, ?, ?, ?)",
                    (i(c.get("id")), idx, s(c.get("key")), s(c.get("name")), s(c.get("icon")), i(c.get("count"))),
                )
            for idx, a in enumerate(ach_data.get("achievements") or []):
                cur.execute(
                    """INSERT INTO Achievements (
                        Id, SortOrder, TypeId, TypeKey, TypeName, TypeIcon, Name, Desc, Need, IsHide, RewardsJson
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        i(a.get("id")), idx, i(a.get("typeId")), s(a.get("typeKey")), s(a.get("typeName")),
                        s(a.get("typeIcon")), s(a.get("name")), s(a.get("desc")), i(a.get("need")),
                        1 if a.get("isHide") else 0, json.dumps(a.get("rewards") or [], ensure_ascii=False),
                    ),
                )
            for idx, st in enumerate(ach_data.get("stories") or []):
                cur.execute(
                    "INSERT INTO AchievementStories (Id, SortOrder, Name, UnlockPoint, Desc) VALUES (?, ?, ?, ?, ?)",
                    (i(st.get("id")), idx, s(st.get("name")), i(st.get("unlockPoint")), s(st.get("desc"))),
                )

        # 17. decorations.json (optional)
        dec_path = data_dir / "decorations.json"
        if dec_path.is_file():
            dec_data = load_json(data_dir, "decorations.json")
            for idx, c in enumerate(dec_data.get("categories") or []):
                cur.execute(
                    "INSERT INTO DecorationCategories (Key, SortOrder, Name, Count) VALUES (?, ?, ?, ?)",
                    (s(c.get("key")), idx, s(c.get("name")), i(c.get("count"))),
                )
            for idx, d in enumerate(dec_data.get("items") or []):
                cur.execute(
                    """INSERT INTO Decorations (
                        Id, SortOrder, Category, CategoryName, Name, Desc, Obtain, Image, IsDynamic, Resource, SubGroup
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        i(d.get("id")), idx, s(d.get("category")), s(d.get("categoryName")),
                        s(d.get("name")), s(d.get("desc")), s(d.get("obtain")), s(d.get("image")),
                        1 if d.get("isDynamic") else 0, s(d.get("resource")), s(d.get("subGroup")),
                    ),
                )

        # 18. items.json (optional)
        items_path = data_dir / "items.json"
        if items_path.is_file():
            for idx, it in enumerate(load_json(data_dir, "items.json")):
                cur.execute(
                    """INSERT INTO Items (
                        Id, SortOrder, Name, Category, CategoryName, Rare, Desc, Icon
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        i(it.get("id")), idx, s(it.get("name")), s(it.get("category")),
                        s(it.get("categoryName")), i(it.get("rare")), s(it.get("desc")), s(it.get("icon")),
                    ),
                )

        # 19. enemies.json (optional)
        ep = data_dir / "enemies.json"
        if ep.is_file():
            for idx, en in enumerate(load_json(data_dir, "enemies.json")):
                cur.execute(
                    """INSERT INTO Enemies (
                        Id, SortOrder, Name, RaceId, RaceName, TypeId, TypeName, Desc, InformationJson, SkillsJson, Image
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        i(en.get("id")), idx, s(en.get("name")), i(en.get("raceId")), s(en.get("raceName")),
                        i(en.get("typeId")), s(en.get("typeName")), s(en.get("desc")),
                        json.dumps(en.get("information") or [], ensure_ascii=False),
                        json.dumps(en.get("skills") or [], ensure_ascii=False),
                        s(en.get("image")),
                    ),
                )

        # 20. servants.json (optional)
        sp = data_dir / "servants.json"
        if sp.is_file():
            for idx, sv in enumerate(load_json(data_dir, "servants.json")):
                cur.execute(
                    """INSERT INTO Servants (
                        Id, SortOrder, Name, Rare, Faction, Desc, EffectDesc, Story, ModifierSlug, ModifierName, Image
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        i(sv.get("id")), idx, s(sv.get("name")), i(sv.get("rare")), s(sv.get("faction")),
                        s(sv.get("desc")), s(sv.get("effectDesc")), s(sv.get("story")),
                        s(sv.get("modifierSlug")), s(sv.get("modifierName")), s(sv.get("image")),
                    ),
                )

        # 21. combos.json (optional)
        cp = data_dir / "combos.json"
        if cp.is_file():
            for idx, cb in enumerate(load_json(data_dir, "combos.json")):
                cur.execute(
                    """INSERT INTO ComboSkills (
                        Id, SortOrder, SkillId, Name, Desc, HeroesJson, Icon
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        i(cb.get("id")), idx, i(cb.get("skillId")), s(cb.get("name")), s(cb.get("desc")),
                        json.dumps(cb.get("heroes") or [], ensure_ascii=False), s(cb.get("icon")),
                    ),
                )

        # 22. emojis.json (optional)
        emp = data_dir / "emojis.json"
        if emp.is_file():
            for idx, em in enumerate(load_json(data_dir, "emojis.json")):
                cur.execute(
                    """INSERT INTO ChatEmojis (
                        Id, SortOrder, Name, CategoryId, CategoryName, Desc, Image
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        i(em.get("id")), idx, s(em.get("name")), i(em.get("categoryId")),
                        s(em.get("categoryName")), s(em.get("desc")), s(em.get("image")),
                    ),
                )

        # 23. letters.json (optional)
        lp = data_dir / "letters.json"
        if lp.is_file():
            for idx, lt in enumerate(load_json(data_dir, "letters.json")):
                cur.execute(
                    """INSERT INTO SpecialLetters (
                        Id, SortOrder, Title, Sender, SendDate, HeroId, ModifierSlug, Avatar, Content
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        i(lt.get("id")), idx, s(lt.get("title")), s(lt.get("sender")), s(lt.get("sendDate")),
                        i(lt.get("heroId")), s(lt.get("modifierSlug")), s(lt.get("avatar")), s(lt.get("content")),
                    ),
                )

        conn.commit()

        print(f"Migrated JSON from {data_dir} into {db_path}:")
        for tbl in reversed(CATALOG_TABLES):
            cnt = cur.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
            print(f"  {tbl}: {cnt}")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", default="data", help="Directory containing JSON files")
    parser.add_argument("--db", default=os.path.join("src", "AetherGazerArchive.Web", "Data", "archive.db"), help="Target SQLite database path")
    args = parser.parse_args()
    migrate(Path(args.data_dir), Path(args.db))


if __name__ == "__main__":
    main()
