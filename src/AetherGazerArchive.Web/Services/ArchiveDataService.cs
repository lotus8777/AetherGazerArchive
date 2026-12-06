using AetherGazerArchive.Web.Models;
using Microsoft.Data.Sqlite;

namespace AetherGazerArchive.Web.Services;

public sealed class ArchiveDataService
{
    private readonly Dictionary<string, ModifierInfo> _modifierBySlug;
    private readonly Dictionary<int, StoryChapter> _chapterById;

    public IReadOnlyList<ModifierInfo> Modifiers { get; }
    public IReadOnlyList<SkinItem> Skins { get; }
    public IReadOnlyList<FunctorItem> Functors { get; }
    public IReadOnlyList<SigilItem> Sigils { get; }
    public IReadOnlyList<CgCategory> CgCategories { get; }
    public IReadOnlyList<WallpaperCategory> WallpaperCategories { get; }
    public StoryData Story { get; }
    public WorldData World { get; }
    public IReadOnlyList<LoreArchiveItem> LoreArchives { get; }
    public IReadOnlyList<StoryChapter> StoryChapters { get; }
    public IReadOnlyList<StorySubtitle> StorySubtitles { get; }
    public IReadOnlyList<BgmTrack> BgmTracks { get; }
    public IReadOnlyList<MusicAlbum> MusicAlbums { get; }
    public IReadOnlyList<AvatarItem> Avatars { get; }
    public IReadOnlyList<VideoItem> Videos { get; }
    public IReadOnlyList<AchievementCategory> AchievementCategories { get; }
    public IReadOnlyList<AchievementItem> Achievements { get; }
    public IReadOnlyList<AchievementStoryItem> AchievementStories { get; }
    public int TotalAchievementOffsetPoints { get; }
    public IReadOnlyList<DecorationCategory> DecorationCategories { get; }
    public IReadOnlyList<DecorationItem> Decorations { get; }
    public IReadOnlyList<GameItem> Items { get; }
    public IReadOnlyList<EnemyItem> Enemies { get; }
    public IReadOnlyList<ServantItem> Servants { get; }
    public IReadOnlyList<ComboSkillItem> ComboSkills { get; }
    public IReadOnlyList<ChatEmojiItem> ChatEmojis { get; }
    public IReadOnlyList<SpecialLetterItem> SpecialLetters { get; }

    public ArchiveDataService(IWebHostEnvironment env, IConfiguration config)
    {
        var dbPath = config["Archive:DbPath"];
        if (string.IsNullOrWhiteSpace(dbPath))
        {
            if (OperatingSystem.IsLinux())
            {
                dbPath = "/opt/aether-archive-data/archive.db";
            }
            else
            {
                dbPath = Path.Combine(env.ContentRootPath, "Data", "archive.db");
                if (!File.Exists(dbPath))
                {
                    dbPath = Path.Combine(AppContext.BaseDirectory, "Data", "archive.db");
                }
            }
        }

        if (!File.Exists(dbPath))
        {
            throw new FileNotFoundException($"Archive SQLite database not found at '{dbPath}'.", dbPath);
        }

        using var conn = new SqliteConnection($"Data Source={dbPath}");
        conn.Open();

        Modifiers = LoadModifiers(conn);
        Skins = LoadSkins(conn);
        Functors = LoadFunctors(conn);
        Sigils = LoadSigils(conn);
        CgCategories = LoadCgCategories(conn);
        WallpaperCategories = LoadWallpaperCategories(conn);
        Story = LoadStory(conn);
        World = LoadWorld(conn);
        LoreArchives = LoadLoreArchives(conn);
        StoryChapters = LoadStoryChapters(conn);
        StorySubtitles = LoadStorySubtitles(conn);
        BgmTracks = LoadBgmTracks(conn);
        MusicAlbums = LoadMusicAlbums(conn);
        Avatars = LoadAvatars(conn);
        Videos = LoadVideos(conn);
        AchievementCategories = LoadAchievementCategories(conn);
        Achievements = LoadAchievements(conn);
        AchievementStories = LoadAchievementStories(conn);
        TotalAchievementOffsetPoints = Achievements.Sum(a => a.Rewards.Where(r => r.ItemId == 33).Sum(r => r.Count));
        DecorationCategories = LoadDecorationCategories(conn);
        Decorations = LoadDecorations(conn);
        Items = LoadItems(conn);
        Enemies = LoadEnemies(conn);
        Servants = LoadServants(conn);
        ComboSkills = LoadComboSkills(conn);
        ChatEmojis = LoadChatEmojis(conn);
        SpecialLetters = LoadSpecialLetters(conn);

        _modifierBySlug = Modifiers.ToDictionary(m => m.Slug, StringComparer.OrdinalIgnoreCase);
        _chapterById = StoryChapters.ToDictionary(c => c.Id);
    }

    public StoryChapter? GetStoryChapter(int id) =>
        _chapterById.TryGetValue(id, out var ch) ? ch : null;

    public ModifierInfo? GetModifier(string slug) =>
        _modifierBySlug.TryGetValue(slug, out var m) ? m : null;

