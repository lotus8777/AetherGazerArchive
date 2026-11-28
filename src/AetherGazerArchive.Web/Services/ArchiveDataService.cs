using System.Text.Json;
using AetherGazerArchive.Web.Models;

namespace AetherGazerArchive.Web.Services;

public sealed class ArchiveDataService
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true
    };

    private readonly Dictionary<string, ModifierInfo> _modifierBySlug;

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
    public IReadOnlyList<BgmTrack> BgmTracks { get; }
    public IReadOnlyList<MusicAlbum> MusicAlbums { get; }
    private readonly Dictionary<int, StoryChapter> _chapterById;

    public ArchiveDataService(IWebHostEnvironment env)
    {
        var dataDir = Path.Combine(env.ContentRootPath, "Data");
        if (!Directory.Exists(dataDir))
        {
            dataDir = Path.Combine(AppContext.BaseDirectory, "Data");
        }

        Modifiers = Load<List<ModifierInfo>>(dataDir, "modifiers.json") ?? [];
        Skins = Load<List<SkinItem>>(dataDir, "skins.json") ?? [];
        Functors = Load<List<FunctorItem>>(dataDir, "functors.json") ?? [];
        Sigils = Load<List<SigilItem>>(dataDir, "sigils.json") ?? [];
        CgCategories = Load<List<CgCategory>>(dataDir, "cg.json") ?? [];
        WallpaperCategories = Load<List<WallpaperCategory>>(dataDir, "wallpapers.json") ?? [];
        Story = Load<StoryData>(dataDir, "story.json") ?? new StoryData();
        World = Load<WorldData>(dataDir, "world.json") ?? new WorldData();
        LoreArchives = Load<List<LoreArchiveItem>>(dataDir, "lore_archives.json") ?? [];
        StoryChapters = Load<List<StoryChapter>>(dataDir, "story_chapters.json") ?? [];
        BgmTracks = Load<List<BgmTrack>>(dataDir, "bgm.json") ?? [];
        MusicAlbums = Load<List<MusicAlbum>>(dataDir, "music_albums.json") ?? [];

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
            if (f.FunctorName.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                f.KeyfromName.Contains(q, StringComparison.OrdinalIgnoreCase))
            {
                results.Add(new("权钥", f.FunctorName, $"{f.ModifierName} · {f.KeyfromName}", $"/modifiers/{f.ModifierSlug}", $"/{f.FunctorIcon}"));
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

        foreach (var ch in StoryChapters)
        {
            if (ch.Title.Contains(q, StringComparison.OrdinalIgnoreCase) ||
                ch.ChapterNum.Contains(q, StringComparison.OrdinalIgnoreCase))
            {
                results.Add(new("剧情", $"{ch.ChapterNum} · {ch.Title}", $"共 {ch.Stages.Count} 关", $"/story/{ch.Id}"));
                if (results.Count >= limit) return results;
            }
        }

        return results;
    }

    public static string GetFactionIcon(string faction) => faction switch
    {
        "奥山" => "images/icons/aoshan.webp",
        "尼罗" => "images/icons/niluo.webp",
        "真樱" => "images/icons/zhenying.webp",
        "圣树" => "images/icons/shengshu.webp",
        "众星" => "images/icons/zhongxing.webp",
        "天垣" => "images/icons/tianyuan.webp",
        _ => ""
    };

    public static string GetFactionColor(string faction) => faction switch
    {
        "奥山" => "#e3b341",
        "尼罗" => "#3fc1b0",
        "真樱" => "#e77ca5",
        "圣树" => "#5cc08a",
        "众星" => "#9d8fe0",
        "天垣" => "#5aa9e6",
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

    private static T? Load<T>(string dir, string file)
    {
        var path = Path.Combine(dir, file);
        if (!File.Exists(path)) return default;
        var json = File.ReadAllText(path);
        return JsonSerializer.Deserialize<T>(json, JsonOptions);
    }
}