    public IReadOnlyList<SearchResult> Search(string query, int limit = 24)
    {
        if (string.IsNullOrWhiteSpace(query)) return [];
        var q = query.Trim();
        var results = new List<SearchResult>(limit);

        foreach (var m in Modifiers)
        {
            if (m.Name.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                m.Faction.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                m.Element.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                m.FunctorName.Contains(q, StringComparison.OrdinalIgnoreCase))
            {
                results.Add(new("修正者", m.Name, $"{m.Rarity} · {m.Faction} · {m.Element}", $"/modifiers/{m.Slug}", $"/{m.Portrait}"));
                if (results.Count >= limit) return results;
            }
        }

        foreach (var s in Skins)
        {
            if (s.Name.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                s.ModifierName.Contains(q, StringComparison.OrdinalIgnoreCase))
            {
                results.Add(new("皮肤", s.Name, $"{s.ModifierName} · {s.Faction}", $"/modifiers/{s.ModifierSlug}", string.IsNullOrEmpty(s.Image) ? null : $"/{s.Image}"));
                if (results.Count >= limit) return results;
            }
        }

        foreach (var f in Functors)
        {
            if (f.FunctorName.Contains(q, StringComparison.OrdinalIgnoreCase))
            {
                results.Add(new("权钥", f.FunctorName, $"{f.ModifierName} · {f.Faction}", $"/modifiers/{f.ModifierSlug}?tab=weapon", $"/{f.FunctorIcon}"));
                if (results.Count >= limit) return results;
            }
            if (f.KeyfromName.Contains(q, StringComparison.OrdinalIgnoreCase))
            {
                results.Add(new("钥从", f.KeyfromName, $"{f.ModifierName} · {f.Faction}", $"/modifiers/{f.ModifierSlug}?tab=keyfrom", $"/{f.KeyfromIcon}?v=2"));
                if (results.Count >= limit) return results;
            }
        }

        foreach (var sg in Sigils)
        {
            if (sg.Name.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                sg.Effect.Contains(q, StringComparison.OrdinalIgnoreCase))
            {
                results.Add(new("刻印", sg.Name, sg.Category, "/sigils", $"/{sg.Icon}"));
                if (results.Count >= limit) return results;
            }
        }

        foreach (var g in World.Glossary)
        {
            if (g.Term.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                g.Definition.Contains(q, StringComparison.OrdinalIgnoreCase))
            {
                results.Add(new("设定", g.Term, g.Definition.Length > 48 ? g.Definition[..48] + "…" : g.Definition, "/world#glossary"));
                if (results.Count >= limit) return results;
            }
        }

        foreach (var l in LoreArchives)
        {
            if (l.Name.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                l.Content.Contains(q, StringComparison.OrdinalIgnoreCase))
            {
                results.Add(new("文献", l.Name, l.Content.Length > 48 ? l.Content[..48] + "…" : l.Content, "/world#archives"));
                if (results.Count >= limit) return results;
            }
        }

        foreach (var a in Achievements)
        {
            if (a.Name.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                a.Desc.Contains(q, StringComparison.OrdinalIgnoreCase))
            {
                results.Add(new("成就", a.Name, $"{a.TypeName} · {a.Desc}", $"/achievements?cat={a.TypeKey}", string.IsNullOrEmpty(a.TypeIcon) ? null : $"/{a.TypeIcon}"));
                if (results.Count >= limit) return results;
            }
        }

        foreach (var ch in StoryChapters)
        {
            if (ch.Title.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                ch.ChapterNum.Contains(q, StringComparison.OrdinalIgnoreCase))
            {
                results.Add(new("剧情", $"{ch.ChapterNum} · {ch.Title}", $"共 {ch.Stages.Count} 关", $"/story/{ch.Id}"));
                if (results.Count >= limit) return results;
            }
        }

        foreach (var d in Decorations)
        {
            if (d.Name.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                d.Desc.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                d.Obtain.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                d.SubGroup.Contains(q, StringComparison.OrdinalIgnoreCase))
            {
                var sub = string.IsNullOrEmpty(d.Obtain) ? d.CategoryName : $"{d.CategoryName} · {d.Obtain}";
                results.Add(new("装扮", d.Name, sub, $"/decorations?cat={d.Category}&q={Uri.EscapeDataString(d.Name)}", string.IsNullOrEmpty(d.Image) ? null : $"/{d.Image}"));
                if (results.Count >= limit) return results;
            }
        }

        foreach (var it in Items)
        {
            if (it.Name.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                it.Desc.Contains(q, StringComparison.OrdinalIgnoreCase))
            {
                var sub = string.IsNullOrEmpty(it.Desc) ? it.CategoryName : $"{it.CategoryName} · {(it.Desc.Length > 40 ? it.Desc[..40] + "…" : it.Desc)}";
                results.Add(new("道具", it.Name, sub, $"/items?cat={it.Category}&q={Uri.EscapeDataString(it.Name)}", string.IsNullOrEmpty(it.Icon) ? null : $"/{it.Icon}"));
                if (results.Count >= limit) return results;
            }
        }

        foreach (var en in Enemies)
        {
            if (en.Name.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                en.Desc.Contains(q, StringComparison.OrdinalIgnoreCase))
            {
                results.Add(new("视骸", en.Name, $"{en.RaceName} · {en.TypeName}", $"/enemies?q={Uri.EscapeDataString(en.Name)}", string.IsNullOrEmpty(en.Image) ? null : $"/{en.Image}"));
                if (results.Count >= limit) return results;
            }
        }

        foreach (var sv in Servants)
        {
            if (sv.Name.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                sv.EffectDesc.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                sv.ModifierName.Contains(q, StringComparison.OrdinalIgnoreCase))
            {
                var sub = string.IsNullOrEmpty(sv.ModifierName) ? $"{sv.Rare}★ · {sv.Faction}" : $"{sv.Rare}★ · {sv.ModifierName}";
                results.Add(new("钥从", sv.Name, sub, $"/keyfroms?q={Uri.EscapeDataString(sv.Name)}", string.IsNullOrEmpty(sv.Image) ? null : $"/{sv.Image}"));
                if (results.Count >= limit) return results;
            }
        }

        foreach (var cb in ComboSkills)
        {
            if (cb.Name.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                cb.Desc.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                cb.Heroes.Any(h => h.Name.Contains(q, StringComparison.OrdinalIgnoreCase)))
            {
                var hnames = string.Join(" × ", cb.Heroes.Select(h => h.Name));
                results.Add(new("连携", cb.Name, hnames, $"/combos?q={Uri.EscapeDataString(cb.Name)}", string.IsNullOrEmpty(cb.Icon) ? null : $"/{cb.Icon}"));
                if (results.Count >= limit) return results;
            }
        }

        foreach (var em in ChatEmojis)
        {
            if (em.Name.Contains(q, StringComparison.OrdinalIgnoreCase))
            {
                results.Add(new("表情", em.Name, em.CategoryName, $"/emojis?q={Uri.EscapeDataString(em.Name)}", string.IsNullOrEmpty(em.Image) ? null : $"/{em.Image}"));
                if (results.Count >= limit) return results;
            }
        }

        foreach (var lt in SpecialLetters)
        {
            if (lt.Title.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                lt.Sender.Contains(q, StringComparison.OrdinalIgnoreCase))
            {
                results.Add(new("信件", lt.Title, $"{lt.Sender} · {lt.SendDate}", $"/letters?q={Uri.EscapeDataString(lt.Title)}", string.IsNullOrEmpty(lt.Avatar) ? null : $"/{lt.Avatar}"));
                if (results.Count >= limit) return results;
            }
        }

        return results;
    }

    public static string GetFactionIcon(string faction) => faction switch
    {
        "奥山" => "images/icons/aoshan.webp?v=2",
        "尼罗" => "images/icons/niluo.webp?v=2",
        "真樱" => "images/icons/zhenying.webp?v=2",
        "圣树" => "images/icons/shengshu.webp?v=2",
        "众星" => "images/icons/zhongxing.webp?v=2",
        "天垣" => "images/icons/tianyuan.webp?v=2",
        _ => ""
    };

    public static string GetFactionColor(string faction) => faction switch
    {
        "奥山" => "#7568cf",
        "尼罗" => "#d29624",
        "真樱" => "#d94b7a",
        "圣树" => "#349e66",
        "众星" => "#2292b2",
        "天垣" => "#357cc9",
        _ => "#57c7e3"
    };

    public static string GetElementIcon(string element) => element switch
    {
        "物理" => "images/icons/element-physical.webp",
        "火" => "images/icons/element-fire.webp",
        "冰" => "images/icons/element-ice.webp",
        "雷" => "images/icons/element-thunder.webp",
        "风" => "images/icons/element-wind.webp",
        "水" => "images/icons/element-water.webp",
        "光" => "images/icons/element-light.webp",
        "暗" => "images/icons/element-shadow.webp",
        "空白" => "images/icons/element-blank.webp",
        _ => ""
    };

    private static string Str(SqliteDataReader r, int i) => r.IsDBNull(i) ? "" : r.GetString(i);

    private static List<T> ReadList<T>(SqliteConnection conn, string sql, Func<SqliteDataReader, T> map)
    {
        var list = new List<T>();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = sql;
        using var r = cmd.ExecuteReader();
        while (r.Read()) list.Add(map(r));
        return list;
    }

    private static void ReadEach(SqliteConnection conn, string sql, Action<SqliteDataReader> handle)
    {
        using var cmd = conn.CreateCommand();
        cmd.CommandText = sql;
        using var r = cmd.ExecuteReader();
        while (r.Read()) handle(r);
    }

    private static List<ModifierInfo> LoadModifiers(SqliteConnection conn)
    {
        var list = ReadList(conn, """
            SELECT Slug, Name, ShortName, Portrait, Rarity, Faction, Element, CombatType,
                   Mechanism, Obtain, FunctorName, FunctorIcon, WeaponModuleIcon, WeaponModel, KeyfromName, KeyfromIcon,
                   KeyfromDesc, KeyfromStory, Bio, OfficialDesc, WeaponDesc, AnecdoteTitle, AnecdoteContent, DrawVideo
            FROM Modifiers ORDER BY SortOrder
            """, r => new ModifierInfo
        {
            Slug = Str(r, 0),
            Name = Str(r, 1),
            ShortName = Str(r, 2),
            Portrait = Str(r, 3),
            Rarity = Str(r, 4),
            Faction = Str(r, 5),
            Element = Str(r, 6),
            CombatType = Str(r, 7),
            Mechanism = Str(r, 8),
            Obtain = Str(r, 9),
            FunctorName = Str(r, 10),
            FunctorIcon = Str(r, 11),
            WeaponModuleIcon = Str(r, 12),
            WeaponModel = Str(r, 13),
            KeyfromName = Str(r, 14),
            KeyfromIcon = Str(r, 15),
            KeyfromDesc = Str(r, 16),
            KeyfromStory = Str(r, 17),
            Bio = Str(r, 18),
            OfficialDesc = Str(r, 19),
            WeaponDesc = Str(r, 20),
            AnecdoteTitle = Str(r, 21),
            AnecdoteContent = Str(r, 22),
            DrawVideo = Str(r, 23)
        });

        var map = list.ToDictionary(m => m.Slug, StringComparer.OrdinalIgnoreCase);

        ReadEach(conn, "SELECT ModifierSlug, Title, Content FROM ModifierHeartChains ORDER BY SortOrder", r =>
        {
            if (map.TryGetValue(Str(r, 0), out var m))
                m.HeartChains.Add(new HeartChainItem { Title = Str(r, 1), Content = Str(r, 2) });
        });

        ReadEach(conn, "SELECT ModifierSlug, Line FROM ModifierVoiceLines ORDER BY SortOrder", r =>
        {
            if (map.TryGetValue(Str(r, 0), out var m))
                m.VoiceLines.Add(Str(r, 1));
        });

        ReadEach(conn, "SELECT ModifierSlug, FilePath FROM ModifierAudioFiles ORDER BY SortOrder", r =>
        {
            if (map.TryGetValue(Str(r, 0), out var m))
                m.AudioFiles.Add(Str(r, 1));
        });

        ReadEach(conn, "SELECT ModifierSlug, Image, Caption, VideoUrl FROM ModifierSkins ORDER BY SortOrder", r =>
        {
            if (map.TryGetValue(Str(r, 0), out var m))
                m.Skins.Add(new SkinGalleryItem { Image = Str(r, 1), Caption = Str(r, 2), VideoUrl = Str(r, 3) });
        });

        ReadEach(conn, "SELECT ModifierSlug, Slot, Icon, Name, Element, Cooldown, Cost, Description FROM ModifierSkills ORDER BY SortOrder", r =>
        {
            if (map.TryGetValue(Str(r, 0), out var m))
                m.Skills.Add(new SkillInfo
                {
                    Slot = Str(r, 1),
                    Icon = Str(r, 2),
                    Name = Str(r, 3),
                    Element = Str(r, 4),
                    Cooldown = Str(r, 5),
                    Cost = Str(r, 6),
                    Description = Str(r, 7)
                });
        });

        ReadEach(conn, "SELECT ModifierSlug, Label, Value FROM ModifierArchives ORDER BY SortOrder", r =>
        {
            if (map.TryGetValue(Str(r, 0), out var m))
                m.Archive.Add(new ArchiveEntry { Label = Str(r, 1), Value = Str(r, 2) });
        });

        return list;
    }

    private static List<SkinItem> LoadSkins(SqliteConnection conn) => ReadList(conn,
        "SELECT Name, Faction, Image, ModifierName, ModifierSlug, Obtain, VideoUrl FROM Skins ORDER BY SortOrder",
        r => new SkinItem
        {
            Name = Str(r, 0),
            Faction = Str(r, 1),
            Image = Str(r, 2),
            ModifierName = Str(r, 3),
            ModifierSlug = Str(r, 4),
            Obtain = Str(r, 5),
            VideoUrl = Str(r, 6)
        });

    private static List<FunctorItem> LoadFunctors(SqliteConnection conn) => ReadList(conn,
        "SELECT FunctorName, FunctorIcon, WeaponModuleIcon, WeaponModel, ModifierName, ModifierSlug, Faction, WeaponDesc, KeyfromName, KeyfromIcon, KeyfromDesc, KeyfromStory FROM Functors ORDER BY SortOrder",
        r => new FunctorItem
        {
            FunctorName = Str(r, 0),
            FunctorIcon = Str(r, 1),
            WeaponModuleIcon = Str(r, 2),
            WeaponModel = Str(r, 3),
            ModifierName = Str(r, 4),
            ModifierSlug = Str(r, 5),
            Faction = Str(r, 6),
            WeaponDesc = Str(r, 7),
            KeyfromName = Str(r, 8),
            KeyfromIcon = Str(r, 9),
            KeyfromDesc = Str(r, 10),
            KeyfromStory = Str(r, 11)
        });

    private static List<SigilItem> LoadSigils(SqliteConnection conn)
    {
        var map = new Dictionary<long, SigilItem>();
        var list = ReadList(conn, "SELECT Id, Name, Category, Icon, Quote, Effect FROM Sigils ORDER BY SortOrder", r =>
        {
            var id = r.GetInt64(0);
            var item = new SigilItem
            {
                Name = Str(r, 1),
                Category = Str(r, 2),
                Icon = Str(r, 3),
                Quote = Str(r, 4),
                Effect = Str(r, 5)
            };
            map[id] = item;
            return item;
        });

        ReadEach(conn, "SELECT SigilId, Badge FROM SigilBadges ORDER BY SortOrder", r =>
        {
            if (map.TryGetValue(r.GetInt64(0), out var sg))
                sg.Badges.Add(Str(r, 1));
        });

        return list;
    }

    private static List<CgCategory> LoadCgCategories(SqliteConnection conn)
    {
        var list = ReadList(conn, "SELECT Id, Name FROM CgCategories ORDER BY SortOrder", r => new CgCategory
        {
            Id = Str(r, 0),
            Name = Str(r, 1)
        });
        var map = list.ToDictionary(c => c.Id, StringComparer.Ordinal);

        ReadEach(conn, "SELECT CategoryId, Title, Image FROM CgItems ORDER BY SortOrder", r =>
        {
            if (map.TryGetValue(Str(r, 0), out var cat))
                cat.Items.Add(new CgItem { Title = Str(r, 1), Image = Str(r, 2) });
        });

        return list;
    }

    private static List<WallpaperCategory> LoadWallpaperCategories(SqliteConnection conn)
    {
        var list = ReadList(conn, "SELECT Id, Name FROM WallpaperCategories ORDER BY SortOrder", r => new WallpaperCategory
        {
            Id = Str(r, 0),
            Name = Str(r, 1)
        });
        var map = list.ToDictionary(c => c.Id, StringComparer.Ordinal);

        ReadEach(conn, "SELECT CategoryId, Title, Alt, Resolution, Image FROM WallpaperItems ORDER BY SortOrder", r =>
        {
            if (map.TryGetValue(Str(r, 0), out var cat))
                cat.Items.Add(new WallpaperItem
                {
                    Title = Str(r, 1),
                    Alt = Str(r, 2),
                    Resolution = Str(r, 3),
                    Image = Str(r, 4)
                });
        });

        return list;
    }

    private static StoryData LoadStory(SqliteConnection conn) => new()
    {
        Main = ReadList(conn, "SELECT Chapter, Title, Version, ReleaseDate, Summary, BbsUrl FROM StoryMain ORDER BY SortOrder", r => new MainStoryItem
        {
            Chapter = Str(r, 0),
            Title = Str(r, 1),
            Version = Str(r, 2),
            ReleaseDate = Str(r, 3),
            Summary = Str(r, 4),
            BbsUrl = Str(r, 5)
        }),
        Events = ReadList(conn, "SELECT Title, Version, ReleaseDate, Summary, BbsUrl FROM StoryEvents ORDER BY SortOrder", r => new EventStoryItem
        {
            Title = Str(r, 0),
            Version = Str(r, 1),
            ReleaseDate = Str(r, 2),
            Summary = Str(r, 3),
            BbsUrl = Str(r, 4)
        }),
        Chars = ReadList(conn, "SELECT ModifierName, Story FROM StoryChars ORDER BY SortOrder", r => new CharStoryItem
        {
            ModifierName = Str(r, 0),
            Story = Str(r, 1)
        })
    };

    private static WorldData LoadWorld(SqliteConnection conn) => new()
    {
        Factions = ReadList(conn, "SELECT Name, Color, Icon, Description, SourceName, SourceUrl FROM WorldFactions ORDER BY SortOrder", r => new FactionInfo
        {
            Name = Str(r, 0),
            Color = Str(r, 1),
            Icon = Str(r, 2),
            Description = Str(r, 3),
            SourceName = Str(r, 4),
            SourceUrl = Str(r, 5)
        }),
        Glossary = ReadList(conn, "SELECT Term, Definition FROM WorldGlossary ORDER BY SortOrder", r => new GlossaryItem
        {
            Term = Str(r, 0),
            Definition = Str(r, 1)
        }),
        Timeline = ReadList(conn, "SELECT Era, Event FROM WorldTimeline ORDER BY SortOrder", r => new TimelineItem
        {
            Era = Str(r, 0),
            Event = Str(r, 1)
        })
    };

    private static List<LoreArchiveItem> LoadLoreArchives(SqliteConnection conn) => ReadList(conn,
        "SELECT Id, Name, Content FROM LoreArchives ORDER BY SortOrder",
        r => new LoreArchiveItem
        {
            Id = r.GetInt32(0),
            Name = Str(r, 1),
            Content = Str(r, 2)
        });

    private static List<StoryChapter> LoadStoryChapters(SqliteConnection conn)
    {
        var list = ReadList(conn, "SELECT Id, ChapterNum, Title, Version, ReleaseDate, BbsUrl FROM StoryChapters ORDER BY SortOrder", r => new StoryChapter
        {
            Id = r.GetInt32(0),
            ChapterNum = Str(r, 1),
            Title = Str(r, 2),
            Version = Str(r, 3),
            ReleaseDate = Str(r, 4),
            BbsUrl = Str(r, 5)
        });
        var chMap = list.ToDictionary(c => c.Id);
        var stageMap = new Dictionary<long, StoryStage>();

        ReadEach(conn, "SELECT RowId, StageId, ChapterId, StageNum, Name FROM StoryStages ORDER BY SortOrder", r =>
        {
            var rowId = r.GetInt64(0);
            var chId = r.GetInt32(2);
            var stage = new StoryStage
            {
                Id = r.GetInt32(1),
                StageNum = Str(r, 3),
                Name = Str(r, 4)
            };
            stageMap[rowId] = stage;
            if (chMap.TryGetValue(chId, out var ch))
                ch.Stages.Add(stage);
        });

        var nodeMap = new Dictionary<long, StoryNode>();

        ReadEach(conn, "SELECT RowId, NodeId, StageRowId, Name, Desc, BgmKey FROM StoryNodes ORDER BY SortOrder", r =>
        {
            var rowId = r.GetInt64(0);
            if (stageMap.TryGetValue(r.GetInt64(2), out var stage))
            {
                var node = new StoryNode
                {
                    Id = r.GetInt32(1),
                    Name = Str(r, 3),
                    Desc = Str(r, 4),
                    BgmKey = Str(r, 5)
                };
                nodeMap[rowId] = node;
                stage.Nodes.Add(node);
            }
        });

        ReadEach(conn, "SELECT NodeRowId, Speaker, Content FROM StoryNodeDialogues ORDER BY SortOrder", r =>
        {
            if (nodeMap.TryGetValue(r.GetInt64(0), out var node))
                node.Dialogues.Add(new StoryDialogue
                {
                    Speaker = Str(r, 1),
                    Content = Str(r, 2)
                });
        });

        ReadEach(conn, "SELECT ChapterId, Speaker, Content FROM StoryDialogues ORDER BY SortOrder", r =>
        {
            if (chMap.TryGetValue(r.GetInt32(0), out var ch))
                ch.Dialogues.Add(new StoryDialogue
                {
                    Speaker = Str(r, 1),
                    Content = Str(r, 2)
                });
        });

        return list;
    }

    private static List<StorySubtitle> LoadStorySubtitles(SqliteConnection conn)
    {
        var list = ReadList(conn, "SELECT Id, Title FROM StorySubtitles ORDER BY SortOrder", r => new StorySubtitle
        {
            Id = Str(r, 0),
            Title = Str(r, 1)
        });
        var map = list.ToDictionary(s => s.Id, StringComparer.Ordinal);

        ReadEach(conn, "SELECT SubtitleId, StartSec, EndSec, Content FROM StorySubtitleLines ORDER BY SortOrder", r =>
        {
            if (map.TryGetValue(Str(r, 0), out var sub))
                sub.Lines.Add(new StorySubtitleLine
                {
                    StartSec = r.GetDouble(1),
                    EndSec = r.GetDouble(2),
                    Content = Str(r, 3)
                });
        });

        return list;
    }

    private static bool HasColumn(SqliteConnection conn, string table, string column)
    {
        using var cmd = conn.CreateCommand();
        cmd.CommandText = $"PRAGMA table_info({table})";
        using var r = cmd.ExecuteReader();
        while (r.Read())
        {
            if (string.Equals(Str(r, 1), column, StringComparison.OrdinalIgnoreCase))
                return true;
        }
        return false;
    }

    private static List<BgmTrack> LoadBgmTracks(SqliteConnection conn)
    {
        var hasDur = HasColumn(conn, "BgmTracks", "Duration");
        var sql = hasDur
            ? "SELECT Key, Title, Category, File, Duration FROM BgmTracks ORDER BY SortOrder"
            : "SELECT Key, Title, Category, File FROM BgmTracks ORDER BY SortOrder";
        return ReadList(conn, sql, r => new BgmTrack
        {
            Key = Str(r, 0),
            Title = Str(r, 1),
            Category = Str(r, 2),
            File = Str(r, 3),
            Duration = hasDur ? Str(r, 4) : ""
        });
    }

    private static List<MusicAlbum> LoadMusicAlbums(SqliteConnection conn)
    {
        var list = ReadList(conn, "SELECT Id, AlbumName, VerName, Cover FROM MusicAlbums ORDER BY SortOrder", r => new MusicAlbum
        {
            Id = r.GetInt32(0),
            AlbumName = Str(r, 1),
            VerName = Str(r, 2),
            Cover = Str(r, 3)
        });
        var map = list.ToDictionary(a => a.Id);

        var hasDur = HasColumn(conn, "MusicAlbumTracks", "Duration");
        var trSql = hasDur
            ? "SELECT TrackId, AlbumId, Title, Author, Detail, Key, File, Playable, Duration FROM MusicAlbumTracks ORDER BY SortOrder"
            : "SELECT TrackId, AlbumId, Title, Author, Detail, Key, File, Playable FROM MusicAlbumTracks ORDER BY SortOrder";

        ReadEach(conn, trSql, r =>
        {
            if (map.TryGetValue(r.GetInt32(1), out var album))
                album.Tracks.Add(new MusicAlbumTrack
                {
                    Id = r.GetInt32(0),
                    Title = Str(r, 2),
                    Author = Str(r, 3),
                    Detail = Str(r, 4),
                    Key = Str(r, 5),
                    File = Str(r, 6),
                    Playable = r.GetInt32(7) != 0,
                    Duration = hasDur ? Str(r, 8) : ""
                });
        });

        return list;
    }

    private static List<AvatarItem> LoadAvatars(SqliteConnection conn)
    {
        using var chk = conn.CreateCommand();
        chk.CommandText = "SELECT 1 FROM sqlite_master WHERE type='table' AND name='Avatars' LIMIT 1";
        if (chk.ExecuteScalar() is null) return [];

        return ReadList(conn,
            "SELECT Id, Name, Category, Faction, Image FROM Avatars WHERE Category IN ('游戏头像', '官方Q版') ORDER BY SortOrder",
            r => new AvatarItem
            {
                Id = Str(r, 0),
                Name = Str(r, 1),
                Category = Str(r, 2),
                Faction = Str(r, 3),
                Image = Str(r, 4)
            });
    }

    private static List<VideoItem> LoadVideos(SqliteConnection conn)
    {
        using var chk = conn.CreateCommand();
        chk.CommandText = "SELECT 1 FROM sqlite_master WHERE type='table' AND name='Videos' LIMIT 1";
        if (chk.ExecuteScalar() is null) return [];

        return ReadList(conn,
            "SELECT Id, Category, CategoryName, Title, ModifierName, ModifierSlug, Faction, SkinName, VideoUrl, PosterUrl, SizeBytes, HasAudio FROM Videos ORDER BY SortOrder",
            r => new VideoItem
            {
                Id = Str(r, 0),
                Category = Str(r, 1),
                CategoryName = Str(r, 2),
                Title = Str(r, 3),
                ModifierName = Str(r, 4),
                ModifierSlug = Str(r, 5),
                Faction = Str(r, 6),
                SkinName = Str(r, 7),
                VideoUrl = Str(r, 8),
                PosterUrl = Str(r, 9),
                SizeBytes = r.IsDBNull(10) ? 0 : r.GetInt64(10),
                HasAudio = !r.IsDBNull(11) && r.GetInt32(11) != 0
            });
    }

    private static List<AchievementCategory> LoadAchievementCategories(SqliteConnection conn)
    {
        using var chk = conn.CreateCommand();
        chk.CommandText = "SELECT 1 FROM sqlite_master WHERE type='table' AND name='AchievementCategories' LIMIT 1";
        if (chk.ExecuteScalar() is null) return [];

        return ReadList(conn,
            "SELECT Id, Key, Name, Icon, Count FROM AchievementCategories ORDER BY SortOrder",
            r => new AchievementCategory
            {
                Id = r.GetInt32(0),
                Key = Str(r, 1),
                Name = Str(r, 2),
                Icon = Str(r, 3),
                Count = r.GetInt32(4)
            });
    }

    private static List<AchievementItem> LoadAchievements(SqliteConnection conn)
    {
        using var chk = conn.CreateCommand();
        chk.CommandText = "SELECT 1 FROM sqlite_master WHERE type='table' AND name='Achievements' LIMIT 1";
        if (chk.ExecuteScalar() is null) return [];

        var opts = new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true };
        return ReadList(conn,
            "SELECT Id, TypeId, TypeKey, TypeName, TypeIcon, Name, Desc, Need, IsHide, RewardsJson FROM Achievements ORDER BY SortOrder",
            r =>
            {
                var rjson = Str(r, 9);
                var rewards = string.IsNullOrWhiteSpace(rjson)
                    ? []
                    : System.Text.Json.JsonSerializer.Deserialize<List<AchievementReward>>(rjson, opts) ?? [];
                return new AchievementItem
                {
                    Id = r.GetInt32(0),
                    TypeId = r.GetInt32(1),
                    TypeKey = Str(r, 2),
                    TypeName = Str(r, 3),
                    TypeIcon = Str(r, 4),
                    Name = Str(r, 5),
                    Desc = Str(r, 6),
                    Need = r.GetInt32(7),
                    IsHide = !r.IsDBNull(8) && r.GetInt32(8) != 0,
                    Rewards = rewards
                };
            });
    }

    private static List<AchievementStoryItem> LoadAchievementStories(SqliteConnection conn)
    {
        using var chk = conn.CreateCommand();
        chk.CommandText = "SELECT 1 FROM sqlite_master WHERE type='table' AND name='AchievementStories' LIMIT 1";
        if (chk.ExecuteScalar() is null) return [];

        return ReadList(conn,
            "SELECT Id, Name, UnlockPoint, Desc FROM AchievementStories ORDER BY SortOrder",
            r => new AchievementStoryItem
            {
                Id = r.GetInt32(0),
                Name = Str(r, 1),
                UnlockPoint = r.GetInt32(2),
                Desc = Str(r, 3)
            });
    }

    private static List<DecorationCategory> LoadDecorationCategories(SqliteConnection conn)
    {
        using var chk = conn.CreateCommand();
        chk.CommandText = "SELECT 1 FROM sqlite_master WHERE type='table' AND name='DecorationCategories' LIMIT 1";
        if (chk.ExecuteScalar() is null) return [];

        return ReadList(conn,
            "SELECT Key, Name, Count FROM DecorationCategories ORDER BY SortOrder",
            r => new DecorationCategory
            {
                Key = Str(r, 0),
                Name = Str(r, 1),
                Count = r.GetInt32(2)
            });
    }

    private static List<DecorationItem> LoadDecorations(SqliteConnection conn)
    {
        using var chk = conn.CreateCommand();
        chk.CommandText = "SELECT 1 FROM sqlite_master WHERE type='table' AND name='Decorations' LIMIT 1";
        if (chk.ExecuteScalar() is null) return [];

        return ReadList(conn,
            "SELECT Id, Category, CategoryName, Name, Desc, Obtain, Image, IsDynamic, Resource, SubGroup FROM Decorations ORDER BY SortOrder",
            r => new DecorationItem
            {
                Id = r.GetInt32(0),
                Category = Str(r, 1),
                CategoryName = Str(r, 2),
                Name = Str(r, 3),
                Desc = Str(r, 4),
                Obtain = Str(r, 5),
                Image = Str(r, 6),
                IsDynamic = !r.IsDBNull(7) && r.GetInt32(7) != 0,
                Resource = Str(r, 8),
                SubGroup = Str(r, 9)
            });
    }

    private static List<GameItem> LoadItems(SqliteConnection conn)
    {
        using var chk = conn.CreateCommand();
        chk.CommandText = "SELECT 1 FROM sqlite_master WHERE type='table' AND name='Items' LIMIT 1";
        if (chk.ExecuteScalar() is null) return [];

        return ReadList(conn,
            "SELECT Id, Name, Category, CategoryName, Rare, Desc, Icon FROM Items ORDER BY SortOrder",
            r => new GameItem
            {
                Id = r.GetInt32(0),
                Name = Str(r, 1),
                Category = Str(r, 2),
                CategoryName = Str(r, 3),
                Rare = r.GetInt32(4),
                Desc = Str(r, 5),
                Icon = Str(r, 6)
            });
    }

    private static List<EnemyItem> LoadEnemies(SqliteConnection conn)
    {
        using var chk = conn.CreateCommand();
        chk.CommandText = "SELECT 1 FROM sqlite_master WHERE type='table' AND name='Enemies' LIMIT 1";
        if (chk.ExecuteScalar() is null) return [];

        var opts = new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true };
        return ReadList(conn,
            "SELECT Id, Name, RaceId, RaceName, TypeId, TypeName, Desc, InformationJson, SkillsJson, Image FROM Enemies ORDER BY SortOrder",
            r => new EnemyItem
            {
                Id = r.GetInt32(0),
                Name = Str(r, 1),
                RaceId = r.GetInt32(2),
                RaceName = Str(r, 3),
                TypeId = r.GetInt32(4),
                TypeName = Str(r, 5),
                Desc = Str(r, 6),
                Information = System.Text.Json.JsonSerializer.Deserialize<List<string>>(Str(r, 7), opts) ?? [],
                Skills = System.Text.Json.JsonSerializer.Deserialize<List<EnemySkill>>(Str(r, 8), opts) ?? [],
                Image = Str(r, 9)
            });
    }

    private static List<ServantItem> LoadServants(SqliteConnection conn)
    {
        using var chk = conn.CreateCommand();
        chk.CommandText = "SELECT 1 FROM sqlite_master WHERE type='table' AND name='Servants' LIMIT 1";
        if (chk.ExecuteScalar() is null) return [];

        return ReadList(conn,
            "SELECT Id, Name, Rare, Faction, Desc, EffectDesc, Story, ModifierSlug, ModifierName, Image FROM Servants ORDER BY SortOrder",
            r => new ServantItem
            {
                Id = r.GetInt32(0),
                Name = Str(r, 1),
                Rare = r.GetInt32(2),
                Faction = Str(r, 3),
                Desc = Str(r, 4),
                EffectDesc = Str(r, 5),
                Story = Str(r, 6),
                ModifierSlug = Str(r, 7),
                ModifierName = Str(r, 8),
                Image = Str(r, 9)
            });
    }

    private static List<ComboSkillItem> LoadComboSkills(SqliteConnection conn)
    {
        using var chk = conn.CreateCommand();
        chk.CommandText = "SELECT 1 FROM sqlite_master WHERE type='table' AND name='ComboSkills' LIMIT 1";
        if (chk.ExecuteScalar() is null) return [];

        var opts = new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true };
        return ReadList(conn,
            "SELECT Id, SkillId, Name, Desc, HeroesJson, Icon FROM ComboSkills ORDER BY SortOrder",
            r => new ComboSkillItem
            {
                Id = r.GetInt32(0),
                SkillId = r.GetInt32(1),
                Name = Str(r, 2),
                Desc = Str(r, 3),
                Heroes = System.Text.Json.JsonSerializer.Deserialize<List<ComboHeroRef>>(Str(r, 4), opts) ?? [],
                Icon = Str(r, 5)
            });
    }

    private static List<ChatEmojiItem> LoadChatEmojis(SqliteConnection conn)
    {
        using var chk = conn.CreateCommand();
        chk.CommandText = "SELECT 1 FROM sqlite_master WHERE type='table' AND name='ChatEmojis' LIMIT 1";
        if (chk.ExecuteScalar() is null) return [];

        return ReadList(conn,
            "SELECT Id, Name, CategoryId, CategoryName, Desc, Image FROM ChatEmojis ORDER BY SortOrder",
            r => new ChatEmojiItem
            {
                Id = r.GetInt32(0),
                Name = Str(r, 1),
                CategoryId = r.GetInt32(2),
                CategoryName = Str(r, 3),
                Desc = Str(r, 4),
                Image = Str(r, 5)
            });
    }

    private static List<SpecialLetterItem> LoadSpecialLetters(SqliteConnection conn)
    {
        using var chk = conn.CreateCommand();
        chk.CommandText = "SELECT 1 FROM sqlite_master WHERE type='table' AND name='SpecialLetters' LIMIT 1";
        if (chk.ExecuteScalar() is null) return [];

        return ReadList(conn,
            "SELECT Id, Title, Sender, SendDate, HeroId, ModifierSlug, Avatar, Content FROM SpecialLetters ORDER BY SortOrder",
            r => new SpecialLetterItem
            {
                Id = r.GetInt32(0),
                Title = Str(r, 1),
                Sender = Str(r, 2),
                SendDate = Str(r, 3),
                HeroId = r.GetInt32(4),
                ModifierSlug = Str(r, 5),
                Avatar = Str(r, 6),
                Content = Str(r, 7)
            });
    }
}
